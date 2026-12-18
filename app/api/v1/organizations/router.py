"""Organization routes."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from app.api.schemas.envelope import ok
from app.dependencies.auth import get_current_user
from app.dependencies.authorization import require_org_permission
from app.dependencies.database import get_db_session
from app.modules.auth.application.service import CurrentUser
from app.modules.organizations.application.service import OrganizationService
from app.modules.workspace.application.service import WorkspaceService
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/organizations", tags=["organizations"])


class CreateOrganizationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=80)


class UpdateOrganizationRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)


class InviteRequest(BaseModel):
    email: EmailStr


class AcceptInviteRequest(BaseModel):
    token: str


class TeamCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None


async def get_org_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OrganizationService:
    return OrganizationService(session)


async def get_workspace_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WorkspaceService:
    return WorkspaceService(session)


@router.post("/invitations/accept")
async def accept_invitation(
    body: AcceptInviteRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[OrganizationService, Depends(get_org_service)],
) -> dict[str, Any]:
    org_id = await service.accept_invitation(user.id, user.email, body.token)
    return ok({"organization_id": str(org_id)})


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_organization(
    body: CreateOrganizationRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[OrganizationService, Depends(get_org_service)],
) -> dict[str, Any]:
    org = await service.create_organization(user.id, body.name, body.slug)
    return ok(OrganizationService.serialize_org(org))


@router.get("/{organization_id}")
async def get_organization(
    organization_id: UUID,
    _: Annotated[UUID, require_org_permission("org.read")],
    service: Annotated[OrganizationService, Depends(get_org_service)],
) -> dict[str, Any]:
    org = await service.get_organization(organization_id)
    return ok(OrganizationService.serialize_org(org))


@router.patch("/{organization_id}")
async def update_organization(
    organization_id: UUID,
    body: UpdateOrganizationRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    _: Annotated[UUID, require_org_permission("org.write")],
    service: Annotated[OrganizationService, Depends(get_org_service)],
) -> dict[str, Any]:
    org = await service.update_organization(user.id, organization_id, name=body.name)
    return ok(OrganizationService.serialize_org(org))


@router.delete("/{organization_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_organization(
    organization_id: UUID,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    _: Annotated[UUID, require_org_permission("org.delete")],
    service: Annotated[OrganizationService, Depends(get_org_service)],
) -> Response:
    await service.delete_organization(user.id, organization_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{organization_id}/members")
async def list_members(
    organization_id: UUID,
    _: Annotated[UUID, require_org_permission("org.read")],
    service: Annotated[OrganizationService, Depends(get_org_service)],
) -> dict[str, Any]:
    members = await service.list_members(organization_id)
    data = [
        {
            "id": str(m.id),
            "user_id": str(m.user_id),
            "status": m.status,
            "created_at": m.created_at.isoformat(),
        }
        for m in members
    ]
    return ok(data)


@router.post("/{organization_id}/invitations", status_code=status.HTTP_201_CREATED)
async def create_invitation(
    organization_id: UUID,
    body: InviteRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    _: Annotated[UUID, require_org_permission("org.invite")],
    service: Annotated[OrganizationService, Depends(get_org_service)],
) -> dict[str, Any]:
    invite, token = await service.create_invitation(user.id, organization_id, body.email)
    return ok(
        {
            "id": str(invite.id),
            "email": invite.email,
            "expires_at": invite.expires_at.isoformat(),
            "token": token,
        }
    )


@router.get("/{organization_id}/teams")
async def list_teams(
    organization_id: UUID,
    _: Annotated[UUID, require_org_permission("team.read")],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    teams = await workspace.list_teams(organization_id)
    data = [{"id": str(t.id), "name": t.name, "description": t.description} for t in teams]
    return ok(data)


@router.post("/{organization_id}/teams", status_code=status.HTTP_201_CREATED)
async def create_team(
    organization_id: UUID,
    body: TeamCreateRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    _: Annotated[UUID, require_org_permission("team.write")],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    team = await workspace.create_team(user.id, organization_id, body.name, body.description)
    return ok({"id": str(team.id), "name": team.name, "description": team.description})


@router.get("/{organization_id}/workflows")
async def list_workflows(
    organization_id: UUID,
    _: Annotated[UUID, require_org_permission("project.read")],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    wfs = await workspace.list_workflows(organization_id)
    data = [{"id": str(w.id), "name": w.name, "is_default": w.is_default} for w in wfs]
    return ok(data)


@router.get("/{organization_id}/workflows/{workflow_id}")
async def get_workflow(
    organization_id: UUID,
    workflow_id: UUID,
    _: Annotated[UUID, require_org_permission("project.read")],
    workspace: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    detail = await workspace.workflow_detail(organization_id, workflow_id)
    return ok(detail)
