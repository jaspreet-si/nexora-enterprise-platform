"""Permission checks against RBAC tables."""

from __future__ import annotations

import uuid

from app.infrastructure.database.models.organization import OrganizationMembershipModel
from app.infrastructure.database.models.rbac import (
    MembershipRoleModel,
    PermissionModel,
    RoleModel,
    RolePermissionModel,
)
from app.modules.rbac.constants import ORG_OWNER_ROLE_ID, SUPER_ADMIN_ROLE_ID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class AuthorizationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_membership(
        self, user_id: uuid.UUID, organization_id: uuid.UUID
    ) -> OrganizationMembershipModel | None:
        membership = await self._session.scalar(
            select(OrganizationMembershipModel).where(
                OrganizationMembershipModel.user_id == user_id,
                OrganizationMembershipModel.organization_id == organization_id,
                OrganizationMembershipModel.status == "active",
            )
        )
        return membership

    async def user_has_permission(
        self,
        user_id: uuid.UUID,
        organization_id: uuid.UUID,
        permission_key: str,
    ) -> bool:
        if await self._has_super_admin(user_id):
            return True
        membership = await self.get_membership(user_id, organization_id)
        if membership is None:
            return False
        if await self._membership_has_role(membership.id, ORG_OWNER_ROLE_ID):
            return True
        stmt = (
            select(PermissionModel.id)
            .join(RolePermissionModel, RolePermissionModel.permission_id == PermissionModel.id)
            .join(MembershipRoleModel, MembershipRoleModel.role_id == RolePermissionModel.role_id)
            .where(
                MembershipRoleModel.membership_id == membership.id,
                PermissionModel.key == permission_key,
            )
            .limit(1)
        )
        return (await self._session.scalar(stmt)) is not None

    async def _has_super_admin(self, user_id: uuid.UUID) -> bool:
        stmt = (
            select(MembershipRoleModel.id)
            .join(
                OrganizationMembershipModel,
                OrganizationMembershipModel.id == MembershipRoleModel.membership_id,
            )
            .where(
                OrganizationMembershipModel.user_id == user_id,
                MembershipRoleModel.role_id == SUPER_ADMIN_ROLE_ID,
            )
            .limit(1)
        )
        return (await self._session.scalar(stmt)) is not None

    async def _membership_has_role(self, membership_id: uuid.UUID, role_id: uuid.UUID) -> bool:
        stmt = select(MembershipRoleModel.id).where(
            MembershipRoleModel.membership_id == membership_id,
            MembershipRoleModel.role_id == role_id,
        )
        return (await self._session.scalar(stmt)) is not None

    async def assign_role_to_membership(self, membership_id: uuid.UUID, role_id: uuid.UUID) -> None:
        existing = await self._session.scalar(
            select(MembershipRoleModel).where(
                MembershipRoleModel.membership_id == membership_id,
                MembershipRoleModel.role_id == role_id,
            )
        )
        if existing is None:
            self._session.add(MembershipRoleModel(membership_id=membership_id, role_id=role_id))

    async def get_role_by_name(self, name: str) -> RoleModel | None:
        role = await self._session.scalar(
            select(RoleModel).where(RoleModel.name == name, RoleModel.organization_id.is_(None))
        )
        return role
