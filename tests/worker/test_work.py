import asyncio
import hmac
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError

from ai_sre.api import create_app
from ai_sre.inference.fake import summarize
from ai_sre.storage import incident_events, incidents, intake_requests, jobs
from ai_sre.storage.work import (
    DEADLINE,
    LEASE,
    acknowledge_stop,
    check_lease,
    claim_next,
    record_result,
)
from ai_sre.telemetry.seeded import collect
from ai_sre.worker import __main__ as runner

ROOT = Path(__file__).resolve().parents[2]
BODY = (ROOT / "tests/fixtures/alerts/checkout-http-500.json").read_bytes()
OPERATOR = {"Authorization": "Bearer local-test-operator"}


@pytest.fixture
def app_config(monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "local-test-webhook")
    monkeypatch.setenv("OPERATOR_TOKEN", "local-test-operator")
    monkeypatch.setenv("PILOT_SCOPE", "checkout:staging")
    monkeypatch.setenv("OPERATOR_SCOPE", "")
    monkeypatch.setenv("PILOT_ORG", "pilot")


@pytest.fixture
def pilot(db_url, app_config):
    app = create_app()
    with TestClient(app) as client:
        yield client, app.state.engine


def submit(client, key=None, *, body=BODY):
    signature = hmac.digest(b"local-test-webhook", body, "sha256").hex()
    response = client.post(
        "/v1/incidents",
        content=body,
        headers={
            "Idempotency-Key": key or str(uuid4()),
            "X-Alertmanager-Signature": "sha256=" + signature,
        },
    )
    assert response.status_code == 202, response.text
    return response.json()["status_url"]


def snapshot(client, path):
    response = client.get(path, headers=OPERATOR)
    assert response.status_code == 200, response.text
    return response.json()


def current_job(engine):
    with engine.connect() as connection:
        return connection.execute(select(jobs)).one()


def findings_for(claim):
    return asyncio.run(
        collect(
            claim.service, claim.environment, claim.alertname, claim.alert_started_at
        )
    )


@pytest.mark.integration
def test_reclaim_keeps_deadline_and_checkpoint_and_fences_old_owner(pilot):
    client, engine = pilot
    path = submit(client, "stable")
    assert submit(client, "stable") == path
    with ThreadPoolExecutor(max_workers=3) as pool:
        claims = [
            claim for claim in pool.map(lambda _: claim_next(engine), range(3)) if claim
        ]
    assert len(claims) == 1
    first = claims[0]
    job = current_job(engine)
    assert job.deadline - job.first_claimed_at == DEADLINE
    assert job.lease_until - job.first_claimed_at == LEASE
    checkpoint = findings_for(first)
    assert record_result(engine, first, findings=checkpoint)
    assert check_lease(engine, first, renew=True)
    renewed = current_job(engine)
    assert renewed.heartbeat_at > job.heartbeat_at
    assert renewed.lease_until - renewed.heartbeat_at == LEASE
    assert renewed.deadline == first.deadline
    assert snapshot(client, path)["stage"] == "reporting"

    # Expire the worker through the DB clock, first inside its recovery backoff.
    with engine.begin() as connection:
        connection.execute(
            update(jobs).values(
                lease_until=func.clock_timestamp() - timedelta(seconds=1)
            )
        )
    assert claim_next(engine) is None
    assert not record_result(engine, first, report=summarize(checkpoint))
    with engine.begin() as connection:
        connection.execute(
            update(jobs).values(
                available_at=func.clock_timestamp() - timedelta(seconds=1)
            )
        )

    second = claim_next(engine)
    assert second.attempt == 2 and second.owner != first.owner
    assert second.deadline == first.deadline
    assert second.checkpoint == checkpoint.model_dump(mode="json")
    assert not record_result(engine, first, report=summarize(checkpoint))
    assert record_result(engine, second, report=summarize(checkpoint))
    result = snapshot(client, path)
    assert result["stage"] == "completed"
    assert result["report"] == summarize(checkpoint).model_dump(mode="json")
    assert (
        client.post(f"{path}/cancel", headers=OPERATOR).json()["stage"] == "completed"
    )

    first_page = snapshot(client, f"{path}/events?limit=2")
    rest = snapshot(client, f"{path}/events?cursor={first_page['next_cursor']}")
    all_events = first_page["events"] + rest["events"]
    assert [event["seq"] for event in all_events] == list(range(1, 8))
    assert len({event["event_id"] for event in all_events}) == 7
    assert [e["event_type"] for e in all_events] == [
        "incident_accepted",
        "lease_claimed",
        "evidence_collected",
        "late_result_ignored",
        "lease_claimed",
        "late_result_ignored",
        "investigation_completed",
    ]
    assert all_events[0]["occurred_at"] != all_events[0]["recorded_at"]
    assert all(e["schema_version"] == 1 for e in all_events)
    final = snapshot(client, f"{path}/events?cursor={rest['next_cursor']}")
    assert final == {"events": [], "next_cursor": rest["next_cursor"]}
    assert snapshot(client, f"{path}/events?limit=2") == first_page


