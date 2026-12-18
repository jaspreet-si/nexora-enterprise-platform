"""Database session lifecycle for Celery workers (separate from HTTP request scope)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.infrastructure.database.engine import create_engine

_worker_engine: AsyncEngine | None = None
_worker_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_worker_session_factory(
    settings: Settings | None = None,
) -> async_sessionmaker[AsyncSession]:
    global _worker_engine, _worker_session_factory
    if _worker_session_factory is None:
        settings = settings or get_settings()
        _worker_engine = create_engine(settings)
        _worker_session_factory = async_sessionmaker(
            bind=_worker_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
    if _worker_session_factory is None:
        raise RuntimeError("worker session factory failed to initialize")
    return _worker_session_factory


@asynccontextmanager
async def celery_db_session(
    settings: Settings | None = None,
) -> AsyncGenerator[AsyncSession]:
    factory = get_worker_session_factory(settings)
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
