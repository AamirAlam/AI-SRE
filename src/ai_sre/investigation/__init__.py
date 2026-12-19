from datetime import datetime
from hashlib import sha256
from pathlib import Path

from ai_sre.contracts import SeededReport
from ai_sre.evidence.pilot import PilotFindings
from ai_sre.inference.model import Draft, ModelRequest
from ai_sre.retrieval import search

PROMPT = Path(__file__).with_name("prompt.txt").read_text()
PROMPT_REVISION = sha256(PROMPT.encode()).hexdigest()


def prepare(
    org: str, service: str, environment: str, findings: PilotFindings
) -> tuple[ModelRequest, dict]:
    observations = {}
    scope_denied = (
        findings.scope_denied
        or (org, service, environment) != ("pilot", "checkout", "staging")
        or (findings.service, findings.environment) != (service, environment)
    )
    if (
        not scope_denied
        and findings.window_start is not None
        and findings.window_end is not None
    ):
        for item in findings.evidence:
            if not (
                item.query.startswith(("synthetic/", "live/"))
                and findings.window_start <= item.observed_at <= findings.window_end
            ):
                continue
            value = item.model_dump(mode="json")
            if item.status != "observed":
                value["http_status"] = None
                value["error_category"] = None
                value["summary"] = None
                value["signal_count"] = None
            observations.setdefault(item.source, value)
    guidance = (
        search(
            org,
            service,
            environment,
            "backend error failure timeout database upstream rollout traces",
        )
        if (
            observations
            and not any(item["status"] == "denied" for item in observations.values())
        )
        else []
    )
    failures = [
        source
        for source in ("logs", "metrics", "health", "traces")
        if observations.get(source, {}).get("http_status") == 500
        or observations.get(source, {}).get("error_category") is not None
    ]
    deploy = observations.get("deploy", {})
    earlier = [
        source
        for source in failures
        if deploy.get("status") == "observed"
        and datetime.fromisoformat(observations[source]["observed_at"])
        < datetime.fromisoformat(deploy["observed_at"])
    ]
    gaps = [
        source
        for source in ("logs", "metrics", "traces", "deploy", "health")
        if observations.get(source, {}).get("status") != "observed"
    ]
    details = {
        "version": 1,
        "prompt_revision": PROMPT_REVISION,
        "observations": observations,
        "capture": findings.model_dump(
            mode="json", include={"collected_at", "window_start", "window_end"}
        ),
        "guidance": guidance,
        "gaps": gaps,
        "failures": failures,
        "rollout_conflicts": earlier,
        "scope_denied": scope_denied,
    }
    request = ModelRequest(
        bool(failures),
        context={"observations": observations, "guidance": guidance, "gaps": gaps},
        prompt=PROMPT,
        prompt_version=PROMPT_REVISION,
    )
    return request, details


def valid_citations(draft: Draft, observations: dict) -> bool:
    return set(draft.evidence_references) <= {
        source for source, item in observations.items() if item["status"] == "observed"
    }


class InvestigationReport(SeededReport):
    investigation: dict


def conclude(
    report: SeededReport, details: dict, draft: Draft | None, *, revise: bool = True
) -> InvestigationReport:
    observations = details["observations"]
    conflicts = details["rollout_conflicts"]
    if draft and not valid_citations(draft, observations):
        draft = None
        report = report.model_copy(update={"reason": "invalid_citation"})
    decision = "handoff"
    revision = None
    if draft and draft.candidate == "rollout":
        decision = "failure_predates_rollout" if conflicts else "mechanism_unverified"
        if revise:
            revision = {
                "candidate": "unknown",
                "reason": decision,
                "evidence_references": [*conflicts, "deploy"] if conflicts else [],
            }
    details = {
        **details,
        "draft": draft.model_dump() if draft else None,
        "critic": decision,
        "revision": revision,
        "hypotheses": [
            {"candidate": "unknown", "status": "inconclusive"},
            *(
                [
                    {
                        "candidate": "rollout",
                        "status": "contradicted" if conflicts else "unverified",
                        "conflicting_evidence": [*conflicts, "deploy"]
                        if conflicts
                        else [],
                        "next_check": "Compare affected and unaffected versions in scoped logs.",
                    }
                ]
                if observations.get("deploy", {}).get("status") == "observed"
                else []
            ),
        ],
    }
    summary = "Evidence is insufficient to establish the cause of the alert."
    handoff = (
        "Ask the service on-call to inspect scoped exception traces or request logs "
        "for the original failing request and compare affected and unaffected versions."
    )
    if details["scope_denied"]:
        summary = "Telemetry access was denied for this scope. The cause is unknown."
        handoff = "Ask the authorized service on-call to inspect the original failing request."
    if conflicts:
        details["material_claims"] = [
            {
                "id": "failure-before-rollout",
                "evidence_references": [*conflicts, "deploy"],
            }
        ]
        summary = (
            "Observed failures precede the recorded rollout. The cause is unknown."
        )
    reason = report.reason or (
        "scope_denied"
        if details["scope_denied"]
        else "material_conflict"
        if conflicts
        else "insufficient_evidence"
    )
    return InvestigationReport(
        **report.model_dump(exclude={"summary", "handoff", "reason"}),
        reason=reason,
        summary=summary,
        handoff=handoff,
        investigation=details,
    )
