import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


def format_notification_payload(
    *,
    incident_id: str,
    service: str,
    environment: str,
    status: str,
    category: str | None = None,
    severity: str | None = None,
    summary: str | None = None,
    diagnosis: str | None = None,
) -> dict[str, Any]:
    """Build a generic webhook payload compatible with Slack, Discord, and custom receivers."""
    sev = f"[{severity.upper()}] " if severity else ""
    cat = f" ({category})" if category else ""
    headline = f"{sev}{service}/{environment}{cat} — {status}"
    detail = diagnosis or summary or f"Incident {incident_id} is {status}."
    return {
        "text": f"{headline}\n{detail}",
        "incident_id": incident_id,
        "service": service,
        "environment": environment,
        "status": status,
        "category": category,
        "severity": severity,
        "summary": summary,
        "diagnosis": diagnosis,
    }


async def send_webhook_notification(
    webhook_url: str | None,
    payload: dict[str, Any],
    *,
    timeout: float = 5.0,
) -> bool:
    """Post an incident notification to a configured webhook URL. Never raises."""
    if not webhook_url:
        return False
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(webhook_url, json=payload)
            response.raise_for_status()
        return True
    except Exception:
        logger.debug("Failed to send incident notification", exc_info=True)
        return False
