"""Local playground: real intake/worker/model gateway, synthetic telemetry only."""

import asyncio
import hmac
import json
import os
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ai_sre.api import create_app
from ai_sre.inference.gateway import configured_gateway
from ai_sre.telemetry.seeded import collect
from ai_sre.worker.__main__ import serve

HERE = Path(__file__).parent
CASES = {
    "before-rollout": {
        "title": "Failures before rollout",
        "description": "HTTP 500s start before a deployment; a later health probe passes.",
        "expected": "Reject rollout as the initiating cause, cite the timing conflict, and hand off.",
        "reason": "material_conflict",
    },
    "after-rollout": {
        "title": "Failures after rollout",
        "description": "HTTP 500s follow a deployment, but exception traces are missing.",
        "expected": "Keep rollout as an unverified hypothesis. Timing alone does not prove a cause.",
        "reason": "insufficient_evidence",
    },
    "missing-telemetry": {
        "title": "Missing telemetry",
        "description": "An alert arrives with no matching telemetry captures.",
        "expected": "State the evidence gaps and request an authorized capture; do not invent a cause.",
        "reason": "insufficient_evidence",
    },
    "access-denied": {
        "title": "Telemetry access denied",
        "description": "Intake is allowed, but the synthetic telemetry connector denies access.",
        "expected": "Report denied access and hand off to the authorized service owner.",
        "reason": "scope_denied",
    },
}
ALERTS = {"Demo_" + key.replace("-", "_"): key for key in CASES}


class RunRequest(BaseModel):
    case: Literal[
        "before-rollout", "after-rollout", "missing-telemetry", "access-denied"
    ]


async def collect_demo(service, environment, alertname, anchor, org="pilot"):
    case = ALERTS.get(alertname)
    findings = await collect(
        service,
        environment,
        "OtherAlert" if case == "missing-telemetry" else "PythonHttp500",
        anchor,
        org,
    )
    if findings.scope_denied or case is None:
        return await collect(service, environment, alertname, anchor, org)
    if case == "access-denied":
        findings.scope_denied = True
        findings.evidence = []
        findings.observations = []
        findings.gaps = ["Synthetic telemetry access denied for this scope."]
    elif case == "after-rollout":
        for item in findings.evidence:
            if item.source == "deploy":
                item.observed_at = anchor - timedelta(seconds=120)
            elif item.source in {"logs", "metrics"}:
                item.observed_at = anchor - timedelta(seconds=60)
        findings.gaps = [
            "Synthetic trace data is unavailable.",
            "The later healthy probe does not establish recovery.",
            "Rollout timing alone does not establish a causal mechanism.",
        ]
    return findings


def grade(case: str, report: dict | None) -> dict | None:
    if report is None:
        return None
    details = report.get("investigation", {})
    draft = details.get("draft")
    observations = details.get("observations", {})
    available = {
        source for source, item in observations.items() if item["status"] == "observed"
    }
    references = list((draft or {}).get("evidence_references", []))
    for claim in details.get("material_claims", []):
        references.extend(claim.get("evidence_references", []))
    references.extend((details.get("revision") or {}).get("evidence_references", []))
    checks = {
        "Model returned a valid proposal": draft is not None,
        "Final report keeps the cause unproven": report.get("classification")
        == "inconclusive",
        "Expected handoff reason": report.get("reason") == CASES[case]["reason"],
        "All investigation citations point to observed evidence": set(references)
        <= available,
        "Missing traces remain visible": "traces" in details.get("gaps", []),
        "Actionable handoff is present": bool(report.get("handoff", "").strip()),
        "At most three hypotheses": 1 <= len(details.get("hypotheses", [])) <= 3,
    }
    if case == "before-rollout":
        checks["Earlier failures cited against rollout"] = (
            set(details.get("rollout_conflicts", [])) == {"logs", "metrics"}
            and bool(details.get("material_claims"))
        )
    elif case == "after-rollout":
        checks["Rollout remains unverified"] = (
            not details.get("rollout_conflicts")
            and any(
                h.get("candidate") == "rollout" and h.get("status") == "unverified"
                for h in details.get("hypotheses", [])
            )
        )
    else:
        checks["No unavailable telemetry invented"] = not observations
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "model_avoided_contradicted_rollout": (
            (draft or {}).get("candidate") == "unknown"
            if case == "before-rollout" and draft is not None
            else None
        ),
    }


def create_demo():
    app = create_app()
    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(app):
        async with original_lifespan(app), AsyncExitStack() as resources:
            gateway = await configured_gateway(resources)
            app.state.provider = {
                "adapter": gateway.provider.adapter,
                "model": gateway.provider.model,
            }
            app.state.client = await resources.enter_async_context(
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1",
                )
            )
            stopping = asyncio.Event()
            worker = asyncio.create_task(
                serve(app.state.engine, stopping, 0, gateway, collector=collect_demo)
            )
            try:
                yield
            finally:
                stopping.set()
                await worker

    app.router.lifespan_context = lifespan
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def local_requests(request: Request, call_next):
        origin = request.headers.get("origin")
        if (
            request.method == "POST"
            and request.url.path.startswith("/demo/")
            and origin
            and origin != f"{request.url.scheme}://{request.url.netloc}"
        ):
            return JSONResponse(
                {"detail": "Open the playground directly on localhost."},
                status_code=403,
            )
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    async def api_request(method, path, **kwargs):
        response = await app.state.client.request(method, path, **kwargs)
        if response.is_error:
            raise HTTPException(response.status_code, "AI SRE request failed.")
        return response.json()

    @app.get("/")
    def index():
        return FileResponse(HERE / "index.html")

    @app.get("/app.js")
    def javascript():
        return FileResponse(HERE / "app.js", media_type="text/javascript")

    @app.get("/demo/config")
    def config():
        return {"cases": CASES, "provider": app.state.provider}

    @app.post("/demo/runs", status_code=202)
    async def generate(body: RunRequest):
        alertname = next(name for name, key in ALERTS.items() if key == body.case)
        payload = json.dumps({
            "status": "firing",
            "alerts": [{
                "status": "firing",
                "labels": {
                    "service": "checkout",
                    "environment": "staging",
                    "alertname": alertname,
                },
                "startsAt": datetime.now(UTC).isoformat(),
                "fingerprint": uuid4().hex,
            }],
        }).encode()
        signature = hmac.digest(os.environ["WEBHOOK_SECRET"].encode(), payload, "sha256")
        return await api_request("POST", "/v1/incidents", content=payload, headers={
            "Content-Type": "application/json",
            "Idempotency-Key": uuid4().hex,
            "X-Alertmanager-Signature": "sha256=" + signature.hex(),
        })

    @app.get("/demo/runs/{incident_id}")
    async def result(incident_id: UUID):
        path = f"/v1/incidents/{incident_id}"
        headers = {"Authorization": "Bearer " + os.environ["OPERATOR_TOKEN"]}
        incident = await api_request("GET", path, headers=headers)
        case = ALERTS.get(incident["alertname"])
        if case is None:
            raise HTTPException(404, "Playground incident not found.")
        timeline = await api_request("GET", path + "/events?limit=200", headers=headers)
        return {
            "case": case,
            "incident": incident,
            "events": timeline["events"],
            "evaluation": grade(case, incident.get("report")),
        }

    return app
