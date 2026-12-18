"""Unit tests for password hashing."""

from app.core.config import Settings
from app.core.security import hash_password, verify_password


def test_password_hash_and_verify() -> None:
    settings = Settings(jwt_access_secret="x" * 32)
    digest = hash_password("correct-horse-battery-staple", settings)
    assert digest.startswith("$argon2")
    assert verify_password("correct-horse-battery-staple", digest, settings)
    assert not verify_password("wrong-password", digest, settings)
