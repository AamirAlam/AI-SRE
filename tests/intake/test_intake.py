import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select, update

from ai_sre.api import create_app
from ai_sre.storage import incidents, intake_requests, jobs

ALERT = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "alerts"
    / "checkout-http-500.json"
)
SECRET = "synthetic-alertmanager-secret"
TOKEN = "synthetic-operator-token"
OPERATOR = {"Authorization": f"Bearer {TOKEN}"}
INTAKE = "/v1/incidents"


@pytest.fixture
def app_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused/unused")
    monkeypatch.setenv("WEBHOOK_SECRET", SECRET)
    monkeypatch.setenv("OPERATOR_TOKEN", TOKEN)
    monkeypatch.setenv("PILOT_ORG", "pilot")
    monkeypatch.setenv("PILOT_SCOPE", "checkout:staging")
    monkeypatch.delenv("OPERATOR_SCOPE", raising=False)


def signed(body, key):
    return {
        "X-Alertmanager-Signature": "sha256="
        + hmac.digest(SECRET.encode(), body, "sha256").hex(),
        "Idempotency-Key": key,
        "Content-Type": "application/json",
    }


def submit(client, key, body=None):
    if body is None:
        body = ALERT.read_bytes()
    return client.post(INTAKE, content=body, headers=signed(body, key))


def counts(engine):
    with engine.connect() as connection:
        return tuple(
            connection.scalar(select(func.count()).select_from(table))
            for table in (incidents, jobs, intake_requests)
        )


def test_authentication_and_validation_before_db(app_env):
    body = ALERT.read_bytes()
    with TestClient(create_app()) as client:
        assert client.get("/health/live").json() == {"status": "live"}
        assert client.post(INTAKE, content=body).status_code == 401
        assert (
            client.post(
                INTAKE, content=body + b" ", headers=signed(body, "x")
            ).status_code
            == 401
        )
        assert (
            client.post(INTAKE, content=body, headers=signed(body, "")).status_code
            == 422
        )
        assert submit(client, "bad", b"{}").status_code == 422
        assert (
            submit(
                client, "duplicate", b'{"status":"firing","status":"resolved"}'
            ).status_code
            == 422
        )
        assert submit(client, "large", b" " * (64 * 1024 + 1)).status_code == 413
        payload = json.loads(body)
        payload["alerts"][0]["labels"]["environment"] = "production"
        assert (
            submit(client, "forbidden", json.dumps(payload).encode()).status_code == 403
        )
        payload["alerts"][0]["labels"].pop("environment")
        invalid = submit(client, "invalid", json.dumps(payload).encode())
        assert invalid.status_code == 422
        assert invalid.json()["request_id"]
        missing = client.get(f"{INTAKE}/invalid-id")
        assert missing.status_code == 401
        assert missing.headers["WWW-Authenticate"] == "Bearer"
        assert client.get(f"{INTAKE}/invalid-id", headers=OPERATOR).status_code == 404


@pytest.fixture
def api(app_env, db_url):
    app = create_app()
    with TestClient(app) as client:
        yield client, app.state.engine


@pytest.mark.integration
def test_commit_precedes_acknowledgement_and_real_transaction_rollback(api):
    client, engine = api
    with engine.begin() as connection:
        connection.exec_driver_sql("""
            CREATE FUNCTION fail_intake_commit() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
              RAISE EXCEPTION 'synthetic precommit failure';
            END;
            $$;
        """)
        connection.exec_driver_sql("""
            CREATE CONSTRAINT TRIGGER fail_intake_commit
            AFTER INSERT ON intake_requests
            DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION fail_intake_commit()
        """)
    failed = submit(client, "commit-failure")
    assert failed.status_code == 503
    assert "synthetic precommit failure" not in failed.text
    assert counts(engine) == (0, 0, 0)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TRIGGER fail_intake_commit ON intake_requests")

    at_commit, can_commit = Event(), Event()

    def hold_commit(connection):
        at_commit.set()
        assert can_commit.wait(timeout=10)

    event.listen(engine, "commit", hold_commit)
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            response = executor.submit(submit, client, "commit-failure")
            try:
                assert at_commit.wait(timeout=10)
                assert counts(engine) == (0, 0, 0)
                assert not response.done()
            finally:
                can_commit.set()
            accepted = response.result(timeout=10)
    finally:
        event.remove(engine, "commit", hold_commit)
    assert accepted.status_code == 202
    assert counts(engine) == (1, 1, 1)
    with engine.connect() as connection:
        assert connection.scalar(select(jobs.c.status)) == "pending"
    assert client.get("/health/ready").status_code == 200


