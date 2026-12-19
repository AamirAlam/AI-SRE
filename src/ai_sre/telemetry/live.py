import asyncio
import hashlib
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy.engine import Engine

from ai_sre.contracts import Alert, AlertLabels
from ai_sre.evidence.pilot import Observation, PilotFindings
from ai_sre.storage import (
    get_app,
    latest_deploy,
    list_all_enabled_apps,
    list_apps,
    record_intake,
)

PROBE_TIMEOUT = 5.0


_ERROR_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("database", ("postgres", "sql", "database", "deadlock", "connection pool", "db_")),
    ("timeout", ("timeout", "timed out", "deadline exceeded")),
    ("upstream_api", ("upstream", "502", "503", "504", "bad gateway", "service unavailable")),
    ("resource_exhaustion", ("oom", "out of memory", "memory", "too many open files", "exhausted")),
    ("exception", ("traceback", "exception", "unhandled", "panic")),
    ("http_5xx", ("500", "internal server error")),
)


def _classify_log_entries(streams: list[dict]) -> tuple[int, str | None, str | None, bool]:
    count = 0
    has_500 = False
    category_counts: dict[str, int] = {}
    for stream in streams:
        for entry in stream.get("values", []):
            count += 1
            line = str(entry[1] if isinstance(entry, (list, tuple)) and len(entry) > 1 else entry).lower()
            if "500" in line:
                has_500 = True
            matched = False
            for category, keywords in _ERROR_PATTERNS:
                if any(kw in line for kw in keywords):
                    category_counts[category] = category_counts.get(category, 0) + 1
                    matched = True
                    break
            if not matched:
                category_counts["backend_error"] = category_counts.get("backend_error", 0) + 1
    if count == 0:
        return 0, None, None, False
    primary = max(category_counts, key=lambda k: category_counts[k])
    summary = f"Loki recorded {count} {primary.replace('_', ' ')} log entries in the incident window."
    return count, primary, summary, has_500


async def _probe_health(
    client: httpx.AsyncClient, url: str | None, now: datetime
) -> tuple[Observation, str | None, str | None]:
    if not url:
        return (
            Observation(
                source="health",
                query="live/health/unconfigured",
                observed_at=now,
                status="unavailable",
            ),
            None,
            "No health_url configured for this app.",
        )
    try:
        response = await client.get(url)
        code = 200 if response.status_code < 500 else 500
        obs_msg = (
            f"Health endpoint returned HTTP {response.status_code}."
            if code == 500
            else None
        )
        return (
            Observation(
                source="health",
                query="live/health/http-get",
                observed_at=now,
                status="observed",
                http_status=code,
                error_category="health_check" if code == 500 else None,
                summary=obs_msg,
            ),
            obs_msg,
            None,
        )
    except httpx.TimeoutException:
        return (
            Observation(
                source="health",
                query="live/health/http-get",
                observed_at=now,
                status="unavailable",
                error_category="timeout",
                summary="Health endpoint timed out.",
            ),
            None,
            "Health endpoint timed out.",
        )
    except httpx.HTTPError:
        return (
            Observation(
                source="health",
                query="live/health/http-get",
                observed_at=now,
                status="unavailable",
                error_category="health_check",
                summary="Health endpoint could not be reached.",
            ),
            None,
            "Health endpoint could not be reached.",
        )


