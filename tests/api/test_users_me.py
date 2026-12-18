"""User profile routes."""

import pytest
from httpx import AsyncClient
from tests.helpers.auth import auth_headers, register_and_login

pytestmark = pytest.mark.asyncio


async def test_users_me_patch_and_activity(client: AsyncClient) -> None:
    token, _ = await register_and_login(client)
    me = await client.get("/api/v1/users/me", headers=auth_headers(token))
    assert me.status_code == 200
    patched = await client.patch(
        "/api/v1/users/me",
        headers=auth_headers(token),
        json={"display_name": "Updated Name"},
    )
    assert patched.status_code == 200
    assert patched.json()["data"]["display_name"] == "Updated Name"
    activity = await client.get("/api/v1/users/me/activity", headers=auth_headers(token))
    assert activity.status_code == 200
    assert len(activity.json()["data"]) >= 1