@pytest.mark.integration
def test_concurrent_replay_conflict_open_recurrence_and_restart(api, monkeypatch):
    client, engine = api
    body = ALERT.read_bytes()
    payload = json.loads(body)
    gate = Barrier(6)

    def deliver():
        gate.wait(timeout=10)
        return submit(client, "delivery-1")

    with ThreadPoolExecutor(max_workers=6) as executor:
        responses = [executor.submit(deliver) for _ in range(6)]
        accepted = [response.result(timeout=15) for response in responses]
    assert all(response.status_code == 202 for response in accepted)
    original = accepted[0].json()
    assert all(response.json() == original for response in accepted)
    assert counts(engine) == (1, 1, 1)
    assert (
        submit(
            client, "delivery-1", json.dumps(payload, sort_keys=True).encode()
        ).json()
        == original
    )

    payload["alerts"][0]["annotations"]["summary"] = "synthetic-sensitive-annotation"
    changed = json.dumps(payload).encode()
    assert submit(client, "delivery-1", changed).status_code == 409
    status = client.get(original["status_url"], headers=OPERATOR).json()
    assert status["occurrences"] == 1
    assert status["version"] == 1
    assert status["stage"] == "queued"
    assert status["status"] == "open"
    assert status["result_references"] == []

    # A separate key is a distinct occurrence even if the alert identity is unchanged.
    assert submit(client, "delivery-2", changed).json() == original
    assert counts(engine) == (1, 1, 2)

    with TestClient(create_app()) as restarted:
        assert submit(restarted, "delivery-1").json() == original
        status = restarted.get(original["status_url"], headers=OPERATOR)
        assert status.status_code == 200
        assert status.json()["occurrences"] == 2
        assert status.json()["version"] == 2
        assert "synthetic-sensitive-annotation" not in status.text
        assert restarted.get(original["status_url"]).status_code == 401

    monkeypatch.setenv("OPERATOR_SCOPE", "catalog:staging")
    with TestClient(create_app()) as restricted:
        assert (
            restricted.get(original["status_url"], headers=OPERATOR).status_code == 403
        )


@pytest.mark.integration
def test_closed_incident_history_and_expired_delivery_key(api):
    client, engine = api
    original = submit(client, "original").json()
    with engine.begin() as connection:
        connection.execute(
            update(incidents)
            .where(incidents.c.id == UUID(original["incident_id"]))
            .values(status="closed", stage="closed", closed_at=func.now())
        )
    assert submit(client, "original").json() == original
    next_delivery = submit(client, "repeat")
    assert next_delivery.status_code == 202
    recurrence = next_delivery.json()
    assert recurrence["incident_id"] != original["incident_id"]
    status = client.get(recurrence["status_url"], headers=OPERATOR).json()
    assert status["previous_incident_id"] == original["incident_id"]
    assert status["occurrences"] == 1
    assert counts(engine) == (2, 2, 2)

    with engine.begin() as connection:
        connection.execute(
            update(intake_requests)
            .where(intake_requests.c.request_key == "original")
            .values(expires_at=func.now())
        )
    assert submit(client, "original").json() == recurrence
    assert counts(engine) == (2, 2, 2)


@pytest.mark.integration
def test_local_monitor_lists_only_in_scope_incidents(db_url, app_env, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", db_url.render_as_string(hide_password=False))
    monkeypatch.setenv("LOCAL_MONITOR", "1")
    monkeypatch.setenv("PILOT_SCOPE", "checkout:staging,other:staging")
    monkeypatch.setenv("OPERATOR_SCOPE", "checkout:staging")
    browser = {"Sec-Fetch-Site": "same-origin", "X-AI-SRE-Monitor": "1"}
    with TestClient(create_app(), base_url="http://127.0.0.1:8000") as client:
        accepted = submit(client, "monitor-visible").json()
        other = json.loads(ALERT.read_bytes())
        other["alerts"][0]["labels"]["service"] = "other"
        assert (
            submit(client, "monitor-hidden", json.dumps(other).encode()).status_code
            == 202
        )

        assert client.get(INTAKE).status_code == 401
        assert (
            client.get(
                INTAKE, headers=browser | {"Sec-Fetch-Site": "cross-site"}
            ).status_code
            == 401
        )
        assert (
            client.get(INTAKE, headers=browser | {"Host": "other.example"}).status_code
            == 401
        )
        visible = client.get(INTAKE, headers=browser).json()["incidents"]
        assert [row["incident_id"] for row in visible] == [accepted["incident_id"]]
        assert visible[0]["stage"] == "queued"
        path = accepted["status_url"]
        assert client.get(path, headers=browser).status_code == 200
        assert client.get(f"{path}/events", headers=browser).status_code == 200
        assert client.post(f"{path}/cancel", headers=browser).status_code == 401
