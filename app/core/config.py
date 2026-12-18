"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "nexora"
    environment: Literal["local", "staging", "production"] = "local"
    debug: bool = False
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"

    host: str = "0.0.0.0"  # nosec B104
    port: int = 8000
    web_concurrency: int = 2

    database_url: str = Field(default="postgresql+asyncpg://nexora:nexora@localhost:5432/nexora")
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800
    db_pool_pre_ping: bool = True
    db_echo: bool = False

    redis_url: str = Field(default="redis://localhost:6379/0")
    redis_max_connections: int = 20
    redis_cache_enabled: bool = True

    cors_origins: str = "http://localhost:3000"

    jwt_algorithm: str = "HS256"
    jwt_access_secret: str = Field(
        default="change-me-in-production-use-long-random-string",
        min_length=32,
    )
    jwt_access_ttl_minutes: int = 15
    jwt_issuer: str = "nexora"
    strict_session_check: bool = False

    password_argon2_time_cost: int = 3
    password_argon2_memory_cost: int = 65536
    password_argon2_parallelism: int = 4
    account_lockout_threshold: int = 5
    account_lockout_minutes: int = 15
    ip_hash_salt: str = "change-me-local-only"

    refresh_token_ttl_days: int = 30
    refresh_cookie_name: str = "nexora_refresh"
    refresh_cookie_secure: bool = False
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    rate_limit_enabled: bool = True
    rate_limit_default_per_minute: int = 300
    rate_limit_login_per_minute: int = 10

    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@nexora.local"

    s3_endpoint_url: str = "http://localhost:9000"
    s3_bucket: str = "nexora-attachments"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"

    stripe_api_key: str = ""
    stripe_webhook_secret: str = ""

    metrics_enabled: bool = True

    @field_validator("database_url", mode="before")
    @classmethod
    def ensure_asyncpg_driver(cls, value: object) -> object:
        if isinstance(value, str) and value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.environment == "production":
            if self.jwt_access_secret.startswith("change-me"):
                msg = "JWT_ACCESS_SECRET must be set in production"
                raise ValueError(msg)
            if self.ip_hash_salt == "change-me-local-only":
                msg = "IP_HASH_SALT must be set in production"
                raise ValueError(msg)
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
