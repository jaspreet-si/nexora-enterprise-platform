"""Redis cache-aside helpers with tenant-aware key prefixes."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from app.core.logging import get_logger
from redis.asyncio.client import Redis
from redis.exceptions import RedisError

logger = get_logger(__name__)

GLOBAL_PREFIX = "nexora:v1"


def build_cache_key(
    resource: str,
    *,
    organization_id: UUID | None = None,
    suffix: str = "",
) -> str:
    parts = [GLOBAL_PREFIX]
    if organization_id is not None:
        parts.append(f"org:{organization_id}")
    parts.append(resource)
    if suffix:
        parts.append(suffix)
    return ":".join(parts)


class RedisCache:
    """Cache-aside wrapper; fails open when Redis is unavailable."""

    def __init__(self, redis: Redis[str], *, enabled: bool = True) -> None:
        self._redis = redis
        self._enabled = enabled

    async def get(self, key: str) -> Any | None:
        if not self._enabled:
            return None
        try:
            raw = await self._redis.get(key)
            if raw is None:
                return None
            return json.loads(raw)
        except (RedisError, json.JSONDecodeError) as exc:
            logger.warning("cache_get_failed", key=key, error=str(exc))
            return None

    async def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        if not self._enabled:
            return
        try:
            await self._redis.set(key, json.dumps(value), ex=ttl_seconds)
        except (RedisError, TypeError) as exc:
            logger.warning("cache_set_failed", key=key, error=str(exc))

    async def delete(self, key: str) -> None:
        if not self._enabled:
            return
        try:
            await self._redis.delete(key)
        except RedisError as exc:
            logger.warning("cache_delete_failed", key=key, error=str(exc))

    async def delete_pattern(self, pattern: str) -> None:
        if not self._enabled:
            return
        try:
            async for key in self._redis.scan_iter(match=pattern):
                await self._redis.delete(key)
        except RedisError as exc:
            logger.warning("cache_delete_pattern_failed", pattern=pattern, error=str(exc))
