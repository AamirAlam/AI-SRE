from dataclasses import dataclass
from datetime import datetime, timedelta
from time import monotonic
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.engine import Connection, Engine, Row

from ai_sre.artifacts.local import checkpoint_payload
from ai_sre.contracts import SeededFindings, SeededReport
from ai_sre.evidence.pilot import PilotFindings
from ai_sre.storage import append_event, incidents, jobs

POLL_SECONDS = 5
HEARTBEAT_SECONDS = 20
LEASE = timedelta(seconds=60)
DEADLINE = timedelta(minutes=5)
MAX_ATTEMPTS = 3
TERMINAL = {"completed", "failed", "cancelled"}


@dataclass(frozen=True)
class Claim:
    job_id: UUID
    incident_id: UUID
    owner: UUID
    attempt: int  # Monotonically increasing fencing version for the lease.
    deadline: datetime
    monotonic_deadline: float
    service: str
    alertname: str
    environment: str
    alert_started_at: datetime
    checkpoint: dict | None
    org: str = "pilot"


def _locked_job(connection: Connection, incident_id: UUID) -> Row:
    return connection.execute(
        select(jobs).where(jobs.c.incident_id == incident_id).with_for_update()
    ).one()


def _locked_incident(connection: Connection, incident_id: UUID) -> Row:
    return connection.execute(
        select(incidents).where(incidents.c.id == incident_id).with_for_update()
    ).one()


def _transition(
    connection: Connection,
    incident: Row,
    stage: str,
    event: str,
    actor: str,
    **data: object,
) -> None:
    updated = connection.execute(
        update(incidents)
        .where(incidents.c.id == incident.id, incidents.c.version == incident.version)
        .values(stage=stage, version=incidents.c.version + 1)
    )
    if updated.rowcount != 1:
        raise RuntimeError("Locked incident version changed")
    append_event(connection, incident.id, event, actor, data)


def _retry_delay(job_id: UUID, attempt: int) -> timedelta:
    # Stable jitter keeps simultaneous retries spread after a restart.
    return timedelta(
        seconds=POLL_SECONDS * 2 ** (attempt - 1), milliseconds=job_id.int % 1000
    )


def _job_update(connection: Connection, job: Row, **values: object) -> None:
    connection.execute(update(jobs).where(jobs.c.id == job.id).values(**values))


def _finish(
    connection: Connection,
    job: Row,
    incident: Row,
    status: str,
    actor: str,
    *,
    reason: str | None = None,
    report: SeededReport | None = None,
) -> None:
    if status == "failed":
        report = SeededReport(
            summary="Investigation stopped before a report could be completed.",
            evidence_references=["seeded-findings-v1"] if job.checkpoint else [],
            handoff="Review committed findings and check authorized telemetry.",
            reason=reason,
        )
    _job_update(
        connection,
        job,
        status=status,
        owner=None,
        lease_until=None,
        finished_at=func.clock_timestamp(),
        report=report.model_dump(mode="json") if report else None,
    )
    data = {"reason": reason} if reason else {}
    if report:
        data["result_reference"] = "seeded-report-v1"
    _transition(connection, incident, status, f"investigation_{status}", actor, **data)


