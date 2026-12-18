"""Unit of Work rollback behavior."""

import os

import pytest
from app.core.config import Settings
from app.core.exceptions import NexoraError
from app.infrastructure.database.engine import create_engine, dispose_engine
from app.infrastructure.database.session import create_session_factory
from app.infrastructure.database.uow import SqlAlchemyUnitOfWork
from sqlalchemy import text


@pytest.mark.asyncio
async def test_uow_rolls_back_on_exception() -> None:
    settings = Settings(
        database_url=os.environ.get(
            "DATABASE_URL", "postgresql+asyncpg://nexora:nexora@localhost:5432/nexora"
        ),
        jwt_access_secret="x" * 32,
    )
    engine = create_engine(settings)
    factory = create_session_factory(engine)
    try:
        with pytest.raises(NexoraError):
            async with SqlAlchemyUnitOfWork(factory) as uow:
                assert uow.session is not None
                await uow.session.execute(text("SELECT 1"))
                raise NexoraError("rollback test", code="test")
    finally:
        await dispose_engine(engine)
