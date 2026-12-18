import hashlib
import secrets
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Uuid,
    delete,
    func,
    insert,
    select,
    text,
    tuple_,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import URL, Connection, Engine, make_url


def normalize_database_url(raw: str) -> URL:
    url = make_url(raw)
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise ValueError("DATABASE_URL requires postgresql+psycopg")
    return url

from ai_sre.contracts import Alert, AppRegistration, DeployEventIn

metadata = MetaData()
incidents = Table(
    "incidents",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("org", String(63), nullable=False),
    Column("service", String(63), nullable=False),
    Column("environment", String(63), nullable=False),
    Column("alertname", String(128), nullable=False),
    Column("fingerprint", String(64)),
    Column("alert_identity", String(133), nullable=False),
    Column("status", String(32), nullable=False),
    Column("stage", String(32), nullable=False),
    Column("version", Integer, nullable=False),
    Column("occurrences", Integer, nullable=False),
    Column("first_occurrence_at", DateTime(timezone=True), nullable=False),
    Column("last_occurrence_at", DateTime(timezone=True), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("closed_at", DateTime(timezone=True)),
    Column("previous_incident_id", ForeignKey("incidents.id")),
)
incident_scope = (incidents.c.org, incidents.c.service, incidents.c.environment)
Index(
    "uq_incidents_open_alert",
    *incident_scope,
    incidents.c.alert_identity,
    unique=True,
    postgresql_where=incidents.c.closed_at.is_(None),
)
Index(
    "ix_incidents_alert_history",
    *incident_scope,
    incidents.c.alert_identity,
    incidents.c.created_at.desc(),
)
jobs = Table(
    "jobs",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("incident_id", ForeignKey("incidents.id"), nullable=False, unique=True),
    Column("status", String(32), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column(
        "available_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.clock_timestamp(),
    ),
    Column("attempt", Integer, nullable=False, server_default="0"),
    Column("owner", Uuid),
    Column("lease_until", DateTime(timezone=True)),
    Column("heartbeat_at", DateTime(timezone=True)),
    Column("first_claimed_at", DateTime(timezone=True)),
    Column("deadline", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
    Column("checkpoint", JSONB),
    Column("report", JSONB),
)
Index("ix_jobs_available", jobs.c.status, jobs.c.available_at)
model_attempts = Table(
    "model_attempts",
    metadata,
    Column("job_id", ForeignKey("jobs.id"), primary_key=True),
    Column("attempt", Integer, primary_key=True),
    Column("incident_id", ForeignKey("incidents.id"), nullable=False, index=True),
    Column("org", String(63), nullable=False),
    Column("adapter", String(32), nullable=False),
    Column("model", String(100), nullable=False),
    Column("prompt_version", String(64), nullable=False),
    Column("price_version", String(64), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("retry_at", DateTime(timezone=True)),
    Column("outcome", String(32), nullable=False),
    Column("request_id", String(100)),
    Column("reserved_tokens", Integer, nullable=False),
    Column("reserved_microdollars", Numeric(24, 9), nullable=False),
    Column("input_tokens", Integer),
    Column("output_tokens", Integer),
    Column("cache_read_tokens", Integer),
    Column("cache_creation_tokens", Integer),
    Column("actual_microdollars", Numeric(24, 9)),
)
Index("ix_model_attempts_org_started", model_attempts.c.org, model_attempts.c.started_at)

incident_events = Table(
    "incident_events",
    metadata,
    Column("incident_id", ForeignKey("incidents.id"), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("event_id", Uuid, nullable=False, unique=True),
    Column("event_type", String(32), nullable=False),
    Column("actor", String(32), nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    Column("schema_version", Integer, nullable=False),
    Column("data", JSONB, nullable=False),
)
intake_requests = Table(
    "intake_requests",
    metadata,
    Column("org", String(63), primary_key=True),
    Column("source", String(32), primary_key=True),
    Column("request_key", String(128), primary_key=True),
    Column("payload_digest", String(64), nullable=False),
    Column("incident_id", ForeignKey("incidents.id"), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False, index=True),
)

IDEMPOTENCY_TTL = timedelta(hours=24)


class IntakeConflict(Exception):
    pass


def _lock(connection: Connection, *parts: str) -> None:
    # Labels/keys cannot contain spaces. PostgreSQL releases this lock with the transaction.
    connection.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:identity, 0))"),
        {"identity": " ".join(parts)},
    )


def append_event(
    connection: Connection,
    incident_id: UUID,
    event_type: str,
    actor: str,
    data: dict[str, object] | None = None,
    *,
    occurred_at=None,
) -> None:
    # All event writers hold the incident row lock (or own its uncommitted insert).
    next_seq = (
        select(func.coalesce(func.max(incident_events.c.seq), 0) + 1)
        .where(incident_events.c.incident_id == incident_id)
        .scalar_subquery()
    )
    connection.execute(
        insert(incident_events).values(
            incident_id=incident_id,
            seq=next_seq,
            event_id=uuid4(),
            event_type=event_type,
            actor=actor,
            data=data or {},
            occurred_at=occurred_at
            if occurred_at is not None
            else func.clock_timestamp(),
            recorded_at=func.clock_timestamp(),
            schema_version=1,
        )
    )


def record_intake(
    engine: Engine, org: str, key: str, digest: str, alert: Alert
) -> UUID:
    labels = alert.labels
    fingerprint = alert.fingerprint.lower() if alert.fingerprint else None
    identity = f"fp:{fingerprint}" if fingerprint else f"name:{labels.alertname}"
    with engine.begin() as connection:
        _lock(connection, "request", org, key)
        request = (
            intake_requests.c.org == org,
            intake_requests.c.source == "alertmanager",
            intake_requests.c.request_key == key,
        )
        previous = connection.execute(
            select(intake_requests).where(*request)
        ).one_or_none()
        now = connection.scalar(select(func.clock_timestamp()))
        if previous and previous.expires_at > now:
            if previous.payload_digest != digest:
                raise IntakeConflict
            return previous.incident_id
        if previous:
            connection.execute(delete(intake_requests).where(*request))

        _lock(connection, "alert", org, labels.service, labels.environment, identity)
        scope = (
            incidents.c.org == org,
            incidents.c.service == labels.service,
            incidents.c.environment == labels.environment,
            incidents.c.alert_identity == identity,
        )
        current = connection.execute(
            select(incidents)
            .where(*scope, incidents.c.closed_at.is_(None))
            .with_for_update()
        ).one_or_none()
        if current:
            incident_id = current.id
            connection.execute(
                update(incidents)
                .where(incidents.c.id == incident_id)
                .values(
                    occurrences=incidents.c.occurrences + 1,
                    version=incidents.c.version + 1,
                    first_occurrence_at=func.least(
                        incidents.c.first_occurrence_at, alert.startsAt
                    ),
                    last_occurrence_at=func.greatest(
                        incidents.c.last_occurrence_at, alert.startsAt
                    ),
                )
            )
        else:
            previous_id = connection.scalar(
                select(incidents.c.id)
                .where(*scope)
                .order_by(incidents.c.created_at.desc(), incidents.c.id.desc())
                .limit(1)
            )
            incident_id = uuid4()
            connection.execute(
                insert(incidents).values(
                    id=incident_id,
                    org=org,
                    service=labels.service,
                    environment=labels.environment,
                    alertname=labels.alertname,
                    fingerprint=fingerprint,
                    alert_identity=identity,
                    status="open",
                    stage="queued",
                    version=1,
                    occurrences=1,
                    first_occurrence_at=alert.startsAt,
                    last_occurrence_at=alert.startsAt,
                    created_at=func.clock_timestamp(),
                    previous_incident_id=previous_id,
                )
            )
            connection.execute(
                insert(jobs).values(
                    id=uuid4(),
                    incident_id=incident_id,
                    status="pending",
                    created_at=func.clock_timestamp(),
                )
            )

        event_data: dict[str, object] = {}
        if labels.category is not None:
            event_data["category"] = labels.category
        if labels.severity is not None:
            event_data["severity"] = labels.severity
        if alert.annotations:
            event_data["annotations"] = alert.annotations

        append_event(
            connection,
            incident_id,
            "alert_repeated" if current else "incident_accepted",
            "alertmanager",
            data=event_data or None,
            occurred_at=alert.startsAt,
        )
        connection.execute(
            insert(intake_requests).values(
                org=org,
                source="alertmanager",
                request_key=key,
                payload_digest=digest,
                incident_id=incident_id,
                expires_at=func.clock_timestamp() + IDEMPOTENCY_TTL,
            )
        )
        # Concurrent intake can own an expired key. Leave its row to that transaction.
        request_pk = tuple_(*intake_requests.primary_key.columns)
        expired = (
            select(*intake_requests.primary_key.columns)
            .where(intake_requests.c.expires_at <= func.now())
            .limit(100)
            .with_for_update(skip_locked=True)
        )
        connection.execute(delete(intake_requests).where(request_pk.in_(expired)))
    return incident_id


monitored_apps = Table(
    "monitored_apps",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("org", String(63), nullable=False),
    Column("service", String(63), nullable=False),
    Column("environment", String(63), nullable=False),
    Column("health_url", String(512)),
    Column("prometheus_url", String(512)),
    Column("loki_url", String(512)),
    Column("ingest_key_hash", String(64)),
    Column("sdk_verified_at", DateTime(timezone=True)),
    Column("enabled", Boolean, nullable=False, server_default="true"),
    Column("created_at", DateTime(timezone=True), nullable=False),
)
Index(
    "uq_monitored_apps_scope",
    monitored_apps.c.org,
    monitored_apps.c.service,
    monitored_apps.c.environment,
    unique=True,
)
Index(
    "uq_monitored_apps_ingest_key",
    monitored_apps.c.ingest_key_hash,
    unique=True,
    postgresql_where=monitored_apps.c.ingest_key_hash.is_not(None),
)

deploy_events = Table(
    "deploy_events",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("org", String(63), nullable=False),
    Column("service", String(63), nullable=False),
    Column("environment", String(63), nullable=False),
    Column("version", String(128), nullable=False),
    Column("commit_sha", String(64)),
    Column("deployed_at", DateTime(timezone=True), nullable=False),
)
Index(
    "ix_deploy_events_scope_time",
    deploy_events.c.org,
    deploy_events.c.service,
    deploy_events.c.environment,
    deploy_events.c.deployed_at.desc(),
)

users = Table(
    "users",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("email", String(254), nullable=False),
    Column("org", String(63), nullable=False),
    Column("password_hash", String(128), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)
Index("uq_users_email", users.c.email, unique=True)
Index("uq_users_org", users.c.org, unique=True)


def authenticate_or_register_user(
    engine: Engine, email: str
) -> dict[str, object]:
    normalized = email.strip().lower()
    with engine.begin() as connection:
        existing = connection.execute(
            select(users).where(users.c.email == normalized)
        ).mappings().one_or_none()
        if existing is not None:
            return {
                "id": existing["id"],
                "email": existing["email"],
                "org": existing["org"],
            }
        user_id = uuid4()
        user_org = f"u-{user_id.hex[:12]}"
        connection.execute(
            insert(users).values(
                id=user_id,
                email=normalized,
                org=user_org,
                password_hash="",
                created_at=func.clock_timestamp(),
            )
        )
        return {"id": user_id, "email": normalized, "org": user_org}


def list_all_enabled_apps(engine: Engine) -> list[dict[str, object]]:
    with engine.connect() as connection:
        rows = connection.execute(
            select(
                monitored_apps.c.id,
                monitored_apps.c.org,
                monitored_apps.c.service,
                monitored_apps.c.environment,
                monitored_apps.c.health_url,
            ).where(monitored_apps.c.enabled.is_(True))
        ).mappings()
        return [dict(row) for row in rows]


def upsert_app(engine: Engine, org: str, app: AppRegistration) -> dict[str, object]:
    raw_key: str | None = None
    with engine.begin() as connection:
        existing = connection.execute(
            select(monitored_apps).where(
                monitored_apps.c.org == org,
                monitored_apps.c.service == app.service,
                monitored_apps.c.environment == app.environment,
            )
        ).mappings().one_or_none()
        if existing is None:
            app_id = uuid4()
            raw_key = f"aisre_{secrets.token_hex(24)}"
            key_hash = hashlib.sha256(raw_key.encode("ascii")).hexdigest()
            connection.execute(
                insert(monitored_apps).values(
                    id=app_id,
                    org=org,
                    service=app.service,
                    environment=app.environment,
                    health_url=app.health_url,
                    prometheus_url=app.prometheus_url,
                    loki_url=app.loki_url,
                    ingest_key_hash=key_hash,
                    enabled=True,
                    created_at=func.clock_timestamp(),
                )
            )
        else:
            app_id = existing["id"]
            values: dict[str, object] = {
                "health_url": app.health_url,
                "prometheus_url": app.prometheus_url,
                "loki_url": app.loki_url,
                "enabled": True,
            }
            if existing["ingest_key_hash"] is None:
                raw_key = f"aisre_{secrets.token_hex(24)}"
                values["ingest_key_hash"] = hashlib.sha256(
                    raw_key.encode("ascii")
                ).hexdigest()
            connection.execute(
                update(monitored_apps)
                .where(monitored_apps.c.id == app_id)
                .values(**values)
            )
        row = dict(
            connection.execute(
                select(monitored_apps).where(monitored_apps.c.id == app_id)
            )
            .mappings()
            .one()
        )
        row.pop("ingest_key_hash", None)
        if raw_key is not None:
            row["ingest_key"] = raw_key
        return row


def list_apps(engine: Engine, org: str) -> list[dict[str, object]]:
    with engine.connect() as connection:
        rows = connection.execute(
            select(
                monitored_apps.c.id,
                monitored_apps.c.org,
                monitored_apps.c.service,
                monitored_apps.c.environment,
                monitored_apps.c.health_url,
                monitored_apps.c.prometheus_url,
                monitored_apps.c.loki_url,
                monitored_apps.c.enabled,
                monitored_apps.c.sdk_verified_at,
                monitored_apps.c.created_at,
            )
            .where(monitored_apps.c.org == org, monitored_apps.c.enabled.is_(True))
            .order_by(monitored_apps.c.service, monitored_apps.c.environment)
        ).mappings()
        return [dict(row) for row in rows]


def get_app_by_key(engine: Engine, raw_key: str) -> dict[str, object] | None:
    if not raw_key or not raw_key.isascii():
        return None
    key_hash = hashlib.sha256(raw_key.encode("ascii")).hexdigest()
    with engine.connect() as connection:
        row = connection.execute(
            select(
                monitored_apps.c.id,
                monitored_apps.c.org,
                monitored_apps.c.service,
                monitored_apps.c.environment,
            ).where(
                monitored_apps.c.ingest_key_hash == key_hash,
                monitored_apps.c.enabled.is_(True),
            )
        ).mappings().one_or_none()
        return dict(row) if row is not None else None


def mark_app_sdk_verified(engine: Engine, app_id: UUID) -> datetime:
    with engine.begin() as connection:
        row = connection.execute(
            update(monitored_apps)
            .where(monitored_apps.c.id == app_id)
            .values(sdk_verified_at=func.clock_timestamp())
            .returning(monitored_apps.c.sdk_verified_at)
        ).one()
        return row[0]


def rotate_app_ingest_key(engine: Engine, org: str, app_id: UUID) -> dict[str, object] | None:
    raw_key = f"aisre_{secrets.token_hex(24)}"
    key_hash = hashlib.sha256(raw_key.encode("ascii")).hexdigest()
    with engine.begin() as connection:
        row = connection.execute(
            update(monitored_apps)
            .where(monitored_apps.c.id == app_id, monitored_apps.c.org == org)
            .values(ingest_key_hash=key_hash, sdk_verified_at=None)
            .returning(
                monitored_apps.c.id,
                monitored_apps.c.org,
                monitored_apps.c.service,
                monitored_apps.c.environment,
                monitored_apps.c.health_url,
                monitored_apps.c.prometheus_url,
                monitored_apps.c.loki_url,
                monitored_apps.c.enabled,
                monitored_apps.c.sdk_verified_at,
                monitored_apps.c.created_at,
            )
        ).mappings().one_or_none()
        if row is None:
            return None
        result = dict(row)
        result["ingest_key"] = raw_key
        return result


def get_app(
    engine: Engine, org: str, service: str, environment: str
) -> dict[str, object] | None:
    with engine.connect() as connection:
        row = connection.execute(
            select(monitored_apps).where(
                monitored_apps.c.org == org,
                monitored_apps.c.service == service,
                monitored_apps.c.environment == environment,
                monitored_apps.c.enabled.is_(True),
            )
        ).mappings().one_or_none()
        return dict(row) if row is not None else None


def record_deploy(engine: Engine, org: str, event: DeployEventIn) -> UUID:
    deploy_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            insert(deploy_events).values(
                id=deploy_id,
                org=org,
                service=event.service,
                environment=event.environment,
                version=event.version,
                commit_sha=event.commit_sha,
                deployed_at=event.deployed_at or func.clock_timestamp(),
            )
        )
    return deploy_id


def latest_deploy(
    engine: Engine, org: str, service: str, environment: str, before: datetime
) -> dict[str, object] | None:
    with engine.connect() as connection:
        row = connection.execute(
            select(deploy_events)
            .where(
                deploy_events.c.org == org,
                deploy_events.c.service == service,
                deploy_events.c.environment == environment,
                deploy_events.c.deployed_at <= before,
            )
            .order_by(deploy_events.c.deployed_at.desc())
            .limit(1)
        ).mappings().one_or_none()
        return dict(row) if row is not None else None
