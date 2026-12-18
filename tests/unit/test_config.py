"""Unit tests for application settings."""

from app.core.config import Settings


def test_cors_origin_list_parses_comma_separated() -> None:
    settings = Settings(
        cors_origins="http://a.test, http://b.test",
        jwt_access_secret="x" * 32,
    )
    assert settings.cors_origin_list == ["http://a.test", "http://b.test"]


def test_database_url_normalizes_to_asyncpg() -> None:
    settings = Settings(
        database_url="postgresql://nexora:nexora@localhost:5432/nexora",
        jwt_access_secret="x" * 32,
    )
    assert str(settings.database_url).startswith("postgresql+asyncpg://")
