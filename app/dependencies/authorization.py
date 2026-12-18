"""Authorization dependencies."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError
from app.dependencies.auth import get_current_user
from app.dependencies.database import get_db_session
from app.modules.auth.application.service import CurrentUser
from app.modules.authorization.application.service import AuthorizationService


async def get_authorization_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthorizationService:
    return AuthorizationService(session)


async def get_organization_id_header(
    x_organization_id: Annotated[str | None, Header(alias="X-Organization-Id")] = None,
) -> UUID:
    if not x_organization_id:
        from app.core.exceptions import ValidationError

        raise ValidationError("X-Organization-Id header is required")
    try:
        return UUID(x_organization_id)
    except ValueError as exc:
        from app.core.exceptions import ValidationError

        raise ValidationError("Invalid X-Organization-Id") from exc


async def require_org_membership(
    organization_id: UUID,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    authz: Annotated[AuthorizationService, Depends(get_authorization_service)],
) -> UUID:
    membership = await authz.get_membership(user.id, organization_id)
    if membership is None:
        raise ForbiddenError("Not a member of this organization")
    return organization_id


async def require_header_org_membership(
    organization_id: Annotated[UUID, Depends(get_organization_id_header)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    authz: Annotated[AuthorizationService, Depends(get_authorization_service)],
) -> UUID:
    return await require_org_membership(organization_id, user, authz)


def require_org_permission(permission_key: str) -> Any:
    async def _check(
        organization_id: UUID,
        user: Annotated[CurrentUser, Depends(get_current_user)],
        authz: Annotated[AuthorizationService, Depends(get_authorization_service)],
    ) -> UUID:
        membership = await authz.get_membership(user.id, organization_id)
        if membership is None:
            raise ForbiddenError("Not a member of this organization")
        if not await authz.user_has_permission(user.id, organization_id, permission_key):
            raise ForbiddenError(f"Missing permission: {permission_key}")
        return organization_id

    return Depends(_check)


def require_permission(permission_key: str) -> Any:
    """Alias for path-scoped organization permission checks."""
    return require_org_permission(permission_key)


def require_header_permission(permission_key: str) -> Any:
    async def _check(
        organization_id: Annotated[UUID, Depends(require_header_org_membership)],
        user: Annotated[CurrentUser, Depends(get_current_user)],
        authz: Annotated[AuthorizationService, Depends(get_authorization_service)],
    ) -> UUID:
        if not await authz.user_has_permission(user.id, organization_id, permission_key):
            raise ForbiddenError(f"Missing permission: {permission_key}")
        return organization_id

    return Depends(_check)
