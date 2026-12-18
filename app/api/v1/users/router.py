"""User profile routes."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from app.api.schemas.envelope import ok
from app.dependencies.auth import get_current_user
from app.dependencies.authorization import (
    get_authorization_service,
    require_org_membership,
)
from app.dependencies.database import get_db_session
from app.modules.auth.application.service import CurrentUser
from app.modules.authorization.application.service import AuthorizationService
from app.modules.users.application.service import UserService
from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/users", tags=["users"])


class UpdateMeRequest(BaseModel):
    display_name: str | None = Field(default=None, max_length=200)
    avatar_url: str | None = None
    preferences: dict[str, Any] | None = None


class AdminUserPatch(BaseModel):
    display_name: str | None = None
    is_active: bool | None = None


async def get_user_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> UserService:
    return UserService(session)


@router.get("/me")
async def get_me(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> dict[str, Any]:
    row = await service.get_user(user.id)
    return ok(UserService.serialize(row))


@router.patch("/me")
async def patch_me(
    body: UpdateMeRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> dict[str, Any]:
    row = await service.update_me(
        user.id,
        display_name=body.display_name,
        avatar_url=body.avatar_url,
        preferences=body.preferences,
    )
    return ok(UserService.serialize(row))


@router.get("/me/activity")
async def my_activity(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> dict[str, Any]:
    rows = await service.list_activity(user.id)
    data = [
        {
            "id": str(r.id),
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": str(r.resource_id) if r.resource_id else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
    return ok(data)


@router.get("/{user_id}")
async def get_user(
    user_id: UUID,
    organization_id: Annotated[UUID, Query(description="Organization context for access check")],
    _: Annotated[UUID, Depends(require_org_membership)],
    current: Annotated[CurrentUser, Depends(get_current_user)],
    authz: Annotated[AuthorizationService, Depends(get_authorization_service)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> dict[str, Any]:
    from app.core.exceptions import ForbiddenError

    if (
        not await authz.user_has_permission(current.id, organization_id, "user.read")
        and current.id != user_id
    ):
        raise ForbiddenError()
    row = await service.get_user(user_id)
    return ok(UserService.serialize(row))


@router.patch("/{user_id}")
async def patch_user(
    user_id: UUID,
    body: AdminUserPatch,
    organization_id: Annotated[UUID, Query()],
    _: Annotated[UUID, Depends(require_org_membership)],
    current: Annotated[CurrentUser, Depends(get_current_user)],
    authz: Annotated[AuthorizationService, Depends(get_authorization_service)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> dict[str, Any]:
    row = await service.update_user_admin(
        current.id,
        user_id,
        organization_id,
        authz,
        display_name=body.display_name,
        is_active=body.is_active,
    )
    return ok(UserService.serialize(row))


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    organization_id: Annotated[UUID, Query()],
    _: Annotated[UUID, Depends(require_org_membership)],
    current: Annotated[CurrentUser, Depends(get_current_user)],
    authz: Annotated[AuthorizationService, Depends(get_authorization_service)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> Response:
    await service.delete_user(current.id, user_id, organization_id, authz)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
