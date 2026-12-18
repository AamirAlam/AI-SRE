import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from ai_sre.telemetry import live


def test_collect_live_unregistered_app(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(live, "get_app", lambda *args: None)
    findings = asyncio.run(
        live.collect_live(
            engine=None,  # type: ignore[arg-type]
            service="orders",
            environment="production",
            alertname="PythonHttp500",
            alert_started_at=datetime.now(UTC),
            org="acme",
        )
    )
    assert findings.scope_denied is True
    assert findings.observations == []
    assert "not registered" in findings.gaps[0]


def test_collect_live_prometheus_loki_health_deploy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    started = datetime.now(UTC)
    monkeypatch.setattr(
        live,
        "get_app",
        lambda *args: {
            "service": "orders",
            "environment": "production",
            "health_url": "https://orders.internal/health",
            "prometheus_url": "http://prom:9090",
            "loki_url": "http://loki:3100",
        },
    )
    monkeypatch.setattr(
        live,
        "latest_deploy",
        lambda *args: {
            "version": "v1.4.2",
            "deployed_at": started - timedelta(minutes=5),
        },
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "orders.internal":
            return httpx.Response(503)
        if request.url.host == "prom":
            return httpx.Response(
                200,
                json={"data": {"result": [{"values": [[1, "0.5"]]}]}},
            )
        if request.url.host == "loki":
            return httpx.Response(
                200,
                json={"data": {"result": [{"values": [["1", "500 Internal Server Error"]]}]}},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        live.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )

    findings = asyncio.run(
        live.collect_live(
            engine=None,  # type: ignore[arg-type]
            service="orders",
            environment="production",
            alertname="PythonHttp500",
            alert_started_at=started,
            org="acme",
        )
    )
    assert findings.scope_denied is False
    by_source = {item.source: item for item in findings.evidence}
    assert by_source["health"].status == "observed"
    assert by_source["health"].http_status == 500
    assert by_source["metrics"].status == "observed"
    assert by_source["metrics"].http_status == 500
    assert by_source["logs"].status == "observed"
    assert by_source["logs"].http_status == 500
    assert by_source["deploy"].status == "observed"
    assert by_source["traces"].status == "unavailable"
    assert any("v1.4.2" in obs for obs in findings.observations)


def test_poll_health_once_triggers_after_two_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        live,
        "list_apps",
        lambda *args: [
            {
                "service": "api",
                "environment": "production",
                "health_url": "https://api.up.railway.app/health",
            }
        ],
    )
    recorded: list[tuple] = []
    monkeypatch.setattr(live, "record_intake", lambda *args: recorded.append(args))

    statuses = iter([503, 503, 200, 503])
    transport = httpx.MockTransport(lambda req: httpx.Response(next(statuses)))
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        live.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )

    failures: dict[tuple[str, str], int] = {}
    assert asyncio.run(live.poll_health_once(None, "default", failures)) == []  # type: ignore[arg-type]
    assert len(recorded) == 0
    assert asyncio.run(live.poll_health_once(None, "default", failures)) == [  # type: ignore[arg-type]
        "api/production"
    ]
    assert len(recorded) == 1
    assert recorded[0][4].labels.alertname == "HttpHealthCheckFailed"
    assert asyncio.run(live.poll_health_once(None, "default", failures)) == []  # type: ignore[arg-type]
    assert failures[("default:api", "production")] == 0
    assert asyncio.run(live.poll_health_once(None, "default", failures)) == []  # type: ignore[arg-type]
    assert failures[("default:api", "production")] == 1


def test_collect_live_classifies_non_500_backend_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    started = datetime.now(UTC)
    monkeypatch.setattr(
        live,
        "get_app",
        lambda *args: {
            "service": "orders",
            "environment": "production",
            "health_url": "https://orders.internal/health",
            "prometheus_url": "http://prom:9090",
            "loki_url": "http://loki:3100",
        },
    )
    monkeypatch.setattr(live, "latest_deploy", lambda *args: None)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "orders.internal":
            raise httpx.ReadTimeout("timed out")
        if request.url.host == "prom":
            return httpx.Response(200, json={"data": {"result": []}})
        if request.url.host == "loki":
            return httpx.Response(
                200,
                json={
                    "data": {
                        "result": [
                            {
                                "values": [
                                    ["1", "ERROR postgres connection pool exhausted"],
                                    ["2", "ERROR database deadlock detected"],
                                ]
                            }
                        ]
                    }
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        live.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )

    findings = asyncio.run(
        live.collect_live(
            engine=None,  # type: ignore[arg-type]
            service="orders",
            environment="production",
            alertname="DatabaseConnectionPoolExhausted",
            alert_started_at=started,
            org="acme",
        )
    )
    by_source = {item.source: item for item in findings.evidence}
    assert by_source["health"].status == "unavailable"
    assert by_source["health"].error_category == "timeout"
    assert by_source["logs"].status == "observed"
    assert by_source["logs"].http_status is None
    assert by_source["logs"].error_category == "database"
    assert by_source["logs"].signal_count == 2
    assert any("database" in obs for obs in findings.observations)
