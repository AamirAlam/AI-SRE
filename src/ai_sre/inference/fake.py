from ai_sre.contracts import SeededFindings, SeededReport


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