@pytest.mark.integration
def test_cancellation_racing_completion_and_recurring_intake(pilot, monkeypatch):
    client, engine = pilot
    path = submit(client)
    claim = claim_next(engine)
    evidence = findings_for(claim)
    assert record_result(engine, claim, findings=evidence)
    barrier = Barrier(3, timeout=5)

    def cancel():
        barrier.wait()
        return client.post(f"{path}/cancel", headers=OPERATOR)

    def complete():
        barrier.wait()
        return record_result(engine, claim, report=summarize(evidence))

    def repeat():
        barrier.wait()
        return submit(client)

    with ThreadPoolExecutor(max_workers=3) as pool:
        cancelled = pool.submit(cancel)
        completed = pool.submit(complete)
        repeated = pool.submit(repeat)
        assert repeated.result() == path
        assert cancelled.result().status_code == 202
        won = completed.result()
    acknowledge_stop(engine, claim)
    final = snapshot(client, path)
    assert final["stage"] == ("completed" if won else "cancelled")
    assert final["status"] == "open"
    assert final["occurrences"] == 2
    assert final["findings"] == evidence.model_dump(mode="json")
    assert (
        client.post(f"{path}/cancel", headers=OPERATOR).json()["version"]
        == final["version"]
    )
    assert not record_result(engine, claim, report=summarize(evidence))
    assert snapshot(client, path) == final
    events = snapshot(client, f"{path}/events")["events"]
    assert [event["seq"] for event in events] == list(range(1, len(events) + 1))
    assert [event["event_type"] for event in events].count("alert_repeated") == 1
    assert events[-1]["event_type"] == "late_result_ignored"

    monkeypatch.setenv("OPERATOR_SCOPE", "different:staging")
    with TestClient(create_app()) as forbidden:
        assert forbidden.get(f"{path}/events?limit=0").status_code == 401
        assert forbidden.get(f"{path}/events", headers=OPERATOR).status_code == 403
        assert forbidden.post(f"{path}/cancel", headers=OPERATOR).status_code == 403


@pytest.mark.integration
def test_cancelled_run_retains_findings_and_rejects_late_completion(pilot):
    client, engine = pilot
    path = submit(client)
    claim = claim_next(engine)
    evidence = findings_for(claim)
    assert record_result(engine, claim, findings=evidence)
    request = client.post(f"{path}/cancel", headers=OPERATOR)
    assert request.status_code == 202
    assert request.json()["stage"] == "cancelling"
    assert not check_lease(engine, claim, renew=True)
    assert not record_result(engine, claim, report=summarize(evidence))
    acknowledge_stop(engine, claim)
    result = snapshot(client, path)
    assert result["stage"] == "cancelled"
    assert result["result_references"] == ["seeded-findings-v1"]
    assert (
        client.post(f"{path}/cancel", headers=OPERATOR).json()["version"]
        == result["version"]
    )
    assert [e["event_type"] for e in snapshot(client, f"{path}/events")["events"]][
        -3:
    ] == [
        "cancellation_requested",
        "late_result_ignored",
        "investigation_cancelled",
    ]


@pytest.mark.integration
@pytest.mark.parametrize("exhaustion", ["attempts", "deadline"])
def test_retry_backoff_and_budget_are_durable(pilot, exhaustion):
    client, engine = pilot
    path = submit(client)
    first = claim_next(engine)
    for attempt in (1, 2, 3):
        claim = first if attempt == 1 else claim_next(engine)
        assert claim.deadline == first.deadline
        assert claim.attempt == attempt
        if exhaustion == "deadline":
            with engine.begin() as connection:
                connection.execute(update(jobs).values(deadline=func.clock_timestamp()))
            assert not record_result(engine, claim, findings=findings_for(claim))
            assert claim_next(engine) is None
            break

        assert record_result(engine, claim, failure="synthetic_step_failed")
        if attempt < 3:
            with engine.begin() as connection:
                due, now = connection.execute(
                    select(jobs.c.available_at, func.clock_timestamp())
                ).one()
                assert (
                    5 * 2 ** (attempt - 1) - 1
                    < (due - now).total_seconds()
                    < 5 * 2 ** (attempt - 1) + 1
                )
            assert claim_next(engine) is None
            with engine.begin() as connection:
                connection.execute(
                    update(jobs).values(available_at=func.clock_timestamp())
                )

    assert claim_next(engine) is None
    failed = snapshot(client, path)
    assert failed["stage"] == "failed"
    assert failed["report"]["reason"] == (
        "deadline_exceeded" if exhaustion == "deadline" else "synthetic_step_failed"
    )


