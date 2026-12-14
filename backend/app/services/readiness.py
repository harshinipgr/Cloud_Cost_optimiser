"""Readiness: can this instance serve traffic? Probes every dependency concurrently."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from pymongo import AsyncMongoClient
from redis.asyncio import Redis
from sqlalchemy import Engine, text
from sqlalchemy.exc import ProgrammingError
from starlette.concurrency import run_in_threadpool

from app.schemas.health import CheckStatus, ReadinessReport

logger = logging.getLogger(__name__)

Probe = Callable[[], Awaitable[CheckStatus]]


async def check_readiness(probes: Mapping[str, Probe], timeout: float) -> ReadinessReport:
    async def run(name: str, probe: Probe) -> tuple[str, CheckStatus]:
        try:
            return name, await asyncio.wait_for(probe(), timeout)
        except TimeoutError:
            logger.warning("readiness probe %s timed out after %ss", name, timeout)
            return name, CheckStatus.TIMEOUT
        except Exception as exc:
            # Type only: driver messages can contain hostnames, usernames or DSNs.
            logger.warning("readiness probe %s failed: %s", name, type(exc).__name__)
            return name, CheckStatus.UNAVAILABLE

    results = await asyncio.gather(*(run(n, p) for n, p in probes.items()))
    checks = dict(results)
    ready = all(status is CheckStatus.OK for status in checks.values())
    return ReadinessReport(status="ready" if ready else "not_ready", checks=checks)


def postgres_probe(engine: Engine, expected_revision: str) -> Probe:
    def _check() -> CheckStatus:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            try:
                current = conn.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one_or_none()
            except ProgrammingError:  # alembic_version missing: never migrated
                return CheckStatus.MIGRATIONS_PENDING
        return CheckStatus.OK if current == expected_revision else CheckStatus.MIGRATIONS_PENDING

    async def probe() -> CheckStatus:
        # Sync driver: run off the event loop. connect_timeout bounds the thread even if
        # wait_for gives up on it first.
        return await run_in_threadpool(_check)

    return probe


def mongo_probe(client: AsyncMongoClient[dict[str, Any]]) -> Probe:
    async def probe() -> CheckStatus:
        await client.admin.command("ping")
        return CheckStatus.OK

    return probe


def redis_probe(client: Redis) -> Probe:
    async def probe() -> CheckStatus:
        await client.ping()
        return CheckStatus.OK

    return probe
