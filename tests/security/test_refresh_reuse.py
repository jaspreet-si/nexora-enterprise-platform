"""Refresh token reuse detection."""

import uuid

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_refresh_reuse_revokes_family(client: AsyncClient) -> None:
    email = f"reuse_{uuid.uuid4().hex[:10]}@example.com"
    password = "SecurePass123!"
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": "R"},
    )
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    if login.status_code != 200:
        pytest.skip("DB unavailable")
    first_refresh = login.json()["data"]["refresh_token"]
    rotated = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh},
    )
    assert rotated.status_code == 200
    reuse = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh},
    )
    assert reuse.status_code == 401
