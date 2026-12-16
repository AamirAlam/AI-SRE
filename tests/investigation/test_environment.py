import asyncio
import os
from contextlib import AsyncExitStack
from unittest.mock import AsyncMock

import pytest

from ai_sre.api import create_app
from ai_sre.inference.gateway import OFFLINE_GATEWAY, configured_gateway
from ai_sre.worker import __main__ as worker

OPENAI_ENV = {
    "OPENAI_API_KEY": "test-key",
    "OPENAI_MODEL": "gpt-test-2026-01-01",
    "OPENAI_PRICE_VERSION": "test-pricing-v1",
    "OPENAI_INPUT_USD_PER_MTOK": "3",
    "OPENAI_OUTPUT_USD_PER_MTOK": "15",
    "MODEL_MONTHLY_ORG_CAP_USD": "2",
}
CLAUDE_ENV = {
    "ANTHROPIC_API_KEY": "test-key",
    "CLAUDE_MODEL": "claude-test-20260101",
    "CLAUDE_PRICE_VERSION": "test-pricing-v1",
    "CLAUDE_INPUT_USD_PER_MTOK": "3",
    "CLAUDE_OUTPUT_USD_PER_MTOK": "15",
    "MODEL_MONTHLY_ORG_CAP_USD": "2",
}


@pytest.fixture
def pilot_environment(monkeypatch):
    for name in (
        "MODEL_PROVIDER",
        "PILOT_ORG",
        "PILOT_SCOPE",
        "OPERATOR_SCOPE",
        "SYNTHETIC_CHECKPOINT_PAUSE_SECONDS",
        *CLAUDE_ENV,
        *OPENAI_ENV,
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://test:test@localhost/ai_sre"
    )
    monkeypatch.setenv("WEBHOOK_SECRET", "test-webhook-secret")
    monkeypatch.setenv("OPERATOR_TOKEN", "test-operator-token")


def load_gateway():
    async def configure():
        async with AsyncExitStack() as resources:
            return await configured_gateway(resources)

    return asyncio.run(configure())


@pytest.mark.usefixtures("pilot_environment")
def test_scripted_worker_and_api_start_with_pilot_environment(monkeypatch):
    serve = AsyncMock()
    monkeypatch.setattr(worker, "serve", serve)
    app = create_app()
    try:
        asyncio.run(worker.main())
        serve.assert_awaited_once()
        engine, _, pause, gateway = serve.await_args.args
        assert engine.url == app.state.engine.url
        assert pause == 0
        assert gateway is OFFLINE_GATEWAY
    finally:
        app.state.engine.dispose()


@pytest.mark.parametrize("name", ["DATABASE_URL", "WEBHOOK_SECRET", "OPERATOR_TOKEN"])
@pytest.mark.usefixtures("pilot_environment")
def test_api_requires_startup_environment(monkeypatch, name):
    monkeypatch.delenv(name)
    with pytest.raises(KeyError, match=name):
        create_app()


@pytest.mark.usefixtures("pilot_environment")
def test_worker_requires_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(KeyError, match="DATABASE_URL"):
        asyncio.run(worker.main())


@pytest.mark.usefixtures("pilot_environment")
def test_worker_rejects_wrong_database_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    with pytest.raises(ValueError, match="DATABASE_URL"):
        asyncio.run(worker.main())


@pytest.mark.usefixtures("pilot_environment")
def test_unknown_model_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "unknown")
    with pytest.raises(ValueError, match="MODEL_PROVIDER"):
        load_gateway()


@pytest.fixture
def claude_environment(monkeypatch, pilot_environment):
    monkeypatch.setenv("MODEL_PROVIDER", "claude")
    for name, value in CLAUDE_ENV.items():
        monkeypatch.setenv(name, value)


@pytest.mark.usefixtures("claude_environment")
def test_configured_claude_gateway():
    gateway = load_gateway()
    assert gateway.provider.adapter == "claude-v1"
    assert gateway.provider.model == CLAUDE_ENV["CLAUDE_MODEL"]
    assert gateway.provider.price.version == CLAUDE_ENV["CLAUDE_PRICE_VERSION"]
    assert gateway.monthly_cap == 2_000_000


@pytest.mark.usefixtures("claude_environment")
@pytest.mark.parametrize("name", CLAUDE_ENV)
@pytest.mark.parametrize("value", [None, "", "invalid value"])
def test_claude_rejects_missing_or_invalid_settings(monkeypatch, name, value):
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        load_gateway()


@pytest.fixture
def openai_environment(monkeypatch, pilot_environment):
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    for name, value in OPENAI_ENV.items():
        monkeypatch.setenv(name, value)


@pytest.mark.usefixtures("openai_environment")
def test_configured_openai_gateway():
    gateway = load_gateway()
    assert gateway.provider.adapter == "openai-v1"
    assert gateway.provider.model == OPENAI_ENV["OPENAI_MODEL"]
    assert gateway.provider.price.version == OPENAI_ENV["OPENAI_PRICE_VERSION"]
    assert gateway.monthly_cap == 2_000_000


@pytest.mark.usefixtures("openai_environment")
@pytest.mark.parametrize("name", OPENAI_ENV)
@pytest.mark.parametrize("value", [None, "", "invalid value"])
def test_openai_rejects_missing_or_invalid_settings(monkeypatch, name, value):
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        load_gateway()


@pytest.mark.parametrize(
    ("provider", "settings"), [("claude", CLAUDE_ENV), ("openai", OPENAI_ENV)]
)
def test_actual_worker_environment(provider, settings):
    flag = f"AI_SRE_CHECK_{provider.upper()}_ENV"
    if os.environ.get(flag) != "1":
        pytest.skip(f"Set {flag}=1 to validate the actual worker environment")
    problems = []
    if os.environ.get("MODEL_PROVIDER") != provider:
        problems.append(f"MODEL_PROVIDER must be {provider}")
    missing = [name for name in settings if not os.environ.get(name, "").strip()]
    if missing:
        problems.append("Missing or blank: " + ", ".join(missing))
    if problems:
        pytest.fail("\n".join(problems), pytrace=False)

    try:
        gateway = load_gateway()
    except ValueError as error:
        pytest.fail(str(error), pytrace=False)
    assert gateway.provider.adapter == f"{provider}-v1"
