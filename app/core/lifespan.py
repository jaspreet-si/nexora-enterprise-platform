"""FastAPI application lifespan: infrastructure startup and shutdown."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI

from app.core.config import Settings
from app.core.logging import configure_logging, get_logger
from app.infrastructure.database.engine import create_engine, dispose_engine
from app.infrastructure.database.session import create_session_factory
from app.infrastructure.redis.cache import RedisCache
from app.infrastructure.redis.client import close_redis, create_redis_pool

if TYPE_CHECKING:
    from redis.asyncio.client import Redis
    from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings

    configure_logging(settings)
    logger.info("starting_application", environment=settings.environment)

    engine: AsyncEngine = create_engine(settings)
    session_factory: async_sessionmaker[AsyncSession] = create_session_factory(engine)
    redis: Redis[str] = await create_redis_pool(settings)

    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.redis = redis
    app.state.cache = RedisCache(redis, enabled=settings.redis_cache_enabled)

    try:
        yield
    finally:
        logger.info("shutting_down_application")
        await close_redis(redis)
        await dispose_engine(engine)
