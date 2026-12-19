import asyncio
import logging
import os
import signal
from collections.abc import Awaitable
from contextlib import AsyncExitStack, suppress
from time import monotonic

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

from ai_sre.contracts import SeededFindings
from ai_sre.evidence.pilot import PilotFindings
from ai_sre.inference.gateway import OFFLINE_GATEWAY, ModelGateway, configured_gateway
from ai_sre.notifications import format_notification_payload, send_webhook_notification
from ai_sre.observability import log_worker
from ai_sre.storage import normalize_database_url
from ai_sre.storage.work import (
    HEARTBEAT_SECONDS,
    POLL_SECONDS,
    Claim,
    acknowledge_stop,
    check_lease,
    claim_next,
    record_result,
)
from ai_sre.telemetry.live import collect_live, poll_health_once
from ai_sre.telemetry.seeded import CONNECTOR_TIMEOUT, collect

MAX_CONCURRENCY = 3


class LeaseLost(Exception):
    pass


async def _in_lease(
    engine: Engine,
    claim: Claim,
    work: Awaitable,
    heartbeat_at: float,
) -> tuple[object, float]:
    task = asyncio.ensure_future(work)
    loop = asyncio.get_running_loop()
    try:
        while True:
            timeout = min(POLL_SECONDS, max(0, heartbeat_at - loop.time()))
            done, _ = await asyncio.wait({task}, timeout=timeout)
            if done:
                return task.result(), heartbeat_at
            renew = loop.time() >= heartbeat_at
            if not await asyncio.to_thread(check_lease, engine, claim, renew):
                raise LeaseLost
            if renew:
                heartbeat_at = loop.time() + HEARTBEAT_SECONDS
                log_worker("lease_renewed", attempt=claim.attempt)
    finally:
        if not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


async def _collect(claim: Claim, engine: Engine | None = None) -> SeededFindings:
    mode = os.environ.get("TELEMETRY_MODE", "seeded").lower()
    async with asyncio.timeout(CONNECTOR_TIMEOUT):
        if mode == "live" and engine is not None:
            return await collect_live(
                engine,
                claim.service,
                claim.environment,
                claim.alertname,
                claim.alert_started_at,
                claim.org,
            )
        return await collect(
            claim.service,
            claim.environment,
            claim.alertname,
            claim.alert_started_at,
            claim.org,
        )


async def _investigate(
    engine: Engine, claim: Claim, pause: float, gateway: ModelGateway
) -> str:
    heartbeat_at = asyncio.get_running_loop().time() + HEARTBEAT_SECONDS
    if not await asyncio.to_thread(check_lease, engine, claim):
        raise LeaseLost
    if claim.checkpoint is not None:
        findings = PilotFindings.model_validate(claim.checkpoint)
    else:
        try:
            findings, heartbeat_at = await _in_lease(
                engine, claim, _collect(claim, engine), heartbeat_at
            )
        except TimeoutError:
            await asyncio.to_thread(
                record_result, engine, claim, failure="connector_timeout"
            )
            return "connector_timeout"
        if not await asyncio.to_thread(record_result, engine, claim, findings=findings):
            raise LeaseLost
        log_worker("checkpoint_committed", attempt=claim.attempt)
        if pause and claim.attempt == 1:
            _, heartbeat_at = await _in_lease(
                engine, claim, asyncio.sleep(pause), heartbeat_at
            )
    if not await asyncio.to_thread(check_lease, engine, claim):
        raise LeaseLost
    report, _ = await _in_lease(
        engine, claim, gateway.summarize(engine, claim, findings), heartbeat_at
    )
    if report is None:
        raise LeaseLost
    if report.reason == "authentication_failed":
        log_worker("model_authentication_failed")
    accepted = await asyncio.to_thread(record_result, engine, claim, report=report)
    if accepted:
        notify_url = os.environ.get("NOTIFY_WEBHOOK_URL", "").strip()
        if notify_url:
            payload = format_notification_payload(
                incident_id=claim.incident_id,
                service=claim.service,
                environment=claim.environment,
                status=report.status,
                diagnosis=report.summary,
            )
            await send_webhook_notification(notify_url, payload)
    return "report_committed" if accepted else "late_result_ignored"


async def run_investigation(
    engine: Engine, claim: Claim, pause: float, gateway: ModelGateway = OFFLINE_GATEWAY
) -> None:
    log_worker(
        "lease_claimed", attempt=claim.attempt, resumed=claim.checkpoint is not None
    )
    try:
        try:
            async with asyncio.timeout(claim.monotonic_deadline - monotonic()):
                outcome = await _investigate(engine, claim, pause, gateway)
        except LeaseLost:
            outcome = "lease_stopped"
        except TimeoutError:
            # The poller seals overdue jobs using the database clock.
            outcome = "local_deadline_reached"
        except (ValueError, RuntimeError, OSError):
            await asyncio.to_thread(
                record_result, engine, claim, failure="synthetic_step_failed"
            )
            outcome = "step_failed"
        await asyncio.to_thread(acknowledge_stop, engine, claim)
    except SQLAlchemyError:
        outcome = "store_unavailable"
    log_worker(outcome, attempt=claim.attempt)


async def serve(
    engine: Engine,
    stopping: asyncio.Event,
    pause: float,
    gateway: ModelGateway = OFFLINE_GATEWAY,
) -> None:
    active: set[asyncio.Task] = set()
    live_mode = os.environ.get("TELEMETRY_MODE", "seeded").lower() == "live"
    poll_interval = float(os.environ.get("HEALTH_POLL_SECONDS", "60"))
    health_failures: dict[tuple[str, str], int] = {}
    next_health_poll = 0.0
    try:
        while not stopping.is_set():
            active = {task for task in active if not task.done()}
            if live_mode and poll_interval > 0 and monotonic() >= next_health_poll:
                next_health_poll = monotonic() + poll_interval
                try:
                    triggered = await poll_health_once(engine, None, health_failures)
                    for target in triggered:
                        log_worker("health_poll_triggered", target=target)
                except SQLAlchemyError:
                    log_worker("store_unavailable")
            try:
                for _ in range(MAX_CONCURRENCY - len(active)):
                    if stopping.is_set():
                        break
                    claim = await asyncio.to_thread(claim_next, engine)
                    if claim is None:
                        break
                    active.add(
                        asyncio.create_task(
                            run_investigation(engine, claim, pause, gateway)
                        )
                    )
            except SQLAlchemyError:
                log_worker("store_unavailable")
            with suppress(TimeoutError):
                await asyncio.wait_for(stopping.wait(), timeout=POLL_SECONDS)
    finally:
        # Allow short transactions to finish. Any unresolved job is reclaimed after expiry.
        if active:
            _, pending = await asyncio.wait(active, timeout=POLL_SECONDS)
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    pause = float(os.environ.get("SYNTHETIC_CHECKPOINT_PAUSE_SECONDS", "0"))
    if not 0 <= pause <= 180:
        raise ValueError("SYNTHETIC_CHECKPOINT_PAUSE_SECONDS must be between 0 and 180")
    url = normalize_database_url(os.environ["DATABASE_URL"])
    engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_timeout=3,
        connect_args={
            "connect_timeout": 3,
            "options": f"{url.query.get('options', '')} -cstatement_timeout=3000",
        },
    )
    stopping = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, stopping.set)
    try:
        async with AsyncExitStack() as resources:
            gateway = await configured_gateway(resources)
            await serve(engine, stopping, pause, gateway)
    finally:
        await asyncio.to_thread(engine.dispose)


if __name__ == "__main__":
    asyncio.run(main())
