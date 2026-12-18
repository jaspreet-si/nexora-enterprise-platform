"""Integration tests for Redis cache service."""

import os

import pytest
from app.core.config import Settings
from app.infrastructure.redis.cache import RedisCache, build_cache_key
from app.infrastructure.redis.client import close_redis, create_redis_pool


@pytest.mark.asyncio
async def test_cache_set_get_delete() -> None:
    settings = Settings(
        redis_url=os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
        jwt_access_secret="x" * 32,
    )
    try:
        redis = await create_redis_pool(settings)
    except Exception as exc:
        pytest.skip(f"Redis not available: {exc}")

    cache = RedisCache(redis, enabled=True)
    key = build_cache_key("test", suffix="integration")
    try:
        await cache.set(key, {"ok": True}, ttl_seconds=30)
        value = await cache.get(key)
        assert value == {"ok": True}
        await cache.delete(key)
        assert await cache.get(key) is None
    finally:
        await close_redis(redis)
