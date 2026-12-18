import asyncio
from datetime import UTC, datetime
from hashlib import sha256
from statistics import median
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select

from ai_sre.contracts import Alert
from ai_sre.inference.fake import ScriptedProvider, summarize
from ai_sre.inference.model import Draft
from ai_sre.investigation import PROMPT, conclude, prepare
from ai_sre.retrieval import search
from ai_sre.storage import jobs, model_attempts, record_intake
from ai_sre.storage.work import claim_next
from ai_sre.telemetry.seeded import collect
from ai_sre.worker.__main__ import run_investigation

SCOPE = ("pilot", "checkout", "staging")


def test_versioned_retrieval():
    documents = search(*SCOPE, "HTTP 500 triage")
    assert [item["kind"] for item in documents] == ["runbook", "historical"]
    for item in documents:
        raw = f"# {item['heading']}\n\n{item['excerpt']}\n".encode()
        assert sha256(raw).hexdigest() == item["revision"]
    assert search(*SCOPE, "unrelated") == []
    assert search("other", *SCOPE[1:], "HTTP 500") == []
    assert search(*SCOPE[:2], "production", "HTTP 500") == []


@pytest.mark.parametrize("case", ["reference", "denied", "incomplete", "contradictory"])
def test_frozen_handoffs(case):
    scope = SCOPE if case != "denied" else ("other", *SCOPE[1:])
    alert = "OtherAlert" if case == "incomplete" else "PythonHttp500"
    org, service, env = scope
    findings = asyncio.run(
        collect(service, env, alert, datetime(2026, 1, 1, tzinfo=UTC), org)
    )
    if case == "contradictory":
        assert any(item.http_status == 200 for item in findings.evidence)
        findings.evidence = [
            item for item in findings.evidence if item.source != "logs"
        ]
    findings.gaps.append("authorization: Bearer fake-secret contact@example.test")
    request, details = prepare(*scope, findings)
    draft = asyncio.run(ScriptedProvider().complete(request)).draft
    initial = conclude(summarize(findings), details, draft, revise=False)
    revised = conclude(summarize(findings), details, draft)
    assert request.prompt_version == sha256(PROMPT.encode()).hexdigest()
    assert "fake-secret" not in request.evidence + revised.model_dump_json()
    assert initial.classification == revised.classification == "inconclusive"
    assert len(revised.investigation["hypotheses"]) <= 3
    assert "traces" in revised.investigation["gaps"]
    assert initial.investigation["revision"] is None
    if case in {"denied", "incomplete"}:
        assert not details["guidance"]
        assert not details["observations"]
        assert revised.investigation["revision"] is None
    else:
        assert details["rollout_conflicts"]
        correction = revised.investigation["revision"]
        assert correction["candidate"] == "unknown"
        assert correction["evidence_references"][-1] == "deploy"
        assert set(correction["evidence_references"]) <= details["observations"].keys()
        assert details["observations"]["health"]["http_status"] == 200


@pytest.mark.parametrize("invalid", ["traces", "unknown-document"])
def test_bad_citations(invalid):
    findings = asyncio.run(collect(*SCOPE[1:], "PythonHttp500", datetime.now(UTC)))
    _, details = prepare(*SCOPE, findings)
    if invalid == "unknown-document":
        with pytest.raises(ValueError):
            Draft(candidate="rollout", evidence_references=[invalid])
    else:
        draft = Draft(candidate="rollout", evidence_references=[invalid])
        report = conclude(summarize(findings), details, draft)
        assert report.reason == "invalid_citation"
        assert report.investigation["draft"] is None


def test_prepare_and_conclude_accept_live_non_500_failures():
    from datetime import timedelta

    from ai_sre.evidence.pilot import Observation, PilotFindings

    now = datetime(2026, 1, 1, tzinfo=UTC)
    findings = PilotFindings(
        service="checkout",
        environment="staging",
        alert_started_at=now,
        collected_at=now,
        window_start=now - timedelta(minutes=10),
        window_end=now,
        observations=[],
        gaps=[],
        evidence=[
            Observation(
                source="logs",
                query="live/loki/error-logs",
                observed_at=now - timedelta(minutes=5),
                status="observed",
                error_category="database",
                summary="Loki recorded 4 database log entries in the incident window.",
                signal_count=4,
            ),
            Observation(
                source="deploy",
                query="live/deploy/webhook-events",
                observed_at=now - timedelta(minutes=1),
                status="observed",
            ),
        ],
    )
    request, details = prepare("pilot", "checkout", "staging", findings)
    assert details["failures"] == ["logs"]
    assert details["rollout_conflicts"] == ["logs"]
    report = conclude(summarize(findings), details, None)
    assert report.reason == "material_conflict"
    assert "Observed failures precede the recorded rollout" in report.summary


@pytest.mark.integration
def test_durable_reference_timing(db_url):
    engine = create_engine(db_url)
    elapsed, queue, active = [], [], []
    try:
        for _ in range(3):
            key = uuid4().hex
            alert = Alert(
                status="firing",
                startsAt=datetime.now(UTC),
                fingerprint=key,
                labels={
                    "service": "checkout",
                    "environment": "staging",
                    "alertname": "PythonHttp500",
                },
            )
            record_intake(engine, "pilot", key, "a" * 64, alert)
            claim = claim_next(engine)
            asyncio.run(run_investigation(engine, claim, 0))
            with engine.connect() as connection:
                job = connection.execute(
                    select(jobs).where(jobs.c.id == claim.job_id)
                ).one()
                attempt = connection.execute(
                    select(model_attempts).where(
                        model_attempts.c.job_id == claim.job_id
                    )
                ).one()
            details = job.report["investigation"]
            assert details["revision"]["candidate"] == "unknown"
            assert details["prompt_revision"] == attempt.prompt_version
            assert job.status == "completed"
            elapsed.append((job.finished_at - job.created_at).total_seconds())
            queue.append((job.first_claimed_at - job.created_at).total_seconds())
            active.append((job.finished_at - job.first_claimed_at).total_seconds())
    finally:
        engine.dispose()
    print(f"n=3 seconds: receipt-to-report={elapsed} queue={queue} active={active}")
    assert all(
        0 <= waited <= total for total, waited in zip(elapsed, queue, strict=True)
    )
    assert median(elapsed) <= 180
