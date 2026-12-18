"""Redis connection pool (one pool per worker process)."""

from __future__ import annotations

from app.core.config import Settings
from redis.asyncio import Redis
from redis.asyncio.client import Redis as RedisClient


async def create_redis_pool(settings: Settings) -> RedisClient[str]:
    return Redis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        max_connections=settings.redis_max_connections,
    )


async def close_redis(client: RedisClient[str]) -> None:
    await client.close()


async def ping_redis(client: RedisClient[str]) -> bool:
    return bool(await client.ping())
