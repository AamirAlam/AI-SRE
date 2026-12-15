import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.exc import SQLAlchemyError

from ai_sre.contracts import Alert, SeededFindings
from ai_sre.inference import gateway as inference
from ai_sre.inference.claude import Claude
from ai_sre.inference.fake import ScriptedProvider
from ai_sre.inference.gateway import ModelGateway
from ai_sre.inference.model import ModelRequest, ModelResult, Price, Usage
from ai_sre.storage import jobs, model_attempts, record_intake
from ai_sre.storage.budget import Reservation, Stop, reserve, settle
from ai_sre.storage.work import claim_next
from ai_sre.worker.__main__ import run_investigation

PRICE = Price("fixture-price-v1", Decimal(100), Decimal(100))
USAGE = Usage(input_tokens=12, output_tokens=8)
MODEL = "claude-test-20260101"


@pytest.fixture
def engine(db_url):
    database = create_engine(db_url)
    try:
        yield database
    finally:
        database.dispose()


def accepted(engine):
    key = uuid4().hex
    alert = Alert(
        status="firing",
        labels={
            "service": "checkout",
            "environment": "staging",
            "alertname": "PythonHttp500",
        },
        startsAt=datetime.now(UTC),
        fingerprint=key,
    )
    record_intake(engine, "pilot", key, "a" * 64, alert)
    return claim_next(engine)


def ledger(engine):
    with engine.connect() as connection:
        return connection.execute(
            select(model_attempts).order_by(model_attempts.c.attempt)
        ).all()


def persisted(engine, claim):
    with engine.connect() as connection:
        return connection.execute(select(jobs).where(jobs.c.id == claim.job_id)).one()


def scripted(*results, delay=0):
    provider = ScriptedProvider(results, delay=delay)
    provider.price = PRICE
    provider.complete = AsyncMock(wraps=provider.complete)
    return provider


def test_claude_only_accepts_complete_cited_output():
    def reply(request):
        body = json.loads(request.content)
        assert request.url.path == "/v1/messages"
        assert body["model"] == MODEL and body["max_tokens"] == 256
        assert body["messages"][0]["content"] == ModelRequest(True).evidence
        assert body["output_config"]["format"]["type"] == "json_schema"
        return httpx.Response(
            200,
            headers={"request-id": "req_test123"},
            json={
                "model": MODEL,
                "usage": {"input_tokens": 12, "output_tokens": 8},
                "stop_reason": "end_turn",
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            {
                                "classification": "inconclusive",
                                "evidence_references": ["seeded-findings-v1"],
                            }
                        ),
                    }
                ],
            },
        )

    async def verify():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            result = await Claude(client, MODEL, PRICE).complete(ModelRequest(True))
        assert result == ModelResult("succeeded", USAGE, "req_test123")

    asyncio.run(verify())


@pytest.mark.parametrize(
    ("status", "stop", "expected"),
    [
        (200, "end_turn", "malformed"),
        (200, "max_tokens", "truncated"),
        (200, "refusal", "refused"),
        (429, None, "rate_limited"),
        (401, None, "authentication_failed"),
        (503, None, "provider_unavailable"),
    ],
)
def test_claude_maps_failures_without_returning_provider_text(status, stop, expected):
    def reply(request):
        return httpx.Response(
            status,
            headers={"retry-after": "3"},
            json={
                "model": MODEL,
                "stop_reason": stop,
                "usage": {"input_tokens": 12, "output_tokens": 8},
                "content": [
                    {"type": "text", "text": "invalid payload with sensitive text"}
                ],
            },
        )

    async def verify():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            result = await Claude(client, MODEL, PRICE).complete(ModelRequest(True))
        assert result.outcome == expected
        if status == 429:
            assert result.retry_after == 3 and result.usage.total == 0
        if status == 503:
            assert result.usage is None

    asyncio.run(verify())


@pytest.mark.integration
def test_org_reservations_serialize_across_jobs_and_fence_duplicate_dispatch(engine):
    claims = [accepted(engine), accepted(engine)]
    provider = scripted()
    cap = PRICE.reserved_microdollars
    with ThreadPoolExecutor(max_workers=3) as pool:
        outcomes = list(
            pool.map(
                lambda claim: reserve(engine, claim, provider, cap),
                [*claims, claims[0]],
            )
        )
    grants = [outcome for outcome in outcomes if isinstance(outcome, Reservation)]
    assert len(grants) == 1
    assert len(ledger(engine)) == 1
    assert isinstance(reserve(engine, claims[1], provider, cap), Stop)
    assert provider.complete.await_count == 0


