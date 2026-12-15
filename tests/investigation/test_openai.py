import asyncio
import json
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import create_engine, select

from ai_sre.contracts import Alert
from ai_sre.inference.gateway import ModelGateway
from ai_sre.inference.model import ModelRequest, Price
from ai_sre.inference.openai import OpenAI
from ai_sre.storage import jobs, model_attempts, record_intake
from ai_sre.storage.work import claim_next
from ai_sre.worker.__main__ import run_investigation

MODEL = "gpt-test-2026-01-01"
PRICE = Price("test-price-v1", Decimal(3), Decimal(15))


def completed(draft):
    return {
        "model": MODEL,
        "status": "completed",
        "usage": {
            "input_tokens": 30,
            "input_tokens_details": {"cached_tokens": 10},
            "output_tokens": 10,
            "output_tokens_details": {"reasoning_tokens": 2},
        },
        "output": [
            {"type": "reasoning"},
            {
                "type": "message",
                "content": [{"type": "output_text", "text": json.dumps(draft)}],
            },
        ],
    }


@pytest.mark.parametrize(
    ("changes", "outcome"),
    [
        ({}, "succeeded"),
        (
            {
                "status": "incomplete",
                "incomplete_details": {"reason": "max_output_tokens"},
            },
            "truncated",
        ),
        (
            {"output": [{"type": "message", "content": [{"type": "refusal"}]}]},
            "refused",
        ),
        ({"output": [{"type": "function_call"}]}, "malformed"),
        ({"usage": None}, "usage_unknown"),
        ({"model": "different-model"}, "usage_unknown"),
    ],
)
def test_openai_responses(changes, outcome):
    def reply(request):
        assert str(request.url) == "https://api.openai.com/v1/responses"
        body = json.loads(request.content)
        assert body["store"] is False and "tools" not in body
        assert body["model"] == MODEL and body["max_output_tokens"] == 256
        assert body["text"]["format"]["strict"] is True
        draft = {"candidate": "rollout", "evidence_references": ["logs", "deploy"]}
        return httpx.Response(
            200,
            headers={"x-request-id": "req_test"},
            json=completed(draft) | changes,
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            adapter = OpenAI(client, MODEL, PRICE)
            return await adapter.complete(
                ModelRequest(True, context={"observations": {}})
            )

    result = asyncio.run(run())
    assert result.outcome == outcome and result.request_id == "req_test"
    if outcome == "succeeded":
        assert result.draft.evidence_references == ["logs", "deploy"]
        assert result.usage.total == 40
        assert PRICE.microdollars(result.usage) == 240


@pytest.mark.integration
@pytest.mark.parametrize("citation", ["logs", "traces"])
def test_worker_settles_openai_and_checks_citations(db_url, citation):
    engine = create_engine(db_url)
    key = uuid4().hex

    def reply(request):
        context = json.loads(json.loads(request.content)["input"])
        assert context["observations"]["traces"]["status"] == "unavailable"
        return httpx.Response(
            200,
            json=completed({"candidate": "rollout", "evidence_references": [citation]}),
        )

    async def run(claim):
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            gateway = ModelGateway(OpenAI(client, MODEL, PRICE), Decimal(1_000_000))
            await run_investigation(engine, claim, 0, gateway)

    try:
        record_intake(
            engine,
            "pilot",
            key,
            "a" * 64,
            Alert(
                status="firing",
                startsAt=datetime.now(UTC),
                fingerprint=key,
                labels={
                    "service": "checkout",
                    "environment": "staging",
                    "alertname": "PythonHttp500",
                },
            ),
        )
        claim = claim_next(engine)
        asyncio.run(run(claim))
        with engine.connect() as connection:
            job = connection.execute(select(jobs)).one()
            attempts = connection.execute(select(model_attempts)).all()
    finally:
        engine.dispose()

    assert job.report["adapter"] == "openai-v1"
    assert job.report["classification"] == "inconclusive"
    assert all(row.actual_microdollars == 240 for row in attempts)
    if citation == "logs":
        assert [row.outcome for row in attempts] == ["succeeded"]
        assert job.report["investigation"]["revision"]["candidate"] == "unknown"
    else:
        assert [row.outcome for row in attempts] == ["malformed", "malformed"]
        assert job.report["reason"] == "malformed"
        assert job.report["investigation"]["draft"] is None
