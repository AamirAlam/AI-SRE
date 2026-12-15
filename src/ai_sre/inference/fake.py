import asyncio
from collections.abc import Iterable
from decimal import Decimal
from typing import Literal

from ai_sre.contracts import SeededFindings, SeededReport
from ai_sre.inference.model import Draft, ModelRequest, ModelResult, Price, Usage


def summarize(findings: SeededFindings) -> SeededReport:
    summary = (
        "Seeded HTTP 500 evidence is inconclusive."
        if findings.observations
        else "No matching synthetic telemetry is available."
    )
    return SeededReport(
        summary=f"{findings.service} ({findings.environment}): {summary}",
        evidence_references=["seeded-findings-v1"] if findings.observations else [],
        handoff="Check scoped request logs and compare error onset with deployment history.",
    )


class ScriptedProvider:
    adapter: Literal["scripted-fake-v1"] = "scripted-fake-v1"
    model = "scripted"
    price = Price("free-scripted-v1", Decimal(0), Decimal(0))

    def __init__(
        self, results: Iterable[ModelResult] | None = None, *, delay: float = 0
    ) -> None:
        self.results = iter(results) if results is not None else None
        self.delay = delay

    async def complete(self, request: ModelRequest) -> ModelResult:
        await asyncio.sleep(self.delay)
        if self.results is not None:
            return next(self.results)
        draft = None
        if request.context is not None:
            observed = request.context["observations"]
            candidate = (
                "rollout"
                if observed.get("deploy", {}).get("status") == "observed"
                else "unknown"
            )
            draft = Draft(
                candidate=candidate,
                evidence_references=[
                    source
                    for source, item in observed.items()
                    if item["status"] == "observed"
                ],
            )
        return ModelResult(
            "succeeded", Usage(input_tokens=32, output_tokens=16), draft=draft
        )
