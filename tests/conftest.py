"""Shared pytest fixtures."""

import os
import subprocess
import sys
from collections.abc import Iterator

import pytest
from app.core.config import Settings, get_settings
from app.main import create_app
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

# Ensure test secrets meet validation rules before Settings() loads.
os.environ.setdefault(
    "JWT_ACCESS_SECRET",
    "test-jwt-secret-key-at-least-32-characters-long",
)
os.environ.setdefault("REDIS_URL", os.environ.get("REDIS_URL", "redis://localhost:6379/0"))

_DB_SESSION_ERROR: str | None = None


def _database_reachable(url: str) -> bool:
    try:
        import asyncio

        async def _ping() -> None:
            engine = create_async_engine(url)
            try:
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
            finally:
                await engine.dispose()

        asyncio.run(_ping())
        return True
    except Exception:
        return False


def _migrate(url: str) -> None:
    env = {**os.environ, "DATABASE_URL": url}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=os.path.dirname(os.path.dirname(__file__)),
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"alembic upgrade failed (exit {result.returncode}): {result.stderr or result.stdout}"
        )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get("NEXORA_DB_READY") == "1":
        return
    reason = _DB_SESSION_ERROR or (
        "PostgreSQL not available — run: make dev-db-up && "
        "export DATABASE_URL=postgresql+asyncpg://nexora:nexora@127.0.0.1:5433/nexora"
    )
    skip = pytest.mark.skip(reason=reason)
    prefixes = ("tests/api/", "tests/integration/", "tests/security/")
    for item in items:
        if item.nodeid.replace("\\", "/").startswith(prefixes):
            item.add_marker(skip)


@pytest.fixture(scope="session", autouse=True)
def _ensure_postgres() -> Iterator[None]:
    """Provision Postgres and apply migrations when possible."""
    global _DB_SESSION_ERROR
    get_settings.cache_clear()
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql+asyncpg://nexora:nexora@localhost:5432/nexora",
    )
    os.environ["NEXORA_DB_READY"] = "0"
    try:
        if _database_reachable(url):
            _migrate(url)
            os.environ["DATABASE_URL"] = url
            os.environ["NEXORA_DB_READY"] = "1"
        else:
            from testcontainers.postgres import PostgresContainer

            with PostgresContainer("postgres:16-alpine") as pg:
                url = pg.get_connection_url().replace("psycopg2", "asyncpg")
                if url.startswith("postgresql://"):
                    url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
                os.environ["DATABASE_URL"] = url
                _migrate(url)
                os.environ["NEXORA_DB_READY"] = "1"
                get_settings.cache_clear()
                yield
                get_settings.cache_clear()
                return
    except Exception as exc:
        _DB_SESSION_ERROR = str(exc)
        os.environ.setdefault("DATABASE_URL", url)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def test_settings() -> Settings:
    get_settings.cache_clear()
    return Settings(
        debug=True,
        environment="local",
        database_url=os.environ["DATABASE_URL"],
        redis_url=os.environ["REDIS_URL"],
        jwt_access_secret=os.environ["JWT_ACCESS_SECRET"],
    )


@pytest.fixture
async def app(test_settings: Settings):
    application = create_app(test_settings)
    async with LifespanManager(application):
        yield application


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
