"""Database session dependencies."""

from collections.abc import AsyncGenerator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.database.uow import SqlAlchemyUnitOfWork


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    return factory


async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession]:
    factory = get_session_factory(request)
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def get_unit_of_work(request: Request) -> AsyncGenerator[SqlAlchemyUnitOfWork]:
    factory = get_session_factory(request)
    async with SqlAlchemyUnitOfWork(factory) as uow:
        yield uow