@pytest.mark.integration
def test_incident_money_and_token_limits_stop_before_dispatch(engine):
    price_over_cap = Price("fixture-too-costly", Decimal(300), Decimal(300))
    provider = scripted()
    provider.price = price_over_cap
    claim = accepted(engine)
    cap = Decimal(5_000_000)
    assert reserve(engine, claim, provider, cap).outcome == "budget_exhausted"
    assert ledger(engine) == []

    provider.price = PRICE
    reservation = reserve(engine, claim, provider, cap)
    settle(engine, claim, reservation, provider, ModelResult("malformed", USAGE))
    with engine.begin() as connection:
        connection.execute(
            update(model_attempts).values(
                retry_at=func.clock_timestamp(),
                input_tokens=148_000,
            )
        )
    asyncio.run(run_investigation(engine, claim, 0, ModelGateway(provider, cap)))
    job = persisted(engine, claim)
    assert job.report["reason"] == "budget_exhausted" and job.checkpoint["observations"]
    assert job.report["evidence_references"] == ["seeded-findings-v1"]
    assert provider.complete.await_count == 0


@pytest.mark.integration
def test_report_settles_two_malformed_attempts_and_preserves_findings(engine):
    provider = scripted(
        ModelResult("malformed", USAGE), ModelResult("malformed", USAGE)
    )
    claim = accepted(engine)
    asyncio.run(
        run_investigation(engine, claim, 0, ModelGateway(provider, Decimal(1_000_000)))
    )
    assert provider.complete.await_count == 2
    first, second = ledger(engine)
    assert first.outcome == second.outcome == "malformed"
    assert first.actual_microdollars == second.actual_microdollars == 2000
    assert second.started_at >= first.retry_at
    job = persisted(engine, claim)
    assert job.status == "completed" and job.checkpoint["observations"]
    assert job.report["classification"] == "inconclusive"
    assert job.report["reason"] == "malformed"


@pytest.mark.integration
def test_timeout_keeps_charge_reserved_and_blocks_another_job(engine):
    provider = scripted(ModelResult("succeeded", USAGE), delay=5)
    claim = accepted(engine)
    cap = PRICE.reserved_microdollars
    gateway = ModelGateway(provider, cap, timeout=0.01)
    asyncio.run(run_investigation(engine, claim, 0, gateway))
    other_claim = accepted(engine)
    asyncio.run(run_investigation(engine, other_claim, 0, gateway))
    (row,) = ledger(engine)
    assert row.outcome == "timeout" and row.actual_microdollars is None
    assert row.reserved_microdollars == cap
    assert persisted(engine, claim).report["reason"] == "timeout"
    assert persisted(engine, other_claim).report["reason"] == "budget_exhausted"
    assert provider.complete.await_count == 1


@pytest.mark.integration
def test_interrupted_settlement_is_not_dispatched_again_on_reclaim(engine, monkeypatch):
    claim = accepted(engine)
    provider = scripted(ModelResult("succeeded", USAGE))
    gateway = ModelGateway(provider, PRICE.reserved_microdollars)

    def fail(*args):
        raise SQLAlchemyError("settlement interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(inference, "settle", fail)
        asyncio.run(run_investigation(engine, claim, 0, gateway))
    assert persisted(engine, claim).checkpoint["observations"]
    assert ledger(engine)[0].outcome == "reserved"
    with engine.begin() as connection:
        connection.execute(
            update(jobs).values(
                lease_until=func.clock_timestamp() - timedelta(seconds=1),
                available_at=func.clock_timestamp() - timedelta(seconds=1),
            )
        )
    reclaimed = claim_next(engine)
    asyncio.run(run_investigation(engine, reclaimed, 0, gateway))
    assert reclaimed.attempt == 2
    assert provider.complete.await_count == 1
    assert persisted(engine, reclaimed).report["reason"] == "usage_unknown"


@pytest.mark.integration
def test_gateway_never_sends_or_records_arbitrary_findings(engine):
    secret = "authorization: Bearer secret-example contact@example.test"
    claim = accepted(engine)
    findings = SeededFindings(
        service="checkout",
        environment="staging",
        alert_started_at=datetime.now(UTC),
        observations=[secret],
        gaps=[secret],
    )

    def reply(request):
        assert secret.encode() not in request.content
        assert str(claim.job_id).encode() not in request.content
        assert ModelRequest(False).evidence.encode() in request.content
        return httpx.Response(429, headers={"retry-after": "3600"}, text=secret)

    async def verify():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            gateway = ModelGateway(Claude(client, MODEL, PRICE), Decimal(1_000_000))
            report = await gateway.summarize(engine, claim, findings)
        assert report.reason == "rate_limited"
        assert secret not in report.model_dump_json()

    asyncio.run(verify())
    assert secret not in repr(ledger(engine))
