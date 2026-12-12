import hashlib
import hmac
import json
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from ai_sre.contracts import AlertmanagerWebhook, ScopeLabel
from ai_sre.storage import (
    IntakeConflict,
    incidents,
    intake_requests,
    jobs,
    record_intake,
)

MAX_BODY_BYTES = 64 * 1024
REQUEST_KEY = re.compile(r"[A-Za-z0-9._:-]{1,128}")
scope_label = TypeAdapter(ScopeLabel)


class Problem(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def _scope(value: str) -> frozenset[tuple[str, str]]:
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
    webhook_scope = _scope(os.environ.get("PILOT_SCOPE", "checkout:staging"))
    operator_scope_value = os.environ.get("OPERATOR_SCOPE")
    operator_scope = (
        _scope(operator_scope_value) if operator_scope_value else webhook_scope
    )
    database_url = make_url(os.environ["DATABASE_URL"])
    if database_url.drivername != "postgresql+psycopg":
        raise ValueError("DATABASE_URL requires postgresql+psycopg")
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

    @app.exception_handler(Problem)
    async def problem_response(request: Request, exc: Problem) -> JSONResponse:
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if exc.status == 401 and request.method == "GET"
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
            for table in (incidents, jobs, intake_requests):
                connection.execute(select(next(iter(table.c))).limit(0))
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

    @app.get("/v1/incidents/{incident_id}")
    def status(incident_id: str, request: Request) -> dict[str, object]:
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if (
            scheme.lower() != "bearer"
            or not token.isascii()
            or not hmac.compare_digest(token.encode("ascii"), operator_token)
        ):
            raise Problem(401, "unauthorized", "Missing or invalid operator credential")
        try:
            identifier = UUID(incident_id)
        except ValueError:
            raise Problem(404, "incident_not_found", "Incident not found") from None
        with engine.connect() as connection:
            record = (
                connection.execute(
                    select(incidents).where(incidents.c.id == identifier)
                )
                .mappings()
                .one_or_none()
            )
        if record is None:
            raise Problem(404, "incident_not_found", "Incident not found")
        if (
            record["org"] != org
            or (record["service"], record["environment"]) not in operator_scope
        ):
            raise Problem(403, "forbidden", "Operator scope excludes this incident")
        return {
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
            "result_references": [],
        }

    return app
