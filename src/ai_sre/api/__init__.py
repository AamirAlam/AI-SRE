import hashlib
import hmac
import json
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import TypeAdapter
from sqlalchemy import create_engine, select, tuple_
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from ai_sre.contracts import AlertmanagerWebhook, ScopeLabel
from ai_sre.observability import IntakeMetrics
from ai_sre.storage import (
    IntakeConflict,
    incident_events,
    incidents,
    intake_requests,
    jobs,
    record_intake,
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

    def authenticate_operator(request: Request) -> None:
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

    def scoped_incident(
        connection, incident_id: UUID, *, include_results: bool = False
    ):
        query = select(incidents).where(incidents.c.id == incident_id)
        if include_results:
            query = query.join(jobs).add_columns(jobs.c.checkpoint, jobs.c.report)
        record = connection.execute(query).mappings().one_or_none()
        if record is None:
            raise Problem(404, "incident_not_found", "Incident not found")
        if (
            record["org"] != org
            or (record["service"], record["environment"]) not in operator_scope
        ):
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

    @app.get("/v1/incidents")
    def list_incidents(request: Request) -> dict[str, object]:
        authenticate_incident_read(request)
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
                incidents.c.org == org,
                tuple_(incidents.c.service, incidents.c.environment).in_(
                    sorted(operator_scope)
                ),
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
        identifier = parse_incident_id(incident_id)
        with engine.connect() as connection:
            record = scoped_incident(connection, identifier, include_results=True)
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
        identifier = parse_incident_id(incident_id)
        with engine.connect() as connection:
            record = scoped_incident(connection, identifier)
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
        identifier = parse_incident_id(incident_id)
        with engine.connect() as connection:
            record = scoped_incident(connection, identifier)
        return request_cancellation(engine, record["id"])

    app.mount(
        "/monitor",
        StaticFiles(directory=Path(__file__).with_name("monitor"), html=True),
        name="incident-monitor",
    )
    return app
