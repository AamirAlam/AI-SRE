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
from ai_sre.evidence.pilot import PilotFindings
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
from ai_sre.inference.openai import OpenAI
from ai_sre.investigation import conclude, prepare, valid_citations
from ai_sre.storage.budget import SERVICE_MONTHLY_MICRODOLLARS, Stop, reserve, settle
from ai_sre.storage.work import Claim, check_lease

MODEL_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class ModelGateway:
    provider: Provider
    monthly_cap: Decimal
    service_cap: Decimal = SERVICE_MONTHLY_MICRODOLLARS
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
        details = None
        draft = None
        if isinstance(findings, PilotFindings):
            request, details = prepare(
                claim.org, claim.service, claim.environment, findings
            )
            report.evidence_references = request.references
        while True:
            decision = await asyncio.to_thread(
                reserve,
                engine,
                claim,
                self.provider,
                self.monthly_cap,
                request.prompt_version,
                self.service_cap,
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

            draft = result.draft
            if (
                draft is not None
                and details is not None
                and not valid_citations(draft, details["observations"])
            ):
                result = ModelResult("malformed", result.usage, result.request_id, 1)
                draft = None
            outcome = await asyncio.to_thread(
                settle, engine, claim, decision, self.provider, result
            )
            adapter = self.provider.adapter
            if outcome not in RETRYABLE:
                break

        report.adapter = adapter
        if outcome != "succeeded":
            report.reason = outcome
            report.handoff = "Review committed findings and check authorized telemetry."
            draft = None
        if details is not None:
            return conclude(report, details, draft)
        return report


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
    if adapter == "claude":
        prefix, key_name = "CLAUDE", "ANTHROPIC_API_KEY"
        model_pattern = r"claude-[a-z0-9.-]{1,93}"
    elif adapter == "openai":
        prefix, key_name = "OPENAI", "OPENAI_API_KEY"
        model_pattern = r"[a-z0-9][a-z0-9._-]{1,99}"
    else:
        raise ValueError("MODEL_PROVIDER must be scripted, claude, or openai")

    model = os.environ.get(f"{prefix}_MODEL", "")
    version = os.environ.get(f"{prefix}_PRICE_VERSION", "")
    key = os.environ.get(key_name, "")
    if not re.fullmatch(model_pattern, model):
        raise ValueError(f"{prefix}_MODEL requires an explicit model ID")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", version):
        raise ValueError(f"{prefix}_PRICE_VERSION requires a pricing revision")
    if (
        not key
        or not key.isascii()
        or not key.isprintable()
        or any(char.isspace() for char in key)
    ):
        raise ValueError(f"{key_name} requires a nonempty key without whitespace")
    price = Price(
        version,
        _number(f"{prefix}_INPUT_USD_PER_MTOK"),
        _number(f"{prefix}_OUTPUT_USD_PER_MTOK"),
    )
    monthly_cap = _number("MODEL_MONTHLY_ORG_CAP_USD") * 1_000_000
    service_cap_raw = os.environ.get("MODEL_MONTHLY_SERVICE_CAP_USD", "1").strip()
    service_cap = Decimal(service_cap_raw) * 1_000_000
    if service_cap <= 0:
        raise ValueError("MODEL_MONTHLY_SERVICE_CAP_USD must be positive")
    if adapter == "claude":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        provider = Claude
    else:
        headers = {"Authorization": f"Bearer {key}"}
        provider = OpenAI
    client = await resources.enter_async_context(
        httpx.AsyncClient(
            headers=headers, trust_env=False, timeout=MODEL_TIMEOUT_SECONDS
        )
    )
    return ModelGateway(provider(client, model, price), monthly_cap, service_cap)
