import json
import logging
from collections import Counter
from threading import Lock

from sqlalchemy import case, extract, func, select, tuple_
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from ai_sre.storage import incident_events, incidents, jobs

QUEUE_AGE_ALERT = 120
BUCKETS = (0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60, 120, 300)
logger = logging.getLogger("ai_sre.worker")


def log_worker(event: str, **fields: object) -> None:
    logger.info(json.dumps({"component": "worker", "event": event, **fields}))


def queue_prometheus(
    connection: Connection, org: str, scope: frozenset[tuple[str, str]]
) -> list[str]:
    authorized = (
        incidents.c.org == org,
        tuple_(incidents.c.service, incidents.c.environment).in_(sorted(scope)),
    )
    job_rows = jobs.join(incidents)
    event_rows = incident_events.join(incidents)
    now = func.statement_timestamp()
    ready = (jobs.c.available_at <= now) & (
        (jobs.c.status == "pending")
        | ((jobs.c.status == "running") & (jobs.c.lease_until <= now))
    )
    age = extract("epoch", now - jobs.c.created_at)
    queue_depth, oldest_age = connection.execute(
        select(func.count(), func.coalesce(func.max(age), 0))
        .select_from(job_rows)
        .where(*authorized, ready)
    ).one()
    active, oldest_lease_age, awaiting_retry = connection.execute(
        select(
            func.count().filter(
                (jobs.c.status == "running") & (jobs.c.lease_until > now)
            ),
            func.coalesce(
                func.max(extract("epoch", now - jobs.c.lease_until)).filter(
                    jobs.c.status.in_(("running", "cancelling"))
                    & (jobs.c.lease_until <= now)
                ),
                0,
            ),
            func.count().filter(
                (jobs.c.status == "pending") & (jobs.c.available_at > now)
            ),
        )
        .select_from(job_rows)
        .where(*authorized)
    ).one()
    last_heartbeat = connection.scalar(
        select(func.coalesce(extract("epoch", func.max(jobs.c.heartbeat_at)), 0))
        .select_from(job_rows)
        .where(*authorized)
    )
    last_progress = connection.scalar(
        select(
            func.coalesce(extract("epoch", func.max(incident_events.c.recorded_at)), 0)
        )
        .select_from(event_rows)
        .where(
            *authorized,
            incident_events.c.actor == "worker",
            incident_events.c.event_type != "late_result_ignored",
        )
    )
    lines = [
        f"ai_sre_lease_heartbeat_timestamp_seconds {last_heartbeat}",
        f"ai_sre_worker_progress_timestamp_seconds {last_progress}",
        "ai_sre_store_ready 1",
        f"ai_sre_queue_ready_jobs {queue_depth}",
        f"ai_sre_queue_oldest_ready_seconds {oldest_age}",
        f"ai_sre_queue_age_alert {int(oldest_age > QUEUE_AGE_ALERT)}",
        f"ai_sre_investigations_active {active}",
        f"ai_sre_oldest_expired_lease_seconds {oldest_lease_age}",
        f"ai_sre_queue_delayed_retry_jobs {awaiting_retry}",
    ]
    grouped = dict(
        connection.execute(
            select(jobs.c.status, func.count())
            .select_from(job_rows)
            .where(*authorized)
            .group_by(jobs.c.status)
        ).all()
    )
    lines.extend(
        f'ai_sre_jobs{{state="{state}"}} {grouped.get(state, 0)}'
        for state in (
            "pending",
            "running",
            "cancelling",
            "completed",
            "failed",
            "cancelled",
        )
    )
    for name, duration in (
        ("queue_wait", jobs.c.first_claimed_at - jobs.c.created_at),
        ("investigation", jobs.c.finished_at - jobs.c.first_claimed_at),
    ):
        seconds = extract("epoch", duration)
        count, total, *counts = connection.execute(
            select(
                func.count(seconds),
                func.coalesce(func.sum(seconds), 0),
                *(func.count(case((seconds <= bound, 1))) for bound in BUCKETS),
            )
            .select_from(job_rows)
            .where(*authorized)
        ).one()
        lines.extend(_histogram(name, count, total, counts))
    return lines


def _histogram(name: str, count: int, total: float, counts: list[int]) -> list[str]:
    metric = f"ai_sre_{name}_seconds"
    return [
        f"# TYPE {metric} histogram",
        *(f'{metric}_bucket{{le="{bound}"}} {n}' for bound, n in zip(BUCKETS, counts)),
        f'{metric}_bucket{{le="+Inf"}} {count}',
        f"{metric}_count {count}",
        f"{metric}_sum {total}",
    ]


class IntakeMetrics:
    def __init__(self) -> None:
        self.lock = Lock()
        self.outcomes = Counter()
        self.counts = [0] * len(BUCKETS)
        self.total = 0.0

    def record(self, status: int, seconds: float) -> None:
        with self.lock:
            self.outcomes[status] += 1
            self.total += seconds
            for i, bound in enumerate(BUCKETS):
                self.counts[i] += seconds <= bound

    def render(
        self,
        engine: Engine,
        org: str,
        scope: frozenset[tuple[str, str]],
        *,
        include_intake: bool,
    ) -> str:
        lines = []
        if include_intake:
            with self.lock:
                lines.append("# TYPE ai_sre_intake_responses_total counter")
                lines.extend(
                    f'ai_sre_intake_responses_total{{status="{s}"}} {n}'
                    for s, n in sorted(self.outcomes.items())
                )
                lines.extend(
                    _histogram(
                        "intake", sum(self.outcomes.values()), self.total, self.counts
                    )
                )
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql("SET LOCAL statement_timeout = '2s'")
                lines.extend(queue_prometheus(connection, org, scope))
        except SQLAlchemyError:
            lines.append("ai_sre_store_ready 0")
        return "\n".join(lines) + "\n"
