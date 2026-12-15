from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Uuid,
    delete,
    func,
    insert,
    select,
    text,
    tuple_,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Connection, Engine

from ai_sre.contracts import Alert

metadata = MetaData()
incidents = Table(
    "incidents",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("org", String(63), nullable=False),
    Column("service", String(63), nullable=False),
    Column("environment", String(63), nullable=False),
    Column("alertname", String(128), nullable=False),
    Column("fingerprint", String(64)),
    Column("alert_identity", String(133), nullable=False),
    Column("status", String(32), nullable=False),
    Column("stage", String(32), nullable=False),
    Column("version", Integer, nullable=False),
    Column("occurrences", Integer, nullable=False),
    Column("first_occurrence_at", DateTime(timezone=True), nullable=False),
    Column("last_occurrence_at", DateTime(timezone=True), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("closed_at", DateTime(timezone=True)),
    Column("previous_incident_id", ForeignKey("incidents.id")),
)
incident_scope = (incidents.c.org, incidents.c.service, incidents.c.environment)
Index(
    "uq_incidents_open_alert",
    *incident_scope,
    incidents.c.alert_identity,
    unique=True,
    postgresql_where=incidents.c.closed_at.is_(None),
)
Index(
    "ix_incidents_alert_history",
    *incident_scope,
    incidents.c.alert_identity,
    incidents.c.created_at.desc(),
)
jobs = Table(
    "jobs",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("incident_id", ForeignKey("incidents.id"), nullable=False, unique=True),
    Column("status", String(32), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column(
        "available_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.clock_timestamp(),
    ),
    Column("attempt", Integer, nullable=False, server_default="0"),
    Column("owner", Uuid),
    Column("lease_until", DateTime(timezone=True)),
    Column("heartbeat_at", DateTime(timezone=True)),
    Column("first_claimed_at", DateTime(timezone=True)),
    Column("deadline", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
    Column("checkpoint", JSONB),
    Column("report", JSONB),
)
Index("ix_jobs_available", jobs.c.status, jobs.c.available_at)
model_attempts = Table(
    "model_attempts",
    metadata,
    Column("job_id", ForeignKey("jobs.id"), primary_key=True),
    Column("attempt", Integer, primary_key=True),
    Column("incident_id", ForeignKey("incidents.id"), nullable=False, index=True),
    Column("org", String(63), nullable=False),
    Column("adapter", String(32), nullable=False),
    Column("model", String(100), nullable=False),
    Column("prompt_version", String(64), nullable=False),
    Column("price_version", String(64), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("retry_at", DateTime(timezone=True)),
    Column("outcome", String(32), nullable=False),
    Column("request_id", String(100)),
    Column("reserved_tokens", Integer, nullable=False),
    Column("reserved_microdollars", Numeric(24, 9), nullable=False),
    Column("input_tokens", Integer),
    Column("output_tokens", Integer),
    Column("cache_read_tokens", Integer),
    Column("cache_creation_tokens", Integer),
    Column("actual_microdollars", Numeric(24, 9)),
)
Index("ix_model_attempts_org_started", model_attempts.c.org, model_attempts.c.started_at)

incident_events = Table(
    "incident_events",
    metadata,
    Column("incident_id", ForeignKey("incidents.id"), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("event_id", Uuid, nullable=False, unique=True),
    Column("event_type", String(32), nullable=False),
    Column("actor", String(32), nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    Column("schema_version", Integer, nullable=False),
    Column("data", JSONB, nullable=False),
)
intake_requests = Table(
    "intake_requests",
    metadata,
    Column("org", String(63), primary_key=True),
    Column("source", String(32), primary_key=True),
    Column("request_key", String(128), primary_key=True),
    Column("payload_digest", String(64), nullable=False),
    Column("incident_id", ForeignKey("incidents.id"), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False, index=True),
)

IDEMPOTENCY_TTL = timedelta(hours=24)


class IntakeConflict(Exception):
    pass


def _lock(connection: Connection, *parts: str) -> None:
    # Labels/keys cannot contain spaces. PostgreSQL releases this lock with the transaction.
    connection.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:identity, 0))"),
        {"identity": " ".join(parts)},
    )


def append_event(
    connection: Connection,
    incident_id: UUID,
    event_type: str,
    actor: str,
    data: dict[str, object] | None = None,
    *,
    occurred_at=None,
) -> None:
    # All event writers hold the incident row lock (or own its uncommitted insert).
    next_seq = (
        select(func.coalesce(func.max(incident_events.c.seq), 0) + 1)
        .where(incident_events.c.incident_id == incident_id)
        .scalar_subquery()
    )
    connection.execute(
        insert(incident_events).values(
            incident_id=incident_id,
            seq=next_seq,
            event_id=uuid4(),
            event_type=event_type,
            actor=actor,
            data=data or {},
            occurred_at=occurred_at
            if occurred_at is not None
            else func.clock_timestamp(),
            recorded_at=func.clock_timestamp(),
            schema_version=1,
        )
    )


def record_intake(
    engine: Engine, org: str, key: str, digest: str, alert: Alert
) -> UUID:
    labels = alert.labels
    fingerprint = alert.fingerprint.lower() if alert.fingerprint else None
    identity = f"fp:{fingerprint}" if fingerprint else f"name:{labels.alertname}"
    with engine.begin() as connection:
        _lock(connection, "request", org, key)
        request = (
            intake_requests.c.org == org,
            intake_requests.c.source == "alertmanager",
            intake_requests.c.request_key == key,
        )
        previous = connection.execute(
            select(intake_requests).where(*request)
        ).one_or_none()
        now = connection.scalar(select(func.clock_timestamp()))
        if previous and previous.expires_at > now:
            if previous.payload_digest != digest:
                raise IntakeConflict
            return previous.incident_id
        if previous:
            connection.execute(delete(intake_requests).where(*request))

        _lock(connection, "alert", org, labels.service, labels.environment, identity)
        scope = (
            incidents.c.org == org,
            incidents.c.service == labels.service,
            incidents.c.environment == labels.environment,
            incidents.c.alert_identity == identity,
        )
        current = connection.execute(
            select(incidents)
            .where(*scope, incidents.c.closed_at.is_(None))
            .with_for_update()
        ).one_or_none()
        if current:
            incident_id = current.id
            connection.execute(
                update(incidents)
                .where(incidents.c.id == incident_id)
                .values(
                    occurrences=incidents.c.occurrences + 1,
                    version=incidents.c.version + 1,
                    first_occurrence_at=func.least(
                        incidents.c.first_occurrence_at, alert.startsAt
                    ),
                    last_occurrence_at=func.greatest(
                        incidents.c.last_occurrence_at, alert.startsAt
                    ),
                )
            )
        else:
            previous_id = connection.scalar(
                select(incidents.c.id)
                .where(*scope)
                .order_by(incidents.c.created_at.desc(), incidents.c.id.desc())
                .limit(1)
            )
            incident_id = uuid4()
            connection.execute(
                insert(incidents).values(
                    id=incident_id,
                    org=org,
                    service=labels.service,
                    environment=labels.environment,
                    alertname=labels.alertname,
                    fingerprint=fingerprint,
                    alert_identity=identity,
                    status="open",
                    stage="queued",
                    version=1,
                    occurrences=1,
                    first_occurrence_at=alert.startsAt,
                    last_occurrence_at=alert.startsAt,
                    created_at=func.clock_timestamp(),
                    previous_incident_id=previous_id,
                )
            )
            connection.execute(
                insert(jobs).values(
                    id=uuid4(),
                    incident_id=incident_id,
                    status="pending",
                    created_at=func.clock_timestamp(),
                )
            )

        append_event(
            connection,
            incident_id,
            "alert_repeated" if current else "incident_accepted",
            "alertmanager",
            occurred_at=alert.startsAt,
        )
        connection.execute(
            insert(intake_requests).values(
                org=org,
                source="alertmanager",
                request_key=key,
                payload_digest=digest,
                incident_id=incident_id,
                expires_at=func.clock_timestamp() + IDEMPOTENCY_TTL,
            )
        )
        # Concurrent intake can own an expired key. Leave its row to that transaction.
        request_pk = tuple_(*intake_requests.primary_key.columns)
        expired = (
            select(*intake_requests.primary_key.columns)
            .where(intake_requests.c.expires_at <= func.now())
            .limit(100)
            .with_for_update(skip_locked=True)
        )
        connection.execute(delete(intake_requests).where(request_pk.in_(expired)))
    return incident_id
