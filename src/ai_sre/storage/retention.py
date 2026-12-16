"""Run daily from the worker's environment and private artifact volume."""

import os
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, delete, func, select, update
from sqlalchemy.engine import Engine

from ai_sre.artifacts.local import ARTIFACT_TTL, directory
from ai_sre.storage import (
    incident_events,
    incidents,
    intake_requests,
    jobs,
    model_attempts,
)


def purge_incidents(engine: Engine) -> None:
    with engine.begin() as connection:
        cutoff = connection.scalar(select(func.clock_timestamp())) - timedelta(days=90)
        expired = (
            select(jobs.c.incident_id)
            .join(incidents)
            .where(
                jobs.c.finished_at <= cutoff,
                incidents.c.last_occurrence_at <= cutoff,
                ~select(incident_events.c.seq)
                .where(
                    incident_events.c.incident_id == incidents.c.id,
                    incident_events.c.recorded_at > cutoff,
                )
                .exists(),
            )
            .order_by(jobs.c.finished_at)
            .limit(100)
            .with_for_update(of=(jobs, incidents), skip_locked=True)
        )
        ids = connection.scalars(expired).all()
        if not ids:
            return
        connection.execute(
            update(incidents)
            .where(incidents.c.previous_incident_id.in_(ids))
            .values(previous_incident_id=None)
        )
        for table in (intake_requests, model_attempts, incident_events, jobs):
            connection.execute(delete(table).where(table.c.incident_id.in_(ids)))
        connection.execute(delete(incidents).where(incidents.c.id.in_(ids)))


def purge_artifacts(now: datetime) -> None:
    for path in directory().glob("evidence-*"):
        try:
            if (
                path.is_file()
                and path.stat().st_mtime <= (now - ARTIFACT_TTL).timestamp()
            ):
                path.unlink(missing_ok=True)
        except FileNotFoundError:
            continue


def main() -> None:
    engine = create_engine(os.environ["DATABASE_URL"])
    try:
        purge_incidents(engine)
        purge_artifacts(datetime.now(UTC))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
