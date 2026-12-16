import asyncio
import logging
import os
import signal
from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack, suppress
from time import monotonic

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

from ai_sre.contracts import SeededFindings
from ai_sre.evidence.pilot import PilotFindings
from ai_sre.inference.gateway import OFFLINE_GATEWAY, ModelGateway, configured_gateway
from ai_sre.observability import log_worker
from ai_sre.storage.work import (
    HEARTBEAT_SECONDS,
    POLL_SECONDS,
    Claim,
    acknowledge_stop,
    check_lease,
    claim_next,
    record_result,
)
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


async def _collect(
    claim: Claim, collector: Callable[..., Awaitable[SeededFindings]] | None = None
) -> SeededFindings:
    async with asyncio.timeout(CONNECTOR_TIMEOUT):
        return await (collector or collect)(
            claim.service,
            claim.environment,
            claim.alertname,
            claim.alert_started_at,
            claim.org,
        )


async def _investigate(
    engine: Engine, claim: Claim, pause: float, gateway: ModelGateway, collector=None
) -> str:
    heartbeat_at = asyncio.get_running_loop().time() + HEARTBEAT_SECONDS
    if not await asyncio.to_thread(check_lease, engine, claim):
        raise LeaseLost
    if claim.checkpoint is not None:
        findings = PilotFindings.model_validate(claim.checkpoint)
    else:
        try:
            findings, heartbeat_at = await _in_lease(
                engine, claim, _collect(claim, collector), heartbeat_at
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
    return "report_committed" if accepted else "late_result_ignored"


async def run_investigation(
    engine: Engine,
    claim: Claim,
    pause: float,
    gateway: ModelGateway = OFFLINE_GATEWAY,
    *,
    collector: Callable[..., Awaitable[SeededFindings]] | None = None,
) -> None:
    log_worker(
        "lease_claimed", attempt=claim.attempt, resumed=claim.checkpoint is not None
    )
    try:
        try:
            async with asyncio.timeout(claim.monotonic_deadline - monotonic()):
                outcome = await _investigate(engine, claim, pause, gateway, collector)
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
    *,
    collector: Callable[..., Awaitable[SeededFindings]] | None = None,
) -> None:
    active: set[asyncio.Task] = set()
    try:
        while not stopping.is_set():
            active = {task for task in active if not task.done()}
            try:
                for _ in range(MAX_CONCURRENCY - len(active)):
                    if stopping.is_set():
                        break
                    claim = await asyncio.to_thread(claim_next, engine)
                    if claim is None:
                        break
                    active.add(
                        asyncio.create_task(
                            run_investigation(
                                engine, claim, pause, gateway, collector=collector
                            )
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
    url = make_url(os.environ["DATABASE_URL"])
    if url.drivername != "postgresql+psycopg":
        raise ValueError("DATABASE_URL requires postgresql+psycopg")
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
