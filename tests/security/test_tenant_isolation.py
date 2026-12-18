"""Basic tenant isolation checks."""

import pytest
from httpx import AsyncClient
from tests.helpers.auth import auth_headers, register_and_login

pytestmark = pytest.mark.asyncio


async def test_cannot_read_other_org_project(client: AsyncClient) -> None:
    token_a, _ = await register_and_login(client)
    token_b, _ = await register_and_login(client)
    org_a = await client.post(
        "/api/v1/organizations",
        headers=auth_headers(token_a),
        json={"name": "Org A"},
    )
    assert org_a.status_code == 201
    org_b = await client.post(
        "/api/v1/organizations",
        headers=auth_headers(token_b),
        json={"name": "Org B"},
    )
    assert org_b.status_code == 201
    org_b_id = org_b.json()["data"]["id"]
    project = await client.post(
        "/api/v1/projects",
        headers=auth_headers(token_b, org_b_id),
        json={"key": "SEC", "name": "Secret"},
    )
    assert project.status_code == 201
    project_id = project.json()["data"]["id"]
    leak = await client.get(
        f"/api/v1/projects/{project_id}",
        headers=auth_headers(token_a, org_b_id),
    )
    assert leak.status_code == 403


async def test_projects_require_org_header(client: AsyncClient) -> None:
    token, _ = await register_and_login(client)
    resp = await client.get("/api/v1/projects", headers=auth_headers(token))
    assert resp.status_code == 422