def claim_next(engine: Engine) -> Claim | None:
    # SKIP LOCKED lets independent workers claim different jobs. Locks always
    # go job -> incident; intake touches only the incident on recurring alerts.
    with engine.begin() as connection:
        now = func.statement_timestamp()
        job = connection.execute(
            select(jobs)
            .where(
                or_(
                    and_(
                        jobs.c.available_at <= now,
                        or_(
                            jobs.c.status == "pending",
                            and_(jobs.c.status == "running", jobs.c.lease_until <= now),
                        ),
                    ),
                    and_(
                        jobs.c.status.in_(("pending", "running")),
                        jobs.c.deadline <= now,
                    ),
                    and_(jobs.c.status == "cancelling", jobs.c.lease_until <= now),
                )
            )
            .order_by(jobs.c.available_at, jobs.c.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).one_or_none()
        if job is None:
            return None
        incident = _locked_incident(connection, job.incident_id)
        clock_read_started = monotonic()
        clock = connection.scalar(select(func.clock_timestamp()))
        if job.status == "cancelling":
            _finish(connection, job, incident, "cancelled", "worker")
        elif job.deadline and job.deadline <= clock:
            _finish(
                connection,
                job,
                incident,
                "failed",
                "worker",
                reason="deadline_exceeded",
            )
        elif job.attempt >= MAX_ATTEMPTS:
            _finish(
                connection,
                job,
                incident,
                "failed",
                "worker",
                reason="attempts_exhausted",
            )
        else:
            owner = uuid4()
            attempt = job.attempt + 1
            deadline = job.deadline or clock + DEADLINE
            lease_until = clock + LEASE
            _job_update(
                connection,
                job,
                status="running",
                attempt=attempt,
                owner=owner,
                lease_until=lease_until,
                heartbeat_at=clock,
                first_claimed_at=job.first_claimed_at or clock,
                deadline=deadline,
                available_at=lease_until + _retry_delay(job.id, attempt),
            )
            _transition(
                connection,
                incident,
                "reporting" if job.checkpoint else "collecting",
                "lease_claimed",
                "worker",
                attempt=attempt,
                resumed=job.checkpoint is not None,
            )
            return Claim(
                job.id,
                incident.id,
                owner,
                attempt,
                deadline,
                clock_read_started + (deadline - clock).total_seconds(),
                incident.service,
                incident.alertname,
                incident.environment,
                incident.first_occurrence_at,
                job.checkpoint,
                incident.org,
            )
    return None


def request_cancellation(engine: Engine, incident_id: UUID) -> dict[str, object]:
    with engine.begin() as connection:
        job = _locked_job(connection, incident_id)
        incident = _locked_incident(connection, incident_id)
        clock = connection.scalar(select(func.clock_timestamp()))
        if job.status not in TERMINAL and job.status != "cancelling":
            _job_update(connection, job, status="cancelling")
            _transition(
                connection, incident, "cancelling", "cancellation_requested", "operator"
            )
            incident = _locked_incident(connection, incident_id)
            if job.lease_until is None or job.lease_until <= clock:
                _finish(connection, job, incident, "cancelled", "operator")
                incident = _locked_incident(connection, incident_id)
        return {
            "incident_id": incident_id,
            "status": incident.status,
            "stage": incident.stage,
            "version": incident.version,
        }


def _current(job: Row, claim: Claim) -> bool:
    return (
        job.id == claim.job_id
        and job.owner == claim.owner
        and job.attempt == claim.attempt
    )


def _valid(job: Row, claim: Claim, now: datetime) -> bool:
    return (
        _current(job, claim)
        and job.status == "running"
        and job.lease_until > now
        and job.deadline > now
    )


def check_lease(engine: Engine, claim: Claim, renew: bool = False) -> bool:
    with engine.begin() as connection:
        job = _locked_job(connection, claim.incident_id)
        if _current(job, claim) and job.status == "cancelling":
            return False
        now = connection.scalar(select(func.clock_timestamp()))
        if not _valid(job, claim, now):
            return False
        if renew:
            expires = now + LEASE
            _job_update(
                connection,
                job,
                lease_until=expires,
                heartbeat_at=now,
                available_at=expires + _retry_delay(job.id, job.attempt),
            )
        return True


def acknowledge_stop(engine: Engine, claim: Claim) -> None:
    with engine.begin() as connection:
        job = _locked_job(connection, claim.incident_id)
        if _current(job, claim) and job.status == "cancelling":
            incident = _locked_incident(connection, claim.incident_id)
            _finish(connection, job, incident, "cancelled", "worker")


def record_result(
    engine: Engine,
    claim: Claim,
    *,
    findings: SeededFindings | None = None,
    report: SeededReport | None = None,
    failure: str | None = None,
) -> bool:
    """Fence every commit, including checkpoints and transient failures."""
    with engine.begin() as connection:
        job = _locked_job(connection, claim.incident_id)
        incident = _locked_incident(connection, claim.incident_id)
        now = connection.scalar(select(func.clock_timestamp()))
        if not _valid(job, claim, now):
            append_event(
                connection,
                incident.id,
                "late_result_ignored",
                "worker",
                {"attempt": claim.attempt},
            )
            return False
        if findings is not None:
            if job.checkpoint is None:
                if isinstance(findings, PilotFindings) and findings.scope_denied:
                    append_event(
                        connection,
                        incident.id,
                        "security_scope_denied",
                        "worker",
                        {"operation": "collect"},
                    )
                _job_update(
                    connection, job, checkpoint=checkpoint_payload(findings, now)
                )
                _transition(
                    connection,
                    incident,
                    "reporting",
                    "evidence_collected",
                    "worker",
                    result_reference="seeded-findings-v1",
                )
        elif report is not None:
            _finish(connection, job, incident, "completed", "worker", report=report)
        elif failure is not None:
            due = now + _retry_delay(job.id, job.attempt)
            if (
                failure != "connector_timeout"
                and job.attempt < MAX_ATTEMPTS
                and due < job.deadline
            ):
                _job_update(
                    connection,
                    job,
                    status="pending",
                    owner=None,
                    lease_until=None,
                    available_at=due,
                )
                _transition(
                    connection,
                    incident,
                    "queued",
                    "retry_scheduled",
                    "worker",
                    attempt=job.attempt,
                    reason=failure,
                )
            else:
                _finish(connection, job, incident, "failed", "worker", reason=failure)
        else:
            raise ValueError("Result is missing")
        return True
