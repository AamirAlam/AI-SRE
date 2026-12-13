from datetime import datetime

from ai_sre.contracts import SeededFindings

CONNECTOR_TIMEOUT = 30


async def collect(
    service: str,
    environment: str,
    alertname: str,
    alert_started_at: datetime,
) -> SeededFindings:
    observations = []
    gaps = ["Live logs, traces, rollout metadata, and health were not queried."]
    if (service, environment, alertname) == ("checkout", "staging", "PythonHttp500"):
        observations.append("Seed fixture shows checkout requests returning HTTP 500.")
        gaps.append("The synthetic series does not establish a cause.")
    else:
        gaps.append(
            "No synthetic telemetry fixture matches this incident scope and alert."
        )
    return SeededFindings(
        service=service,
        environment=environment,
        alert_started_at=alert_started_at,
        observations=observations,
        gaps=gaps,
    )
