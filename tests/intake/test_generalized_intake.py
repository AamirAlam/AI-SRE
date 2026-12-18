from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ai_sre.contracts import (
    AlertmanagerWebhook,
    SeededFindings,
    SimpleAlertIn,
)


def test_simple_alert_backwards_compatible_defaults() -> None:
    payload = SimpleAlertIn.model_validate({})
    assert payload.alertname == "PythonHttp500"
    assert payload.category is None
    assert payload.severity is None
    assert payload.summary is None
    assert payload.error_message is None
    assert payload.component is None


@pytest.mark.parametrize(
    ("category", "alertname", "component"),
    [
        ("database", "PostgresConnectionPoolExhausted", "postgres"),
        ("upstream_api", "StripeGateway502", "stripe-api"),
        ("timeout", "CheckoutRequestTimeout", "checkout-worker"),
        ("unhandled_exception", "UnhandledKeyError", "api-server"),
        ("worker_queue", "CeleryDeadLetterSpike", "celery"),
        ("resource_exhaustion", "OOMKilledWorker", "worker"),
        ("http_500", "PythonHttp500", "web"),
        ("other", "CustomBackendFailure", "scheduler"),
    ],
)
def test_simple_alert_generalized_backend_issues(
    category: str, alertname: str, component: str
) -> None:
    payload = SimpleAlertIn.model_validate(
        {
            "alertname": alertname,
            "category": category,
            "severity": "critical",
            "summary": f"{alertname} detected",
            "error_message": "connection refused",
            "component": component,
        }
    )
    assert payload.alertname == alertname
    assert payload.category == category
    assert payload.severity == "critical"
    assert payload.component == component


def test_simple_alert_rejects_invalid_category_or_severity() -> None:
    with pytest.raises(ValidationError):
        SimpleAlertIn.model_validate({"category": "unknown_category"})
    with pytest.raises(ValidationError):
        SimpleAlertIn.model_validate({"severity": "urgent"})


def test_alertmanager_webhook_accepts_category_severity_and_annotations() -> None:
    webhook = AlertmanagerWebhook.model_validate(
        {
            "status": "firing",
            "alerts": [
                {
                    "status": "firing",
                    "labels": {
                        "service": "billing",
                        "environment": "prod",
                        "alertname": "PostgresDeadlock",
                        "category": "database",
                        "severity": "high",
                    },
                    "startsAt": datetime.now(UTC).isoformat(),
                    "annotations": {
                        "summary": "Deadlock rate exceeded threshold",
                    },
                }
            ],
        }
    )
    alert = webhook.alerts[0]
    assert alert.labels.category == "database"
    assert alert.labels.severity == "high"
    assert alert.annotations == {"summary": "Deadlock rate exceeded threshold"}


def test_seeded_findings_supports_legacy_and_generalized_sources() -> None:
    now = datetime.now(UTC)
    legacy = SeededFindings(
        service="api",
        environment="prod",
        alert_started_at=now,
        observations=["500s"],
        gaps=[],
    )
    assert legacy.source == "synthetic/http-500-v1"

    generalized = SeededFindings(
        source="synthetic/backend-issue-v1",
        service="worker",
        environment="prod",
        alert_started_at=now,
        observations=["queue depth growing"],
        gaps=[],
    )
    assert generalized.source == "synthetic/backend-issue-v1"
