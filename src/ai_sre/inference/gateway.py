import asyncio
import os
import re
from contextlib import AsyncExitStack
from dataclasses import dataclass
from decimal import Decimal
from time import monotonic

import httpx
from sqlalchemy.engine import Engine

from ai_sre.contracts import SeededFindings, SeededReport
from ai_sre.inference.claude import Claude
from ai_sre.inference.fake import ScriptedProvider, summarize
from ai_sre.inference.model import (
    RETRYABLE,
    ModelRequest,
    ModelResult,
    Price,
    Provider,
    Usage,
)
from ai_sre.storage.budget import Stop, reserve, settle
from ai_sre.storage.work import Claim, check_lease

MODEL_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class ModelGateway:
    provider: Provider
    monthly_cap: Decimal
    timeout: float = MODEL_TIMEOUT_SECONDS

    async def summarize(
        self, engine: Engine, claim: Claim, findings: SeededFindings
    ) -> SeededReport | None:
        report = summarize(findings)
        # The model only receives the fixed synthetic prompt and an allowlisted
        # observation. Scope labels, raw findings, and identifiers stay local.
        request = ModelRequest(
            findings.service == "checkout"
            and findings.environment == "staging"
            and findings.observations
            == ["Seed fixture shows checkout requests returning HTTP 500."]
        )
        while True:
            decision = await asyncio.to_thread(
                reserve, engine, claim, self.provider, self.monthly_cap
            )
            if isinstance(decision, Stop):
                if decision.outcome == "lease_stopped":
                    return None
                if decision.wait_seconds:
                    await asyncio.sleep(decision.wait_seconds)
                    continue
                outcome, adapter = decision.outcome, decision.adapter
                break

            current = await asyncio.to_thread(check_lease, engine, claim)
            remaining = claim.monotonic_deadline - monotonic()
            if not current or remaining <= 0:
                await asyncio.to_thread(
                    settle,
                    engine,
                    claim,
                    decision,
                    self.provider,
                    ModelResult(
                        "not_dispatched", Usage(input_tokens=0, output_tokens=0)
                    ),
                )
                return None
            try:
                async with asyncio.timeout(min(self.timeout, remaining)):
                    result = await self.provider.complete(request)
            except TimeoutError:
                result = ModelResult("timeout")

            outcome = await asyncio.to_thread(
                settle, engine, claim, decision, self.provider, result
            )
            adapter = self.provider.adapter
            if outcome not in RETRYABLE:
                break

        if outcome == "succeeded":
            return report.model_copy(
                update={"adapter": adapter, "evidence_references": request.references}
            )
        return report.model_copy(
            update={
                "adapter": adapter,
                "reason": outcome,
                "handoff": "Review committed findings and check authorized telemetry.",
            }
        )


OFFLINE_GATEWAY = ModelGateway(ScriptedProvider(), Decimal(1_000_000))


def _number(name: str) -> Decimal:
    value = os.environ.get(name, "")
    if not re.fullmatch(r"\d{1,9}(\.\d{1,6})?", value) or Decimal(value) <= 0:
        raise ValueError(f"{name} requires a positive numeric value")
    return Decimal(value)


async def configured_gateway(resources: AsyncExitStack) -> ModelGateway:
    adapter = os.environ.get("MODEL_PROVIDER", "scripted")
    if adapter == "scripted":
        return OFFLINE_GATEWAY
    if adapter != "claude":
        raise ValueError("MODEL_PROVIDER must be scripted or claude")
    model = os.environ.get("CLAUDE_MODEL", "")
    version = os.environ.get("CLAUDE_PRICE_VERSION", "")
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not re.fullmatch(r"claude-[a-z0-9.-]{1,93}", model):
        raise ValueError("CLAUDE_MODEL requires an explicit Claude model ID")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", version):
        raise ValueError("CLAUDE_PRICE_VERSION requires a pricing revision")
    if not key or not key.isascii() or any(char.isspace() for char in key):
        raise ValueError("ANTHROPIC_API_KEY is required for Claude")
    price = Price(
        version,
        _number("CLAUDE_INPUT_USD_PER_MTOK"),
        _number("CLAUDE_OUTPUT_USD_PER_MTOK"),
    )
    monthly_cap = _number("MODEL_MONTHLY_ORG_CAP_USD") * 1_000_000
    client = await resources.enter_async_context(
        httpx.AsyncClient(
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            trust_env=False,
            timeout=MODEL_TIMEOUT_SECONDS,
        )
    )
    return ModelGateway(Claude(client, model, price), monthly_cap)