async def _query_prometheus(
    client: httpx.AsyncClient,
    url: str | None,
    service: str,
    window_start: datetime,
    window_end: datetime,
) -> tuple[Observation, str | None, str | None]:
    if not url:
        return (
            Observation(
                source="metrics",
                query="live/prometheus/unconfigured",
                observed_at=window_end,
                status="unavailable",
            ),
            None,
            "No prometheus_url configured for this app.",
        )
    promql = f'sum(rate(http_requests_total{{service="{service}",status=~"5.."}}[2m]))'
    try:
        response = await client.get(
            f"{url.rstrip('/')}/api/v1/query_range",
            params={
                "query": promql,
                "start": str(int(window_start.timestamp())),
                "end": str(int(window_end.timestamp())),
                "step": "30",
            },
        )
        response.raise_for_status()
        results = response.json().get("data", {}).get("result", [])
        has_5xx = any(
            float(val[1]) > 0
            for series in results
            for val in series.get("values", [])
        )
        return (
            Observation(
                source="metrics",
                query="live/prometheus/http-5xx-rate",
                observed_at=window_end,
                status="observed",
                http_status=500 if has_5xx else 200,
                error_category="http_5xx" if has_5xx else None,
                summary=(
                    "Prometheus shows HTTP 5xx errors in the incident window."
                    if has_5xx
                    else None
                ),
            ),
            "Prometheus shows HTTP 5xx errors in the incident window." if has_5xx else None,
            None,
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return (
            Observation(
                source="metrics",
                query="live/prometheus/http-5xx-rate",
                observed_at=window_end,
                status="unavailable",
            ),
            None,
            "Prometheus query failed or returned an unexpected response.",
        )


async def _query_loki(
    client: httpx.AsyncClient,
    url: str | None,
    service: str,
    environment: str,
    window_start: datetime,
    window_end: datetime,
) -> tuple[Observation, str | None, str | None]:
    if not url:
        return (
            Observation(
                source="logs",
                query="live/loki/unconfigured",
                observed_at=window_end,
                status="unavailable",
            ),
            None,
            "No loki_url configured for this app.",
        )
    logql = (
        f'{{service="{service}",environment="{environment}"}} '
        '|~ "(?i)(error|exception|timeout|timed out|failed|500|502|503|504|oom|exhausted|refused)"'
    )
    try:
        response = await client.get(
            f"{url.rstrip('/')}/loki/api/v1/query_range",
            params={
                "query": logql,
                "start": str(int(window_start.timestamp() * 1_000_000_000)),
                "end": str(int(window_end.timestamp() * 1_000_000_000)),
                "limit": "20",
            },
        )
        response.raise_for_status()
        streams = response.json().get("data", {}).get("result", [])
        count, category, summary, has_500_logs = _classify_log_entries(streams)
        return (
            Observation(
                source="logs",
                query="live/loki/error-logs",
                observed_at=window_end,
                status="observed",
                http_status=500 if has_500_logs else None,
                error_category=category,
                summary=summary,
                signal_count=count or None,
            ),
            summary,
            None,
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return (
            Observation(
                source="logs",
                query="live/loki/error-logs",
                observed_at=window_end,
                status="unavailable",
            ),
            None,
            "Loki query failed or returned an unexpected response.",
        )


async def collect_live(
    engine: Engine,
    service: str,
    environment: str,
    alertname: str,
    alert_started_at: datetime,
    org: str = "pilot",
) -> PilotFindings:
    now = datetime.now(UTC)
    app = await asyncio.to_thread(get_app, engine, org, service, environment)
    if app is None:
        return PilotFindings(
            service=service,
            environment=environment,
            alert_started_at=alert_started_at,
            collected_at=now,
            observations=[],
            gaps=["Service is not registered for live telemetry."],
            scope_denied=True,
        )

    window_start = alert_started_at - timedelta(minutes=10)
    window_end = alert_started_at
    async with httpx.AsyncClient(timeout=PROBE_TIMEOUT, follow_redirects=False) as client:
        health_res, prom_res, loki_res, deploy_row = await asyncio.gather(
            _probe_health(client, app.get("health_url"), now),  # type: ignore[arg-type]
            _query_prometheus(
                client,
                app.get("prometheus_url"),  # type: ignore[arg-type]
                service,
                window_start,
                window_end,
            ),
            _query_loki(
                client,
                app.get("loki_url"),  # type: ignore[arg-type]
                service,
                environment,
                window_start,
                window_end,
            ),
            asyncio.to_thread(
                latest_deploy, engine, org, service, environment, alert_started_at
            ),
        )

    evidence: list[Observation] = []
    observations: list[str] = []
    gaps: list[str] = ["Live trace collection is not configured."]

    for obs, note, gap in (loki_res, prom_res, health_res):
        evidence.append(obs)
        if note:
            observations.append(note)
        if gap:
            gaps.append(gap)

    if deploy_row is not None:
        evidence.append(
            Observation(
                source="deploy",
                query="live/deploy/webhook-events",
                observed_at=deploy_row["deployed_at"],  # type: ignore[arg-type]
                status="observed",
            )
        )
        observations.append(
            f"Latest recorded deploy before alert was version {deploy_row['version']}."
        )
    else:
        evidence.append(
            Observation(
                source="deploy",
                query="live/deploy/webhook-events",
                observed_at=window_end,
                status="unavailable",
            )
        )
        gaps.append("No deploy event recorded before this alert.")

    evidence.append(
        Observation(
            source="traces",
            query="live/traces/unconfigured",
            observed_at=window_end,
            status="unavailable",
        )
    )

    return PilotFindings(
        service=service,
        environment=environment,
        alert_started_at=alert_started_at,
        collected_at=now,
        window_start=window_start,
        window_end=window_end,
        observations=observations,
        gaps=gaps,
        evidence=evidence,
    )


async def poll_health_once(
    engine: Engine,
    org: str | None,
    failures: dict[tuple[str, str], int],
    *,
    threshold: int = 2,
) -> list[str]:
    apps = await asyncio.to_thread(
        list_all_enabled_apps if org is None else list_apps,
        *( (engine,) if org is None else (engine, org) ),
    )
    triggered: list[str] = []
    targets = [app for app in apps if app.get("health_url")]
    if not targets:
        return triggered

    now = datetime.now(UTC)
    async with httpx.AsyncClient(timeout=PROBE_TIMEOUT, follow_redirects=False) as client:
        for app in targets:
            app_org = str(app.get("org") or org or "pilot")
            service = str(app["service"])
            environment = str(app["environment"])
            key = (f"{app_org}:{service}", environment)
            obs, _, _ = await _probe_health(
                client,
                str(app["health_url"]),
                now,
            )
            if obs.status == "observed" and obs.http_status == 200:
                failures[key] = 0
                continue
            failures[key] = failures.get(key, 0) + 1
            if failures[key] < threshold:
                continue
            failures[key] = 0
            alert = Alert(
                status="firing",
                labels=AlertLabels(
                    service=service,
                    environment=environment,
                    alertname="HttpHealthCheckFailed",
                ),
                startsAt=now,
                fingerprint=hashlib.sha256(
                    f"{app_org}:{service}:{environment}:health".encode()
                ).hexdigest()[:16],
            )
            idem_key = f"health-poll:{app_org}:{service}:{environment}:{int(now.timestamp() // 60)}"
            digest = hashlib.sha256(idem_key.encode()).hexdigest()
            await asyncio.to_thread(
                record_intake, engine, app_org, idem_key, digest, alert
            )
            triggered.append(f"{service}/{environment}")
    return triggered
