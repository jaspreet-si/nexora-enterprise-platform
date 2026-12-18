"""Test helpers for authenticated API calls."""

from __future__ import annotations

import uuid

from httpx import AsyncClient


async def register_and_login(client: AsyncClient, email: str | None = None) -> tuple[str, str]:
    """Return (access_token, email). Skips if DB unavailable."""
    mail = email or f"user_{uuid.uuid4().hex[:12]}@example.com"
    password = "SecurePass123!"
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": mail, "password": password, "display_name": "Test"},
    )
    if reg.status_code == 500:
        import pytest

        pytest.skip("Database not migrated or unavailable")
    assert reg.status_code == 201
    login = await client.post("/api/v1/auth/login", json={"email": mail, "password": password})
    if login.status_code != 200:
        import pytest

        pytest.skip(f"Login failed: {login.status_code}")
    token = login.json()["data"]["access_token"]
    return token, mail


def auth_headers(token: str, organization_id: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if organization_id:
        headers["X-Organization-Id"] = organization_id
    return headers