@pytest.mark.integration
def test_queue_age_page_bounds_and_atomic_checkpoint(pilot):
    client, engine = pilot
    path = submit(client)
    with engine.begin() as connection:
        connection.execute(
            update(jobs).values(
                created_at=func.clock_timestamp() - timedelta(seconds=121)
            )
        )
    assert client.get("/metrics").status_code == 401
    assert "ai_sre_queue_age_alert 1\n" in client.get("/metrics", headers=OPERATOR).text
    claim = claim_next(engine)
    with engine.begin() as connection:
        connection.execute(update(jobs).values(available_at=func.clock_timestamp()))
    assert claim_next(engine) is None
    assert "ai_sre_queue_age_alert 0\n" in client.get("/metrics", headers=OPERATOR).text
    for bad_query in (
        "limit=0",
        "limit=201",
        "limit=abc",
        "cursor=-1",
        "cursor=2147483648",
    ):
        invalid = client.get(f"{path}/events?{bad_query}", headers=OPERATOR)
        assert invalid.status_code == 422
        assert invalid.json()["code"] == "invalid_pagination"

    with engine.begin() as connection:
        connection.exec_driver_sql(
            "ALTER TABLE incident_events ADD CONSTRAINT reject_checkpoint "
            "CHECK (event_type != 'evidence_collected')"
        )
    with pytest.raises(IntegrityError):
        record_result(engine, claim, findings=findings_for(claim))
    assert current_job(engine).checkpoint is None
    assert snapshot(client, path)["stage"] == "collecting"
    assert len(snapshot(client, f"{path}/events")["events"]) == 2
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "ALTER TABLE incident_events DROP CONSTRAINT reject_checkpoint"
        )
    assert record_result(engine, claim, findings=findings_for(claim))
    for _ in range(51):
        submit(client)
    assert len(snapshot(client, f"{path}/events")["events"]) == 50
    assert len(snapshot(client, f"{path}/events?limit=200")["events"]) == 54


@pytest.mark.integration
def test_metrics_exclude_unscoped_durable_and_intake_activity(
    db_url, app_config, monkeypatch
):
    monkeypatch.setenv("PILOT_SCOPE", "checkout:staging,orders:staging")
    app = create_app()
    with TestClient(app) as all_services:
        submit(all_services, body=BODY.replace(b'"checkout"', b'"orders"'))
        broad = all_services.get("/metrics", headers=OPERATOR).text
        assert "ai_sre_queue_ready_jobs 1\n" in broad
        assert 'ai_sre_intake_responses_total{status="202"} 1\n' in broad
        claim = claim_next(app.state.engine)
        evidence = findings_for(claim)
        assert record_result(app.state.engine, claim, findings=evidence)
        assert record_result(app.state.engine, claim, report=summarize(evidence))

    monkeypatch.setenv("OPERATOR_SCOPE", "checkout:staging")
    with TestClient(create_app()) as checkout:
        path = submit(checkout)
        metrics = checkout.get("/metrics", headers=OPERATOR).text
        assert "ai_sre_queue_ready_jobs 1\n" in metrics
        assert "ai_sre_store_ready 1\n" in metrics
        assert 'ai_sre_jobs{state="completed"} 0\n' in metrics
        assert "ai_sre_worker_progress_timestamp_seconds 0\n" in metrics
        assert "ai_sre_lease_heartbeat_timestamp_seconds 0\n" in metrics
        assert "ai_sre_investigation_seconds_count 0\n" in metrics
        assert "ai_sre_intake_" not in metrics

    monkeypatch.setenv("PILOT_ORG", "other-org")
    with TestClient(create_app()) as other_org:
        assert other_org.get(path, headers=OPERATOR).status_code == 403
        metrics = other_org.get("/metrics", headers=OPERATOR).text
        assert "ai_sre_queue_ready_jobs 0\n" in metrics


