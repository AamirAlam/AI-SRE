from datetime import UTC, datetime, timedelta

from ai_sre.evidence.pilot import PilotFindings, Source, capture

CONNECTOR_TIMEOUT = 30

# Fixed replay data. Times are offsets from the synthetic incident anchor.
# The fixture exposes no URL, destination, or caller-supplied query.
_READS: tuple[tuple[Source, int, dict], ...] = (
    ("logs", -120, {"http_status": 500}),
    ("metrics", -120, {"http_status": 500}),
    ("traces", 0, {"status": "unavailable"}),
    ("deploy", -60, {}),
    ("health", 0, {"http_status": 200}),
)


async def collect(
    service: str,
    environment: str,
    alertname: str,
    alert_started_at: datetime,
    org: str = "pilot",
) -> PilotFindings:
    allowed = (org, service, environment) == ("pilot", "checkout", "staging")
    findings = PilotFindings(
        service=service,
        environment=environment,
        alert_started_at=alert_started_at,
        collected_at=datetime.now(UTC),
        observations=[],
        gaps=[],
        scope_denied=not allowed,
    )
    if not allowed:
        findings.gaps.append("Synthetic telemetry access denied for this scope.")
    elif alertname != "PythonHttp500":
        findings.gaps.append("No synthetic telemetry fixture matches this alert.")
    else:
        findings.window_start = alert_started_at - timedelta(minutes=2)
        findings.window_end = alert_started_at
        findings.evidence = [
            capture(source, alert_started_at + timedelta(seconds=offset), record)
            for source, offset, record in _READS
        ]
        findings.observations.append(
            "Seed fixture shows checkout requests returning HTTP 500."
        )
        findings.gaps.extend(
            [
                "Synthetic trace data is unavailable.",
                "The later healthy probe does not establish recovery.",
                "The failure predates the recorded rollout. Its cause is unknown.",
            ]
        )
    return findings
