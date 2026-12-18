from fastapi.testclient import TestClient

from ai_sre.api import create_app


def test_session_cookie_lifecycle(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1:1/db")
    monkeypatch.setenv("WEBHOOK_SECRET", "wh-secret")
    monkeypatch.setenv("OPERATOR_TOKEN", "op-secret")
    monkeypatch.setenv("LOCAL_MONITOR", "0")
    monkeypatch.setenv("APP_REGISTRY", "1")

    with TestClient(create_app()) as client:
        assert client.get("/v1/session").json() == {
            "authenticated": False,
            "email": None,
            "org": None,
        }
        assert client.get("/v1/apps").status_code == 401
        assert client.post("/v1/session", json={"token": "wrong"}).status_code == 401

        login = client.post("/v1/session", json={"token": "op-secret"})
        assert login.status_code == 200
        assert login.json() == {
            "authenticated": True,
            "email": None,
            "org": "pilot",
        }
        assert client.get("/v1/session").json() == {
            "authenticated": True,
            "email": None,
            "org": "pilot",
        }

        # Authenticated session passes operator check and reaches metrics
        assert client.get("/metrics").status_code == 200

        # Tampered cookie is rejected
        client.cookies.set("ai_sre_session", "9999999999." + "0" * 64)
        assert client.get("/metrics").status_code == 401

        logout = client.delete("/v1/session")
        assert logout.status_code == 200
        assert logout.json() == {"authenticated": False}
        assert client.get("/v1/session").json() == {
            "authenticated": False,
            "email": None,
            "org": None,
        }


def test_email_session_registration_scopes_org(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1:1/db")
    monkeypatch.setenv("WEBHOOK_SECRET", "wh-secret")
    monkeypatch.setenv("OPERATOR_TOKEN", "op-secret")
    monkeypatch.setenv("LOCAL_MONITOR", "0")

    import ai_sre.api as api_mod

    monkeypatch.setattr(
        api_mod,
        "authenticate_or_register_user",
        lambda _e, email: {"id": "1", "email": email, "org": "u-abc123"},
    )
    seen_orgs: list[str] = []
    monkeypatch.setattr(
        api_mod,
        "list_apps",
        lambda _e, org: seen_orgs.append(org) or [],
    )

    with TestClient(create_app()) as client:
        assert (
            client.post(
                "/v1/session", json={"email": "bad"}
            ).status_code
            == 422
        )
        res = client.post(
            "/v1/session",
            json={"email": "aamir@example.com"},
        )
        assert res.status_code == 200
        assert res.json() == {
            "authenticated": True,
            "email": "aamir@example.com",
            "org": "u-abc123",
        }
        assert client.get("/v1/apps").json() == {"apps": []}
        assert seen_orgs == ["u-abc123"]


def test_simple_alert_endpoint_requires_valid_app_key(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1:1/db")
    monkeypatch.setenv("WEBHOOK_SECRET", "wh-secret")
    monkeypatch.setenv("OPERATOR_TOKEN", "op-secret")

    import ai_sre.api as api_mod

    monkeypatch.setattr(api_mod, "get_app_by_key", lambda _e, k: {"org": "pilot", "service": "intentchain", "environment": "production"} if k == "aisre_valid" else None)
    monkeypatch.setattr(api_mod, "record_intake", lambda *args: "11111111-1111-1111-1111-111111111111")

    with TestClient(create_app()) as client:
        assert client.post("/v1/alerts", json={"alertname": "PythonHttp500"}).status_code == 401
        assert (
            client.post(
                "/v1/alerts",
                headers={"X-AI-SRE-Key": "aisre_bad"},
                json={"alertname": "PythonHttp500"},
            ).status_code
            == 401
        )
        ok = client.post(
            "/v1/alerts",
            headers={"X-AI-SRE-Key": "aisre_valid"},
            json={"alertname": "PythonHttp500"},
        )
        assert ok.status_code == 202
        assert ok.json()["incident_id"] == "11111111-1111-1111-1111-111111111111"
