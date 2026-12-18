"""Task routes."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from app.api.schemas.envelope import ok
from app.dependencies.auth import get_current_user
from app.dependencies.authorization import require_header_org_membership
from app.dependencies.database import get_db_session
from app.infrastructure.database.models.workspace import TaskModel
from app.modules.auth.application.service import CurrentUser
from app.modules.workspace.application.service import WorkspaceService
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/tasks", tags=["tasks"])


class TaskCreate(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1, max_length=500)
    description: str | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    workflow_state_id: UUID | None = None


async def get_workspace_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WorkspaceService:
    return WorkspaceService(session)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_task(
    body: TaskCreate,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    task = await workspace.create_task(
        user.id, org_id, body.project_id, title=body.title, description=body.description
    )
    return ok(_serialize_task(task))


@router.get("")
async def list_tasks(
    project_id: UUID,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    tasks = await workspace.list_tasks(org_id, project_id)
    return ok([_serialize_task(t) for t in tasks])


@router.get("/{task_id}")
async def get_task(
    task_id: UUID,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    task = await workspace.get_task(task_id, org_id)
    return ok(_serialize_task(task))


@router.patch("/{task_id}")
async def update_task(
    task_id: UUID,
    body: TaskUpdate,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    task = await workspace.update_task(
        user.id,
        org_id,
        task_id,
        title=body.title,
        description=body.description,
        workflow_state_id=body.workflow_state_id,
    )
    return ok(_serialize_task(task))


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: UUID,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> Response:
    await workspace.delete_task(user.id, org_id, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _serialize_task(task: TaskModel) -> dict[str, object]:
    return {
        "id": str(task.id),
        "project_id": str(task.project_id),
        "organization_id": str(task.organization_id),
        "title": task.title,
        "description": task.description,
        "workflow_state_id": str(task.workflow_state_id) if task.workflow_state_id else None,
        "priority": task.priority,
    }
