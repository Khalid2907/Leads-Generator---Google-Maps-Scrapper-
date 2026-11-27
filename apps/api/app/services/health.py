"""Optional probes for the development infrastructure."""

import asyncio
from collections.abc import Awaitable

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


async def _check_database(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    finally:
        await engine.dispose()


async def _check_redis(url: str) -> None:
    async with Redis.from_url(url) as client:
        await client.execute_command("PING")


async def _probe(service: str, check: Awaitable[None]) -> str:
    try:
        await asyncio.wait_for(check, timeout=2)
    except Exception as exc:
        logger.warning("health_probe_failed", service=service, error_type=type(exc).__name__)
        return "unavailable"
    return "ok"


async def check_infrastructure(settings: Settings) -> dict[str, str]:
    if not settings.check_infra_on_health:
        return {"database": "skipped", "redis": "skipped"}
    database, redis = await asyncio.gather(
        _probe("database", _check_database(settings.database_url)),
        _probe("redis", _check_redis(settings.redis_url)),
    )
    return {"database": database, "redis": redis}
