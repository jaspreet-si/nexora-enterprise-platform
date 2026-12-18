"""Redis client dependency."""

from __future__ import annotations

from fastapi import Request
from redis.asyncio.client import Redis


def get_redis(request: Request) -> Redis[str]:
    redis: Redis[str] = request.app.state.redis
    return redis
