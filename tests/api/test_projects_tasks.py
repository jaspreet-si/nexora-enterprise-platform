"""Projects and tasks smoke tests."""

import pytest
from httpx import AsyncClient
from tests.helpers.auth import auth_headers, register_and_login

pytestmark = pytest.mark.asyncio


async def test_project_task_crud(client: AsyncClient) -> None:
    token, _ = await register_and_login(client)
    org = await client.post(
        "/api/v1/organizations",
        headers=auth_headers(token),
        json={"name": "Project Org"},
    )
    assert org.status_code == 201
    org_id = org.json()["data"]["id"]
    headers = auth_headers(token, org_id)
    project = await client.post(
        "/api/v1/projects",
        headers=headers,
        json={"key": "PRJ", "name": "Main"},
    )
    assert project.status_code == 201
    project_id = project.json()["data"]["id"]
    task = await client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"project_id": project_id, "title": "First task"},
    )
    assert task.status_code == 201
    listed = await client.get(
        "/api/v1/tasks",
        headers=headers,
        params={"project_id": project_id},
    )
    assert listed.status_code == 200
    assert len(listed.json()["data"]) == 1
