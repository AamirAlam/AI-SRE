import base64
import hashlib
import hmac
import json
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter, time
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import TypeAdapter
from sqlalchemy import create_engine, func, select, tuple_
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from ai_sre.contracts import (
    Alert,
    AlertLabels,
    AlertmanagerWebhook,
    AppRegistration,
    DeployEventIn,
    ScopeLabel,
    SimpleAlertIn,
)
from ai_sre.observability import IntakeMetrics
from ai_sre.storage import (
    IntakeConflict,
    authenticate_or_register_user,
    get_app,
    get_app_by_key,
    incident_events,
    incidents,
    intake_requests,
    jobs,
    list_apps,
    mark_app_sdk_verified,
    monitored_apps,
    normalize_database_url,
    record_deploy,
    record_intake,
    rotate_app_ingest_key,
    upsert_app,
)
from ai_sre.storage.work import request_cancellation

MAX_BODY_BYTES = 64 * 1024
REQUEST_KEY = re.compile(r"[A-Za-z0-9._:-]{1,128}")
scope_label = TypeAdapter(ScopeLabel)


class Problem(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def _scope(value: str) -> frozenset[tuple[str, str]]:
    if not value.strip():
        return frozenset()
    return frozenset(
        (scope_label.validate_python(service), scope_label.validate_python(environment))
        for service, environment in (entry.split(":") for entry in value.split(","))
    )


def _secret(name: str) -> bytes:
    value = os.environ[name]
    if not value or not value.isascii() or not value.isprintable() or " " in value:
        raise ValueError(f"Set {name} to a nonempty credential without spaces")
    return value.encode("ascii")


def _decode_object(items: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate JSON keys")
    return obj


async def _webhook_body(request: Request) -> bytes:
    body = bytearray()
    async for part in request.stream():
        if len(body) + len(part) > MAX_BODY_BYTES:
            raise Problem(413, "payload_too_large", "Webhook body exceeds 64 KiB")
        body.extend(part)
    return bytes(body)


def create_app() -> FastAPI:
    org = scope_label.validate_python(os.environ.get("PILOT_ORG", "pilot"))
    webhook_secret = _secret("WEBHOOK_SECRET")
    operator_token = _secret("OPERATOR_TOKEN")
    local_monitor = os.environ.get("LOCAL_MONITOR", "") == "1"
    app_registry = os.environ.get("APP_REGISTRY", "0") == "1"
    webhook_scope = _scope(os.environ.get("PILOT_SCOPE", "checkout:staging"))
    operator_scope_value = os.environ.get("OPERATOR_SCOPE")
    operator_scope = (
        _scope(operator_scope_value) if operator_scope_value else webhook_scope
    )
    database_url = normalize_database_url(os.environ["DATABASE_URL"])
    engine = create_engine(
        database_url,
        pool_pre_ping=True,
        pool_timeout=3,
        connect_args={"connect_timeout": 3},
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await run_in_threadpool(engine.dispose)

    app = FastAPI(lifespan=lifespan)
    app.state.engine = engine
    metrics = IntakeMetrics()

    @app.middleware("http")
    async def intake_times(request: Request, call_next):
        if request.method != "POST" or request.url.path != "/v1/incidents":
            return await call_next(request)
        started = perf_counter()
        response = await call_next(request)
        metrics.record(response.status_code, perf_counter() - started)
        return response

    @app.exception_handler(Problem)
    async def problem_response(request: Request, exc: Problem) -> JSONResponse:
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if exc.status == 401 and request.url.path != "/v1/incidents"
            else None
        )
        return JSONResponse(
            status_code=exc.status,
            headers=headers,
            content={
                "code": exc.code,
                "message": exc.message,
                "request_id": str(uuid4()),
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        return await problem_response(
            request,
            Problem(503, "database_unavailable", "Durable incident store unavailable"),
        )

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "live"}

    @app.get("/health/ready")
    def ready() -> dict[str, str]:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL statement_timeout = '2s'")
            for table in (incidents, jobs, intake_requests, incident_events):
                connection.execute(select(table).limit(0))
        return {"status": "ready"}

    @app.post("/v1/incidents", status_code=202)
    async def submit(request: Request) -> dict[str, str]:
        signature = request.headers.get("X-Alertmanager-Signature", "")
        invalid_signature = Problem(
            401, "unauthorized", "Missing or invalid webhook signature"
        )
        if not re.fullmatch(r"sha256=[0-9a-f]{64}", signature):
            raise invalid_signature
        body = await _webhook_body(request)
        expected = "sha256=" + hmac.digest(webhook_secret, body, "sha256").hex()
        if not hmac.compare_digest(signature, expected):
            raise invalid_signature

        key = request.headers.get("Idempotency-Key", "")
        if not REQUEST_KEY.fullmatch(key):
            raise Problem(422, "invalid_key", "Supply a valid Idempotency-Key header")
        try:
            payload = json.loads(body.decode("utf-8"), object_pairs_hook=_decode_object)
            canonical = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), allow_nan=False
            )
            alert = AlertmanagerWebhook.model_validate(payload).alerts[0]
        except (ValueError, RecursionError):
            raise Problem(
                422,
                "invalid_alert",
                "Expected one firing alert with service, environment, alertname and startsAt",
            ) from None

        if (alert.labels.service, alert.labels.environment) not in webhook_scope:
            registered = (
                await run_in_threadpool(
                    get_app,
                    engine,
                    org,
                    alert.labels.service,
                    alert.labels.environment,
                )
                if app_registry
                else None
            )
            if registered is None:
                raise Problem(
                    403, "forbidden", "Webhook scope excludes this service or environment"
                )
        digest = hashlib.sha256(canonical.encode("ascii")).hexdigest()
        try:
            incident_id = await run_in_threadpool(
                record_intake, engine, org, key, digest, alert
            )
        except IntakeConflict:
            raise Problem(
                409, "idempotency_conflict", "Key already used for another payload"
            ) from None
        return {
            "incident_id": str(incident_id),
            "status_url": f"/v1/incidents/{incident_id}",
        }

    def _sign_session(expires_at: int, session_org: str, email: str) -> str:
        email_b64 = base64.urlsafe_b64encode(email.encode("utf-8")).decode("ascii")
        payload = f"{expires_at}.{session_org}.{email_b64}"
        sig = hmac.digest(operator_token, payload.encode("ascii"), "sha256").hex()
        return f"{payload}.{sig}"

    def _parse_session(cookie: str | None) -> tuple[str, str] | None:
        if not cookie:
            return None
        parts = cookie.split(".")
        if len(parts) == 2:
            exp_raw, sig = parts
            if not exp_raw.isdigit() or not re.fullmatch(r"[0-9a-f]{64}", sig):
                return None
            if int(exp_raw) < int(time()):
                return None
            expected = hmac.digest(
                operator_token, exp_raw.encode("ascii"), "sha256"
            ).hex()
            return (org, "") if hmac.compare_digest(sig, expected) else None
        if len(parts) != 4:
            return None
        exp_raw, session_org, email_b64, sig = parts
        if not exp_raw.isdigit() or not re.fullmatch(r"[0-9a-f]{64}", sig):
            return None
        if int(exp_raw) < int(time()):
            return None
        payload = f"{exp_raw}.{session_org}.{email_b64}"
        expected = hmac.digest(operator_token, payload.encode("ascii"), "sha256").hex()
        if not hmac.compare_digest(sig, expected):
            return None
        try:
            email = base64.urlsafe_b64decode(email_b64.encode("ascii")).decode("utf-8")
        except ValueError:
            return None
        return session_org, email

    def _request_org(request: Request) -> str:
        parsed = _parse_session(request.cookies.get("ai_sre_session"))
        return parsed[0] if parsed else org

    def authenticate_operator(request: Request) -> None:
        if _parse_session(request.cookies.get("ai_sre_session")) is not None:
            return
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if (
            scheme.lower() != "bearer"
            or not token.isascii()
            or not hmac.compare_digest(token.encode("ascii"), operator_token)
        ):
            raise Problem(401, "unauthorized", "Missing or invalid operator credential")

    def authenticate_incident_read(request: Request) -> None:
        # The local Compose API is published on loopback. Only its same-origin
        # browser monitor can use the convenience path, and only for reads.
        if (
            local_monitor
            and request.url.hostname in {"127.0.0.1", "localhost", "::1"}
            and request.headers.get("Sec-Fetch-Site") == "same-origin"
            and request.headers.get("X-AI-SRE-Monitor") == "1"
            and not request.headers.get("Authorization")
        ):
            return
        authenticate_operator(request)

    def parse_incident_id(incident_id: str) -> UUID:
        try:
            return UUID(incident_id)
        except ValueError:
            raise Problem(404, "incident_not_found", "Incident not found") from None

    def _effective_operator_scope(target_org: str) -> frozenset[tuple[str, str]]:
        if target_org != org:
            return frozenset(
                (str(app["service"]), str(app["environment"]))
                for app in list_apps(engine, target_org)
            )
        if operator_scope_value or not app_registry:
            return operator_scope
        registered = {
            (str(app["service"]), str(app["environment"]))
            for app in list_apps(engine, target_org)
        }
        return operator_scope | registered

    def scoped_incident(
        connection,
        incident_id: UUID,
        *,
        target_org: str = org,
        include_results: bool = False,
    ):
        query = select(incidents).where(incidents.c.id == incident_id)
        if include_results:
            query = query.join(jobs).add_columns(jobs.c.checkpoint, jobs.c.report)
        record = connection.execute(query).mappings().one_or_none()
        if record is None:
            raise Problem(404, "incident_not_found", "Incident not found")
        if target_org != org:
            allowed = (
                get_app(engine, target_org, record["service"], record["environment"])
                is not None
            )
        else:
            allowed = (record["service"], record["environment"]) in operator_scope
            if not allowed and app_registry and not operator_scope_value:
                allowed = (
                    get_app(engine, org, record["service"], record["environment"])
                    is not None
                )
        if record["org"] != target_org or not allowed:
            raise Problem(403, "forbidden", "Operator scope excludes this incident")
        return record

    @app.get("/metrics", response_class=PlainTextResponse)
    def prometheus(request: Request) -> PlainTextResponse:
        authenticate_operator(request)
        return PlainTextResponse(
            metrics.render(
                engine,
                org,
                operator_scope,
                include_intake=webhook_scope <= operator_scope,
            ),
            media_type="text/plain; version=0.0.4",
        )

    @app.get("/v1/session")
    def get_session(request: Request) -> dict[str, object]:
        parsed = _parse_session(request.cookies.get("ai_sre_session"))
        if parsed is None:
            return {"authenticated": False, "email": None, "org": None}
        return {"authenticated": True, "email": parsed[1] or None, "org": parsed[0]}

    @app.post("/v1/session")
    async def create_session(request: Request, response: Response) -> dict[str, object]:
        try:
            body = await request.json()
            if not isinstance(body, dict):
                body = {}
        except ValueError:
            body = {}
        email = body.get("email")
        token = body.get("token")
        session_org = org
        session_email = ""
        if isinstance(email, str) and email.strip():
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
                raise Problem(422, "invalid_email", "Enter a valid email address")
            user = await run_in_threadpool(
                authenticate_or_register_user, engine, email
            )
            session_org = str(user["org"])
            session_email = str(user["email"])
        elif (
            isinstance(token, str)
            and token.isascii()
            and hmac.compare_digest(token.encode("ascii"), operator_token)
        ):
            pass
        else:
            raise Problem(401, "unauthorized", "Missing or invalid operator credential")
        ttl = 86400
        secure = (
            request.url.scheme == "https"
            or request.headers.get("X-Forwarded-Proto") == "https"
        )
        response.set_cookie(
            key="ai_sre_session",
            value=_sign_session(int(time()) + ttl, session_org, session_email),
            max_age=ttl,
            httponly=True,
            samesite="lax",
            secure=secure,
            path="/",
        )
        return {
            "authenticated": True,
            "email": session_email or None,
            "org": session_org,
        }

    @app.delete("/v1/session")
    def delete_session(response: Response) -> dict[str, bool]:
        response.delete_cookie(key="ai_sre_session", path="/")
        return {"authenticated": False}

    def _authenticate_ingest_key(request: Request) -> dict[str, object]:
        raw_key = request.headers.get("X-AI-SRE-Key", "").strip()
        if not raw_key:
            scheme, _, token = request.headers.get("Authorization", "").partition(" ")
            if scheme.lower() == "bearer":
                raw_key = token.strip()
        app_row = get_app_by_key(engine, raw_key) if raw_key else None
        if app_row is None:
            raise Problem(401, "unauthorized", "Missing or invalid app ingest key")
        return app_row

    @app.post("/v1/alerts", status_code=202)
    async def submit_simple_alert(
        payload: SimpleAlertIn, request: Request
    ) -> dict[str, str]:
        app_row = await run_in_threadpool(_authenticate_ingest_key, request)
        await run_in_threadpool(mark_app_sdk_verified, engine, app_row["id"])
        started_at = payload.starts_at or datetime.now(UTC)
        annotations: dict[str, str] = {}
        if payload.summary:
            annotations["summary"] = payload.summary
        if payload.error_message:
            annotations["error_message"] = payload.error_message
        if payload.component:
            annotations["component"] = payload.component
        alert = Alert(
            status="firing",
            labels=AlertLabels(
                service=str(app_row["service"]),
                environment=str(app_row["environment"]),
                alertname=payload.alertname,
                category=payload.category,
                severity=payload.severity,
            ),
            startsAt=started_at,
            fingerprint=payload.fingerprint,
            annotations=annotations or None,
        )
        key = request.headers.get("Idempotency-Key", "").strip()
        if not REQUEST_KEY.fullmatch(key):
            key = f"app-{uuid4()}"
        digest_parts = [
            str(app_row["org"]),
            str(app_row["service"]),
            str(app_row["environment"]),
            payload.alertname,
            key,
        ]
        if any(
            v is not None
            for v in (
                payload.category,
                payload.severity,
                payload.summary,
                payload.error_message,
                payload.component,
            )
        ):
            digest_parts.extend(
                [
                    payload.category or "",
                    payload.severity or "",
                    payload.summary or "",
                    payload.error_message or "",
                    payload.component or "",
                ]
            )
        digest = hashlib.sha256(":".join(digest_parts).encode()).hexdigest()
        try:
            incident_id = await run_in_threadpool(
                record_intake, engine, str(app_row["org"]), key, digest, alert
            )
        except IntakeConflict:
            raise Problem(
                409, "idempotency_conflict", "Key already used for another payload"
            ) from None
        return {
            "incident_id": str(incident_id),
            "status_url": f"/v1/incidents/{incident_id}",
        }

    @app.get("/v1/apps")
    def get_apps(request: Request) -> dict[str, object]:
        authenticate_incident_read(request)
        active_org = _request_org(request)
        return {"apps": list_apps(engine, active_org)}

    @app.post("/v1/apps", status_code=201)
    def register_app(payload: AppRegistration, request: Request) -> dict[str, object]:
        authenticate_operator(request)
        active_org = _request_org(request)
        return upsert_app(engine, active_org, payload)

    @app.post("/v1/apps/handshake")
    async def app_handshake(request: Request) -> dict[str, object]:
        app_row = await run_in_threadpool(_authenticate_ingest_key, request)
        verified_at = await run_in_threadpool(mark_app_sdk_verified, engine, app_row["id"])
        return {
            "verified": True,
            "service": str(app_row["service"]),
            "environment": str(app_row["environment"]),
            "sdk_verified_at": verified_at.isoformat(),
        }

    @app.post("/v1/apps/{app_id}/rotate-key")
    def rotate_app_key(app_id: str, request: Request) -> dict[str, object]:
        authenticate_operator(request)
        active_org = _request_org(request)
        identifier = parse_incident_id(app_id)
        updated = rotate_app_ingest_key(engine, active_org, identifier)
        if updated is None:
            raise Problem(404, "app_not_found", "Service not found")
        return updated

    @app.get("/v1/apps/{app_id}/verify")
    async def verify_app(app_id: str, request: Request) -> dict[str, object]:
        authenticate_operator(request)
        active_org = _request_org(request)
        identifier = parse_incident_id(app_id)
        with engine.connect() as connection:
            app_row = connection.execute(
                select(monitored_apps).where(
                    monitored_apps.c.id == identifier,
                    monitored_apps.c.org == active_org,
                )
            ).mappings().one_or_none()
            if app_row is None:
                raise Problem(404, "app_not_found", "Service not found")
            alerts_count = connection.execute(
                select(func.count())
                .select_from(incidents)
                .where(
                    incidents.c.org == active_org,
                    incidents.c.service == app_row["service"],
                    incidents.c.environment == app_row["environment"],
                )
            ).scalar_one()
        online = False
        status_code: int | None = None
        health_url = app_row["health_url"]
        if health_url:
            try:
                async with httpx.AsyncClient(
                    timeout=5.0, follow_redirects=False
                ) as client:
                    res = await client.get(str(health_url))
                    status_code = res.status_code
                    online = res.status_code < 500
            except httpx.HTTPError:
                online = False
        return {
            "online": online,
            "status_code": status_code,
            "sdk_verified": app_row["sdk_verified_at"] is not None,
            "sdk_verified_at": (
                app_row["sdk_verified_at"].isoformat()
                if app_row["sdk_verified_at"] is not None
                else None
            ),
            "alerts_received": int(alerts_count),
        }

    @app.post("/v1/deploys", status_code=202)
    def submit_deploy(payload: DeployEventIn, request: Request) -> dict[str, str]:
        authenticate_operator(request)
        active_org = _request_org(request)
        if (
            active_org == org
            and (payload.service, payload.environment) in webhook_scope
        ) or get_app(engine, active_org, payload.service, payload.environment) is not None:
            deploy_id = record_deploy(engine, active_org, payload)
            return {"deploy_id": str(deploy_id)}
        raise Problem(
            403, "forbidden", "Webhook scope excludes this service or environment"
        )

    @app.get("/v1/incidents")
    def list_incidents(request: Request) -> dict[str, object]:
        authenticate_incident_read(request)
        active_org = _request_org(request)
        allowed_scope = sorted(_effective_operator_scope(active_org))
        if not allowed_scope:
            return {"incidents": []}
        query = (
            select(
                incidents.c.id.label("incident_id"),
                incidents.c.service,
                incidents.c.environment,
                incidents.c.alertname,
                incidents.c.status,
                incidents.c.stage,
                incidents.c.occurrences,
                incidents.c.created_at,
            )
            .where(
                incidents.c.org == active_org,
                tuple_(incidents.c.service, incidents.c.environment).in_(allowed_scope),
            )
            .order_by(incidents.c.created_at.desc(), incidents.c.id.desc())
            .limit(50)
        )
        with engine.connect() as connection:
            return {
                "incidents": [
                    dict(record) for record in connection.execute(query).mappings()
                ]
            }

    @app.get("/v1/incidents/{incident_id}")
    def status(incident_id: str, request: Request) -> dict[str, object]:
        authenticate_incident_read(request)
        active_org = _request_org(request)
        identifier = parse_incident_id(incident_id)
        with engine.connect() as connection:
            record = scoped_incident(
                connection, identifier, target_org=active_org, include_results=True
            )
        response = {
            "incident_id": record["id"],
            "service": record["service"],
            "environment": record["environment"],
            "alertname": record["alertname"],
            "status": record["status"],
            "stage": record["stage"],
            "version": record["version"],
            "occurrences": record["occurrences"],
            "first_occurrence_at": record["first_occurrence_at"],
            "last_occurrence_at": record["last_occurrence_at"],
            "previous_incident_id": record["previous_incident_id"],
        }
        references = []
        if record["checkpoint"] is not None:
            response["findings"] = record["checkpoint"]
            references.append("seeded-findings-v1")
        if record["report"] is not None:
            response["report"] = record["report"]
            references.append("seeded-report-v1")
        response["result_references"] = references
        return response

    @app.get("/v1/incidents/{incident_id}/events")
    def timeline(incident_id: str, request: Request) -> dict[str, object]:
        authenticate_incident_read(request)
        active_org = _request_org(request)
        identifier = parse_incident_id(incident_id)
        with engine.connect() as connection:
            record = scoped_incident(connection, identifier, target_org=active_org)
            cursor = request.query_params.get("cursor", "0")
            limit = request.query_params.get("limit", "50")
            if (
                not re.fullmatch(r"[0-9]{1,10}", cursor)
                or int(cursor) > 2_147_483_647
                or not re.fullmatch(r"[0-9]{1,3}", limit)
                or not 1 <= int(limit) <= 200
            ):
                raise Problem(
                    422,
                    "invalid_pagination",
                    "Supply a sequence cursor and limit from 1 to 200",
                )
            events = (
                connection.execute(
                    select(incident_events)
                    .where(
                        incident_events.c.incident_id == record["id"],
                        incident_events.c.seq > int(cursor),
                    )
                    .order_by(incident_events.c.seq)
                    .limit(int(limit))
                )
                .mappings()
                .all()
            )
        return {
            "events": [dict(event) for event in events],
            "next_cursor": events[-1]["seq"] if events else int(cursor),
        }

    @app.post("/v1/incidents/{incident_id}/cancel", status_code=202)
    def cancel(incident_id: str, request: Request) -> dict[str, object]:
        authenticate_operator(request)
        active_org = _request_org(request)
        identifier = parse_incident_id(incident_id)
        with engine.connect() as connection:
            record = scoped_incident(connection, identifier, target_org=active_org)
        return request_cancellation(engine, record["id"])

    app.mount(
        "/monitor",
        StaticFiles(directory=Path(__file__).with_name("monitor"), html=True),
        name="incident-monitor",
    )
    return app