@pytest.mark.integration
def test_upgrade_preserves_an_accepted_t01_job(pilot):
    client, engine = pilot
    alembic = Config(ROOT / "alembic.ini")
    command.downgrade(alembic, "0001_intake")
    incident_id, job_id = uuid4(), uuid4()
    with engine.begin() as connection:
        now = connection.scalar(select(func.clock_timestamp()))
        connection.execute(
            insert(incidents).values(
                id=incident_id,
                org="pilot",
                service="checkout",
                environment="staging",
                alertname="PythonHttp500",
                alert_identity="name:PythonHttp500",
                status="open",
                stage="queued",
                version=2,
                occurrences=2,
                first_occurrence_at=now,
                last_occurrence_at=now,
                created_at=now,
            )
        )
        connection.execute(
            insert(jobs).values(
                id=job_id, incident_id=incident_id, status="pending", created_at=now
            )
        )
        connection.execute(
            insert(intake_requests).values(
                org="pilot",
                source="alertmanager",
                request_key="existing",
                payload_digest="a" * 64,
                incident_id=incident_id,
                expires_at=now + timedelta(hours=1),
            )
        )
    command.upgrade(alembic, "head")
    claim = claim_next(engine)
    assert (
        claim.job_id == job_id
        and claim.incident_id == incident_id
        and claim.attempt == 1
    )
    with engine.connect() as connection:
        assert connection.scalar(select(intake_requests.c.incident_id)) == incident_id
        baseline = connection.execute(
            select(incident_events).order_by(incident_events.c.seq)
        ).first()
        assert baseline.data == {"backfilled": True}
    assert record_result(engine, claim, findings=findings_for(claim))
    assert record_result(engine, claim, report=summarize(findings_for(claim)))
    assert snapshot(client, f"/v1/incidents/{incident_id}")["occurrences"] == 2


def test_seeded_evidence_never_crosses_scope():
    from datetime import UTC, datetime

    async def check():
        when = datetime(2026, 1, 1, tzinfo=UTC)
        matching = await collect("checkout", "staging", "PythonHttp500", when)
        assert matching.observations
        assert summarize(matching) == summarize(
            await collect("checkout", "staging", "PythonHttp500", when)
        )
        for scope in (
            ("orders", "staging", "PythonHttp500"),
            ("checkout", "dev", "PythonHttp500"),
            ("checkout", "staging", "DifferentAlert"),
        ):
            missing = await collect(*scope, when)
            assert not missing.observations and missing.gaps
            assert summarize(missing).evidence_references == []

    asyncio.run(check())


def test_connector_timeout_is_bounded(monkeypatch):
    cancelled = False

    async def waits(*args):
        nonlocal cancelled
        try:
            await asyncio.sleep(10)
        finally:
            cancelled = True

    monkeypatch.setattr(runner, "collect", waits)
    assert runner.CONNECTOR_TIMEOUT == 30
    monkeypatch.setattr(runner, "CONNECTOR_TIMEOUT", 0.01)
    claim = runner.Claim(
        uuid4(),
        uuid4(),
        uuid4(),
        1,
        None,
        1,
        "checkout",
        "PythonHttp500",
        "staging",
        None,
        None,
    )
    with pytest.raises(TimeoutError):
        asyncio.run(runner._collect(claim))
    assert cancelled


@pytest.mark.integration
def test_process_caps_concurrency(pilot, monkeypatch):
    client, engine = pilot
    path = submit(client)
    first_id = UUID(path.rsplit("/", 1)[1])
    with engine.begin() as connection:
        # Separate legitimate jobs, each with its own incident.
        original = (
            connection.execute(select(incidents).where(incidents.c.id == first_id))
            .mappings()
            .one()
        )
        for i in range(4):
            identifier = uuid4()
            connection.execute(
                insert(incidents).values(
                    {
                        **dict(original),
                        "id": identifier,
                        "alert_identity": f"name:other{i}",
                    }
                )
            )
            connection.execute(
                insert(jobs).values(
                    id=uuid4(),
                    incident_id=identifier,
                    status="pending",
                    created_at=func.clock_timestamp(),
                )
            )

    async def check():
        started = 0
        collected = asyncio.Event()
        release = asyncio.Event()
        stopping = asyncio.Event()

        async def held(*args):
            nonlocal started
            started += 1
            if started == 3:
                collected.set()
            await release.wait()
            return await collect(*args)

        monkeypatch.setattr(runner, "collect", held)
        monkeypatch.setattr(runner, "POLL_SECONDS", 0.03)
        worker = asyncio.create_task(runner.serve(engine, stopping, 0))
        try:
            await asyncio.wait_for(collected.wait(), 3)
            await asyncio.sleep(0.15)
            assert started == 3
            with engine.connect() as connection:
                assert (
                    connection.scalar(
                        select(func.count())
                        .select_from(jobs)
                        .where(jobs.c.status == "pending")
                    )
                    == 2
                )
        finally:
            stopping.set()
            release.set()
            await asyncio.wait_for(worker, 3)

    asyncio.run(check())
