"""Organization API smoke tests."""

import pytest
from httpx import AsyncClient
from tests.helpers.auth import auth_headers, register_and_login

pytestmark = pytest.mark.asyncio


async def test_create_org_and_list_members(client: AsyncClient) -> None:
    token, _ = await register_and_login(client)
    create = await client.post(
        "/api/v1/organizations",
        headers=auth_headers(token),
        json={"name": "Acme Corp"},
    )
    assert create.status_code == 201
    org_id = create.json()["data"]["id"]
    members = await client.get(
        f"/api/v1/organizations/{org_id}/members",
        headers=auth_headers(token),
    )
    assert members.status_code == 200
    assert len(members.json()["data"]) >= 1
