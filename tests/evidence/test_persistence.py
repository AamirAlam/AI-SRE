import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select, update

from ai_sre.contracts import Alert
from ai_sre.storage import incident_events, incidents, jobs, record_intake
from ai_sre.storage.retention import purge_incidents
from ai_sre.storage.work import claim_next, record_result
from ai_sre.worker.__main__ import _collect


@pytest.mark.integration
def test_worker_audits_scope_denial_and_retains_recent_events(db_url):
    engine = create_engine(db_url)
    try:
        alert = Alert(
            status="firing",
            labels={
                "service": "checkout",
                "environment": "staging",
                "alertname": "PythonHttp500",
            },
            startsAt=datetime.now(UTC),
            fingerprint=uuid4().hex,
        )
        incident_id = record_intake(engine, "other-org", uuid4().hex, "a" * 64, alert)
        claim = claim_next(engine)
        assert claim is not None
        findings = asyncio.run(_collect(claim))
        assert findings.scope_denied and not findings.evidence
        assert record_result(engine, claim, findings=findings)

        with engine.begin() as connection:
            events = connection.scalars(select(incident_events.c.event_type)).all()
            assert "security_scope_denied" in events
            old = func.clock_timestamp() - timedelta(days=91)
            connection.execute(update(incidents).values(last_occurrence_at=old))
            connection.execute(update(jobs).values(status="failed", finished_at=old))

        purge_incidents(engine)
        with engine.begin() as connection:
            assert connection.scalar(select(incidents.c.id)) == incident_id
            connection.execute(update(incident_events).values(recorded_at=old))

        purge_incidents(engine)
        with engine.connect() as connection:
            assert connection.scalar(select(incidents.c.id)) is None
            assert connection.scalar(select(incident_events.c.event_id)) is None
    finally:
        engine.dispose()
