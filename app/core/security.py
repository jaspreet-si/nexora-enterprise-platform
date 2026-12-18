"""Cryptographic helpers for passwords (Phase 2 foundation)."""

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import Settings

_hasher: PasswordHasher | None = None


def _get_hasher(settings: Settings) -> PasswordHasher:
    global _hasher
    if _hasher is None:
        _hasher = PasswordHasher(
            time_cost=settings.password_argon2_time_cost,
            memory_cost=settings.password_argon2_memory_cost,
            parallelism=settings.password_argon2_parallelism,
        )
    return _hasher


def hash_password(plain_password: str, settings: Settings) -> str:
    return _get_hasher(settings).hash(plain_password)


def verify_password(plain_password: str, password_hash: str, settings: Settings) -> bool:
    try:
        _get_hasher(settings).verify(password_hash, plain_password)
        return True
    except VerifyMismatchError:
        return False
