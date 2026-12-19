import asyncio
import logging
import traceback
from collections.abc import Awaitable, Callable

import httpx
from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


def classify_exception(exc: BaseException) -> str:
    """Infer an AI-SRE issue category from an exception's type and message."""
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    if any(k in name or k in msg for k in ("timeout", "timed out", "deadline")):
        return "timeout"
    if any(
        k in name or k in msg
        for k in ("sql", "psycopg", "postgres", "database", "db", "connectionpool", "integrityerror")
    ):
        return "database"
    if any(k in name or k in msg for k in ("httpx", "http", "upstream", "connectionerror", "clienterror")):
        return "upstream_api"
    return "unhandled_exception"


def _build_payload(
    *,
    alertname: str,
    category: str,
    severity: str,
    component: str,
    summary: str,
    error_message: str,
) -> dict[str, str]:
    return {
        "alertname": alertname[:128],
        "category": category,
        "severity": severity,
        "component": component[:64] or "unknown",
        "summary": summary[:512],
        "error_message": error_message[:2000],
    }


async def _post_alert(
    url: str,
    ingest_key: str,
    payload: dict[str, str],
    timeout: float,
) -> None:
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            await client.post(
                url,
                json=payload,
                headers={"X-AI-SRE-Key": ingest_key},
            )
    except Exception:
        logger.debug("AI-SRE SDK failed to send alert", exc_info=True)


def install_ai_sre(
    app: FastAPI,
    *,
    base_url: str,
    ingest_key: str,
    timeout: float = 2.0,
) -> None:
    """Attach lightweight AI-SRE exception and 5xx capture middleware to a FastAPI app."""
    alerts_url = f"{base_url.rstrip('/')}/v1/alerts"

    class _AISREMiddleware(BaseHTTPMiddleware):
        async def dispatch(
            self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
        ) -> Response:
            component = request.url.path or "/"
            try:
                response = await call_next(request)
            except Exception as exc:
                category = classify_exception(exc)
                tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
                payload = _build_payload(
                    alertname=type(exc).__name__,
                    category=category,
                    severity="critical",
                    component=component,
                    summary=f"{request.method} {component} raised {type(exc).__name__}",
                    error_message=tb or str(exc),
                )
                asyncio.create_task(_post_alert(alerts_url, ingest_key, payload, timeout))
                raise

            if response.status_code >= 500:
                payload = _build_payload(
                    alertname=f"Http{response.status_code}",
                    category="http_5xx",
                    severity="error",
                    component=component,
                    summary=f"{request.method} {component} returned HTTP {response.status_code}",
                    error_message=f"HTTP {response.status_code} on {request.method} {component}",
                )
                asyncio.create_task(_post_alert(alerts_url, ingest_key, payload, timeout))

            return response

    app.add_middleware(_AISREMiddleware)
