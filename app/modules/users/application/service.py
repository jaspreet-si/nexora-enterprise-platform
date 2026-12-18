"""User profile and activity service."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.exceptions import ForbiddenError, NotFoundError
from app.infrastructure.database.models.user import UserModel
from app.infrastructure.database.models.user_activity import UserActivityModel
from app.modules.audit.application.service import AuditService
from app.modules.authorization.application.service import AuthorizationService
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession


class UserService:
    def __init__(self, session: AsyncSession, audit: AuditService | None = None) -> None:
        self._session = session
        self._audit = audit or AuditService(session)

    async def get_user(self, user_id: uuid.UUID) -> UserModel:
        user = await self._session.get(UserModel, user_id)
        if user is None:
            raise NotFoundError("User not found")
        return user

    async def update_me(
        self,
        user_id: uuid.UUID,
        *,
        display_name: str | None = None,
        avatar_url: str | None = None,
        preferences: dict[str, Any] | None = None,
    ) -> UserModel:
        user = await self.get_user(user_id)
        if display_name is not None:
            user.display_name = display_name
        if avatar_url is not None:
            user.avatar_url = avatar_url
        if preferences is not None:
            user.preferences = preferences
        await self.record_activity(user_id, "user.profile.updated")
        await self._audit.record(
            action="user.profile.updated",
            resource_type="user",
            resource_id=str(user_id),
            actor_user_id=user_id,
        )
        await self._session.commit()
        await self._session.refresh(user)
        return user

    async def update_user_admin(
        self,
        actor_id: uuid.UUID,
        target_id: uuid.UUID,
        organization_id: uuid.UUID,
        authz: AuthorizationService,
        *,
        display_name: str | None = None,
        is_active: bool | None = None,
    ) -> UserModel:
        if not await authz.user_has_permission(actor_id, organization_id, "user.write"):
            raise ForbiddenError()
        if actor_id != target_id and not await authz.user_has_permission(
            actor_id, organization_id, "org.members.manage"
        ):
            raise ForbiddenError()
        user = await self.get_user(target_id)
        if display_name is not None:
            user.display_name = display_name
        if is_active is not None:
            user.is_active = is_active
        await self._session.commit()
        await self._session.refresh(user)
        return user

    async def delete_user(
        self,
        actor_id: uuid.UUID,
        target_id: uuid.UUID,
        organization_id: uuid.UUID,
        authz: AuthorizationService,
    ) -> None:
        if not await authz.user_has_permission(actor_id, organization_id, "user.write"):
            raise ForbiddenError()
        user = await self.get_user(target_id)
        user.is_active = False
        await self._audit.record(
            action="user.deactivated",
            resource_type="user",
            resource_id=str(target_id),
            organization_id=organization_id,
            actor_user_id=actor_id,
        )
        await self._session.commit()

    async def list_activity(self, user_id: uuid.UUID, limit: int = 50) -> list[UserActivityModel]:
        rows = await self._session.scalars(
            select(UserActivityModel)
            .where(UserActivityModel.user_id == user_id)
            .order_by(desc(UserActivityModel.created_at))
            .limit(limit)
        )
        return list(rows.all())

    async def record_activity(
        self,
        user_id: uuid.UUID,
        action: str,
        *,
        resource_type: str | None = None,
        resource_id: uuid.UUID | None = None,
        metadata: dict[str, Any] | None = None,
        ip_hash: str | None = None,
    ) -> None:
        self._session.add(
            UserActivityModel(
                user_id=user_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                metadata_=metadata,
                ip_hash=ip_hash,
            )
        )

    @staticmethod
    def serialize(user: UserModel) -> dict[str, object]:
        return {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "avatar_url": user.avatar_url,
            "email_verified": user.email_verified_at is not None,
            "is_active": user.is_active,
            "preferences": user.preferences or {},
            "created_at": user.created_at.isoformat(),
            "updated_at": user.updated_at.isoformat(),
        }
