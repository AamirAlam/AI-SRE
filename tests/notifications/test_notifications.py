import asyncio
from unittest.mock import AsyncMock, patch

import httpx

from ai_sre.notifications import format_notification_payload, send_webhook_notification


def test_format_notification_payload_includes_text_and_fields() -> None:
    payload = format_notification_payload(
        incident_id="inc-1",
        service="orders-api",
        environment="prod",
        status="diagnosed",
        category="database",
        severity="critical",
        diagnosis="Connection pool exhausted.",
    )
    assert "[CRITICAL] orders-api/prod (database) — diagnosed" in payload["text"]
    assert "Connection pool exhausted." in payload["text"]
    assert payload["incident_id"] == "inc-1"
    assert payload["category"] == "database"


def test_send_webhook_notification_skips_when_unconfigured() -> None:
    assert asyncio.run(send_webhook_notification(None, {"text": "hi"})) is False
    assert asyncio.run(send_webhook_notification("", {"text": "hi"})) is False


def test_send_webhook_notification_swallows_http_errors() -> None:
    with patch("httpx.AsyncClient.post", side_effect=httpx.ConnectError("refused")):
        assert asyncio.run(send_webhook_notification("https://hooks.example.com/123", {"text": "hi"})) is False


def test_send_webhook_notification_succeeds() -> None:
    mock_resp = AsyncMock()
    mock_resp.raise_for_status = lambda: None
    with patch("httpx.AsyncClient.post", return_value=mock_resp) as post:
        ok = asyncio.run(send_webhook_notification("https://hooks.example.com/123", {"text": "hi"}))
    assert ok is True
    post.assert_called_once()
