from dataclasses import dataclass
from datetime import UTC, timedelta
from decimal import Decimal

from sqlalchemy import func, insert, or_, select, update
from sqlalchemy.engine import Engine

from ai_sre.inference.model import (
    PROMPT_VERSION,
    RESERVED_TOKENS,
    RETRYABLE,
    Adapter,
    ModelResult,
    Provider,
)
from ai_sre.storage import _lock, incidents, model_attempts
from ai_sre.storage.work import Claim, _locked_job, _valid

INCIDENT_MICRODOLLARS = 1_000_000
SERVICE_MONTHLY_MICRODOLLARS = Decimal(1_000_000)
INCIDENT_TOKENS = 150_000
MAX_MODEL_ATTEMPTS = 2


@dataclass(frozen=True)
class Reservation:
    attempt: int
    org: str


@dataclass(frozen=True)
class Stop:
    outcome: str
    adapter: Adapter
    wait_seconds: float = 0


def reserve(
    engine: Engine,
    claim: Claim,
    provider: Provider,
    monthly_cap: Decimal,
    prompt_version: str = PROMPT_VERSION,
    service_cap: Decimal = SERVICE_MONTHLY_MICRODOLLARS,
) -> Reservation | Stop:
    attempts = model_attempts.c
    with engine.begin() as connection:
        job = _locked_job(connection, claim.incident_id)
        org, service, environment = connection.execute(
            select(
                incidents.c.org,
                incidents.c.service,
                incidents.c.environment,
            ).where(incidents.c.id == job.incident_id)
        ).one()
        _lock(connection, "model-budget", org)
        now = connection.scalar(select(func.clock_timestamp()))
        if not _valid(job, claim, now):
            return Stop("lease_stopped", provider.adapter)
        prior = connection.execute(
            select(model_attempts)
            .where(attempts.job_id == claim.job_id)
            .order_by(attempts.attempt.desc())
            .limit(1)
        ).one_or_none()
        if prior is not None:
            if prior.outcome == "reserved":
                return Stop("usage_unknown", prior.adapter)
            if (
                prior.outcome not in RETRYABLE
                or prior.attempt >= MAX_MODEL_ATTEMPTS
                or prior.adapter != provider.adapter
                or prior.model != provider.model
                or prior.price_version != provider.price.version
            ):
                return Stop(prior.outcome, prior.adapter)
            if prior.retry_at and prior.retry_at > now:
                wait = (prior.retry_at - now).total_seconds()
                return Stop(
                    prior.outcome,
                    prior.adapter,
                    wait if prior.retry_at < job.deadline else 0,
                )

        month_start = now.astimezone(UTC).replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )
        cost = func.coalesce(
            attempts.actual_microdollars, attempts.reserved_microdollars
        )
        tokens = func.coalesce(
            attempts.input_tokens
            + attempts.output_tokens
            + attempts.cache_read_tokens
            + attempts.cache_creation_tokens,
            attempts.reserved_tokens,
        )
        service_incident_ids = select(incidents.c.id).where(
            incidents.c.org == org,
            incidents.c.service == service,
            incidents.c.environment == environment,
        )
        incident_cost, incident_tokens, month_cost, service_month_cost = connection.execute(
            select(
                func.coalesce(
                    func.sum(cost).filter(attempts.incident_id == job.incident_id), 0
                ),
                func.coalesce(
                    func.sum(tokens).filter(attempts.incident_id == job.incident_id), 0
                ),
                func.coalesce(
                    func.sum(cost).filter(
                        or_(
                            attempts.started_at >= month_start,
                            attempts.actual_microdollars.is_(None),
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(cost).filter(
                        attempts.incident_id.in_(service_incident_ids),
                        or_(
                            attempts.started_at >= month_start,
                            attempts.actual_microdollars.is_(None),
                        ),
                    ),
                    0,
                ),
            ).where(attempts.org == org)
        ).one()

        estimate = provider.price.reserved_microdollars
        if (
            incident_cost + estimate > INCIDENT_MICRODOLLARS
            or incident_tokens + RESERVED_TOKENS > INCIDENT_TOKENS
            or month_cost + estimate > monthly_cap
            or service_month_cost + estimate > service_cap
        ):
            return Stop("budget_exhausted", provider.adapter)

        attempt = 1 if prior is None else prior.attempt + 1
        connection.execute(
            insert(model_attempts).values(
                job_id=job.id,
                incident_id=job.incident_id,
                org=org,
                attempt=attempt,
                adapter=provider.adapter,
                model=provider.model,
                prompt_version=prompt_version,
                price_version=provider.price.version,
                started_at=now,
                outcome="reserved",
                reserved_tokens=RESERVED_TOKENS,
                reserved_microdollars=estimate,
            )
        )
        return Reservation(attempt, org)


def settle(
    engine: Engine,
    claim: Claim,
    reservation: Reservation,
    provider: Provider,
    result: ModelResult,
) -> str:
    usage = result.usage
    actual = provider.price.microdollars(usage) if usage is not None else None
    outcome = result.outcome
    if usage is None and (outcome == "succeeded" or outcome in RETRYABLE):
        outcome = "usage_unknown"
    if usage is not None and (
        usage.total > RESERVED_TOKENS or actual > provider.price.reserved_microdollars
    ):
        outcome = "usage_exceeded"
    with engine.begin() as connection:
        _lock(connection, "model-budget", reservation.org)
        ended = connection.scalar(select(func.clock_timestamp()))
        # A delay longer than the five-minute run can only terminate the retry.
        retry_at = ended + timedelta(seconds=min(301, max(1, result.retry_after)))
        connection.execute(
            update(model_attempts)
            .where(
                model_attempts.c.job_id == claim.job_id,
                model_attempts.c.attempt == reservation.attempt,
                model_attempts.c.outcome == "reserved",
            )
            .values(
                outcome=outcome,
                finished_at=ended,
                request_id=result.request_id,
                retry_at=retry_at if outcome in RETRYABLE else None,
                input_tokens=usage.input_tokens if usage is not None else None,
                output_tokens=usage.output_tokens if usage is not None else None,
                cache_read_tokens=usage.cache_read_input_tokens
                if usage is not None
                else None,
                cache_creation_tokens=usage.cache_creation_input_tokens
                if usage is not None
                else None,
                actual_microdollars=actual,
            )
        )
    return outcome
