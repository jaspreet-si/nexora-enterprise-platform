"""Project routes (org via X-Organization-Id)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from app.api.schemas.envelope import ok
from app.dependencies.auth import get_current_user
from app.dependencies.authorization import require_header_org_membership
from app.dependencies.database import get_db_session
from app.infrastructure.database.models.workspace import ProjectModel
from app.modules.auth.application.service import CurrentUser
from app.modules.workspace.application.service import WorkspaceService
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    key: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    team_id: UUID | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    status: str | None = None


async def get_workspace_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WorkspaceService:
    return WorkspaceService(session)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreate,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    project = await workspace.create_project(
        user.id,
        org_id,
        key=body.key,
        name=body.name,
        description=body.description,
        team_id=body.team_id,
    )
    return ok(_serialize_project(project))


@router.get("")
async def list_projects(
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    projects = await workspace.list_projects(org_id)
    return ok([_serialize_project(p) for p in projects])


@router.get("/{project_id}")
async def get_project(
    project_id: UUID,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    project = await workspace.get_project(project_id, org_id)
    return ok(_serialize_project(project))


@router.patch("/{project_id}")
async def update_project(
    project_id: UUID,
    body: ProjectUpdate,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    project = await workspace.update_project(
        user.id,
        org_id,
        project_id,
        name=body.name,
        description=body.description,
        status=body.status,
    )
    return ok(_serialize_project(project))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> Response:
    await workspace.delete_project(user.id, org_id, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _serialize_project(project: ProjectModel) -> dict[str, object]:
    return {
        "id": str(project.id),
        "organization_id": str(project.organization_id),
        "key": project.key,
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "team_id": str(project.team_id) if project.team_id else None,
        "workflow_id": str(project.workflow_id) if project.workflow_id else None,
    }
