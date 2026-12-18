"""Shared dependency helpers (composition root accessors)."""

from __future__ import annotations

from fastapi import Request

from app.core.config import Settings
from app.infrastructure.database.uow import SqlAlchemyUnitOfWork
from app.infrastructure.redis.cache import RedisCache


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_cache(request: Request) -> RedisCache:
    cache: RedisCache = request.app.state.cache
    return cache


async def unit_of_work(request: Request) -> SqlAlchemyUnitOfWork:
    factory = request.app.state.session_factory
    return SqlAlchemyUnitOfWork(factory)
