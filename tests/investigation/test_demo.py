import asyncio
from datetime import UTC, datetime
from pathlib import Path
from runpy import run_path
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from ai_sre.inference.fake import ScriptedProvider, summarize
from ai_sre.investigation import conclude, prepare
from ai_sre.storage import model_attempts

demo = run_path(str(Path(__file__).resolve().parents[2] / "docs/demo/app.py"))
ALERTS, CASES, collect_demo, create_demo, grade = (
    demo[name] for name in ("ALERTS", "CASES", "collect_demo", "create_demo", "grade")
)


@pytest.mark.parametrize("alertname,case", ALERTS.items())
def test_demo_outcomes_and_truth_separation(alertname, case):
    findings = asyncio.run(
        collect_demo("checkout", "staging", alertname, datetime.now(UTC))
    )
    request, details = prepare("pilot", "checkout", "staging", findings)
    assert CASES[case]["expected"] not in request.evidence
    assert case not in request.evidence
    draft = asyncio.run(ScriptedProvider().complete(request)).draft
    report = conclude(summarize(findings), details, draft)
    result = grade(case, report.model_dump(mode="json"))
    assert result["passed"], result
    if case == "before-rollout":
        # A wrong model proposal must remain visible even when the critic catches it.
        assert draft.candidate == "rollout"
        assert result["model_avoided_contradicted_rollout"] is False
        assert "precede" in report.summary
    elif case == "after-rollout":
        assert details["rollout_conflicts"] == []
        assert report.investigation["critic"] == "mechanism_unverified"
    else:
        assert draft.candidate == "unknown"
        assert not details["observations"]


def test_demo_grader_fails_wrong_reasons_and_fabricated_citations():
    assert grade("before-rollout", None) is None
    findings = asyncio.run(
        collect_demo("checkout", "staging", "Demo_before_rollout", datetime.now(UTC))
    )
    request, details = prepare("pilot", "checkout", "staging", findings)
    draft = asyncio.run(ScriptedProvider().complete(request)).draft
    report = conclude(summarize(findings), details, draft).model_dump(mode="json")
    report["reason"] = "authentication_failed"
    assert not grade("before-rollout", report)["passed"]
    report["reason"] = "material_conflict"
    report["investigation"]["draft"]["evidence_references"].append("traces")
    assert not grade("before-rollout", report)["passed"]
    denied = asyncio.run(
        collect_demo("orders", "production", "Demo_after_rollout", datetime.now(UTC))
    )
    assert denied.scope_denied and not denied.evidence


@pytest.fixture
def demo_config(monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "test-demo-webhook")
    monkeypatch.setenv("OPERATOR_TOKEN", "test-demo-operator")
    monkeypatch.setenv("PILOT_ORG", "pilot")
    monkeypatch.setenv("PILOT_SCOPE", "checkout:staging")
    monkeypatch.setenv("OPERATOR_SCOPE", "checkout:staging")
    monkeypatch.setenv("MODEL_PROVIDER", "scripted")


def test_demo_rejects_invalid_cases_cross_origin_and_untrusted_hosts(
    demo_config, monkeypatch
):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused@127.0.0.1/unused")
    app = create_demo()
    try:
        # No lifespan/database is needed to reject these requests.
        client = TestClient(app, base_url="http://127.0.0.1")
        assert client.post("/demo/runs", json={"case": "arbitrary-target"}).status_code == 422
        assert client.post(
            "/demo/runs",
            json={"case": "before-rollout"},
            headers={"Origin": "https://untrusted.example"},
        ).status_code == 403
        assert client.get("/", headers={"Host": "untrusted.example"}).status_code == 400
        assert client.get("/v1/incidents/00000000-0000-0000-0000-000000000000").status_code == 401
        assert client.get("/").status_code == 200
        assert "default-src 'self'" in client.get("/").headers["content-security-policy"]
        assert client.get("/app.js").status_code == 200
    finally:
        app.state.engine.dispose()


@pytest.mark.integration
def test_demo_real_intake_worker_reports_and_budget_ledger(db_url, demo_config):
    app = create_demo()
    with TestClient(app, base_url="http://127.0.0.1") as client:
        config = client.get("/demo/config").json()
        assert config["provider"]["model"] == "scripted"
        identifiers = []
        for case in [*CASES, "before-rollout"]:
            response = client.post("/demo/runs", json={"case": case})
            assert response.status_code == 202, response.text
            identifier = response.json()["incident_id"]
            identifiers.append(identifier)
            deadline = monotonic() + 15
            while monotonic() < deadline:
                response = client.get(f"/demo/runs/{identifier}")
                assert response.status_code == 200, response.text
                run = response.json()
                if run["evaluation"]:
                    break
                sleep(0.05)
            assert run["incident"]["stage"] == "completed", run
            assert run["evaluation"]["passed"], run
            assert run["incident"]["status"] == "open"
            assert [e["event_type"] for e in run["events"]] == [
                "incident_accepted", "lease_claimed",
                *(["security_scope_denied"] if case == "access-denied" else []),
                "evidence_collected",
                "investigation_completed",
            ]
            text = response.text
            assert "test-demo-webhook" not in text and "test-demo-operator" not in text
        assert len(set(identifiers)) == 5
        with app.state.engine.connect() as connection:
            attempts = connection.execute(select(model_attempts)).all()
        assert len(attempts) == 5
        assert all(a.outcome == "succeeded" for a in attempts)
