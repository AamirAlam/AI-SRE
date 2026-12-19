import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from ai_sre.sdk import install_ai_sre
from ai_sre.sdk.fastapi import classify_exception


def test_classify_exception_categories() -> None:
    assert classify_exception(TimeoutError("db read timed out")) == "timeout"
    assert classify_exception(RuntimeError("psycopg connection pool exhausted")) == "database"
    assert classify_exception(ConnectionError("upstream HTTP 502")) == "upstream_api"
    assert classify_exception(ValueError("unexpected null")) == "unhandled_exception"


def test_sdk_captures_unhandled_exception_without_blocking() -> None:
    app = FastAPI()
    install_ai_sre(app, base_url="https://sre.example.com", ingest_key="key-123")

    @app.get("/boom")
    def boom() -> dict[str, str]:
        raise RuntimeError("psycopg database down")

    posted: list[tuple[str, str, dict[str, str]]] = []

    async def fake_post(url: str, ingest_key: str, payload: dict[str, str], timeout: float) -> None:
        posted.append((url, ingest_key, payload))

    with patch("ai_sre.sdk.fastapi._post_alert", side_effect=fake_post):
        client = TestClient(app, raise_server_exceptions=False)
        res = client.get("/boom")

    assert res.status_code == 500
    assert len(posted) == 1
    url, key, payload = posted[0]
    assert url == "https://sre.example.com/v1/alerts"
    assert key == "key-123"
    assert payload["category"] == "database"
    assert payload["severity"] == "critical"
    assert payload["component"] == "/boom"
    assert "RuntimeError" in payload["alertname"]


def test_sdk_captures_5xx_response() -> None:
    app = FastAPI()
    install_ai_sre(app, base_url="https://sre.example.com/", ingest_key="key-456")

    @app.get("/fail")
    def fail() -> JSONResponse:
        return JSONResponse({"error": "bad gateway"}, status_code=502)

    posted: list[dict[str, str]] = []

    async def fake_post(url: str, ingest_key: str, payload: dict[str, str], timeout: float) -> None:
        posted.append(payload)

    with patch("ai_sre.sdk.fastapi._post_alert", side_effect=fake_post):
        client = TestClient(app)
        res = client.get("/fail")

    assert res.status_code == 502
    assert len(posted) == 1
    assert posted[0]["category"] == "http_5xx"
    assert posted[0]["alertname"] == "Http502"
