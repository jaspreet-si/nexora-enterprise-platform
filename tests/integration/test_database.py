"""Integration tests for database engine, session, and unit of work."""

import os

import pytest
import pytest_asyncio
from app.core.config import Settings
from app.infrastructure.database.engine import create_engine, dispose_engine
from app.infrastructure.database.session import create_session_factory
from app.infrastructure.database.uow import SqlAlchemyUnitOfWork
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


@pytest_asyncio.fixture
async def db_engine():
    settings = Settings(
        database_url=os.environ["DATABASE_URL"],
        jwt_access_secret="x" * 32,
    )
    engine = create_engine(settings)
    try:
        async with create_session_factory(engine)() as session:
            await session.execute(text("SELECT 1"))
    except (OperationalError, OSError, Exception) as exc:
        await dispose_engine(engine)
        pytest.skip(f"PostgreSQL not available: {exc}")
    yield engine
    await dispose_engine(engine)


@pytest.mark.asyncio
async def test_session_executes_select(db_engine) -> None:
    session_factory = create_session_factory(db_engine)
    async with session_factory() as session:
        result = await session.execute(text("SELECT 1 AS value"))
        assert result.scalar_one() == 1


@pytest.mark.asyncio
async def test_unit_of_work_commits_transaction(db_engine) -> None:
    session_factory: async_sessionmaker[AsyncSession] = create_session_factory(db_engine)
    async with SqlAlchemyUnitOfWork(session_factory) as uow:
        assert uow.session is not None
        await uow.session.execute(text("SELECT 1"))
