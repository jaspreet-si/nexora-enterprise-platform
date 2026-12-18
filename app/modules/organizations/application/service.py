"""Organization, membership, and invitation service."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.core.tokens import generate_opaque_token, hash_token
from app.infrastructure.database.models.billing import SubscriptionModel
from app.infrastructure.database.models.organization import (
    OrganizationInvitationModel,
    OrganizationMembershipModel,
    OrganizationModel,
)
from app.infrastructure.database.models.workspace import (
    WorkflowModel,
    WorkflowStateModel,
    WorkflowTransitionModel,
)
from app.modules.audit.application.service import AuditService
from app.modules.authorization.application.service import AuthorizationService
from app.modules.rbac.constants import FREE_PLAN_ID, ORG_OWNER_ROLE_ID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:80] or "org"


class OrganizationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit = AuditService(session)
        self._authz = AuthorizationService(session)

    async def create_organization(
        self, owner_user_id: uuid.UUID, name: str, slug: str | None = None
    ) -> OrganizationModel:
        base_slug = slug or _slugify(name)
        candidate = base_slug
        suffix = 0
        while await self._session.scalar(
            select(OrganizationModel.id).where(OrganizationModel.slug == candidate)
        ):
            suffix += 1
            candidate = f"{base_slug}-{suffix}"
        org = OrganizationModel(name=name, slug=candidate, owner_user_id=owner_user_id)
        self._session.add(org)
        await self._session.flush()
        membership = OrganizationMembershipModel(
            organization_id=org.id, user_id=owner_user_id, status="active"
        )
        self._session.add(membership)
        await self._session.flush()
        await self._authz.assign_role_to_membership(membership.id, ORG_OWNER_ROLE_ID)
        wf = WorkflowModel(organization_id=org.id, name="Default", is_default=True)
        self._session.add(wf)
        await self._session.flush()
        todo = WorkflowStateModel(
            workflow_id=wf.id, key="todo", label="To Do", position=0, is_terminal=False
        )
        done = WorkflowStateModel(
            workflow_id=wf.id, key="done", label="Done", position=1, is_terminal=True
        )
        self._session.add_all([todo, done])
        await self._session.flush()
        self._session.add(
            WorkflowTransitionModel(
                workflow_id=wf.id, from_state_id=todo.id, to_state_id=done.id, name="Complete"
            )
        )
        self._session.add(
            SubscriptionModel(organization_id=org.id, plan_id=FREE_PLAN_ID, status="active")
        )
        await self._audit.record(
            action="organization.created",
            resource_type="organization",
            resource_id=str(org.id),
            organization_id=org.id,
            actor_user_id=owner_user_id,
        )
        await self._session.commit()
        await self._session.refresh(org)
        return org

    async def get_organization(self, organization_id: uuid.UUID) -> OrganizationModel:
        org = await self._session.get(OrganizationModel, organization_id)
        if org is None:
            raise NotFoundError("Organization not found")
        return org

    async def update_organization(
        self,
        actor_id: uuid.UUID,
        organization_id: uuid.UUID,
        *,
        name: str | None = None,
    ) -> OrganizationModel:
        if not await self._authz.user_has_permission(actor_id, organization_id, "org.write"):
            raise ForbiddenError()
        org = await self.get_organization(organization_id)
        if name is not None:
            org.name = name
        await self._session.commit()
        await self._session.refresh(org)
        return org

    async def delete_organization(self, actor_id: uuid.UUID, organization_id: uuid.UUID) -> None:
        if not await self._authz.user_has_permission(actor_id, organization_id, "org.delete"):
            raise ForbiddenError()
        org = await self.get_organization(organization_id)
        await self._session.delete(org)
        await self._session.commit()

    async def list_members(self, organization_id: uuid.UUID) -> list[OrganizationMembershipModel]:
        rows = await self._session.scalars(
            select(OrganizationMembershipModel).where(
                OrganizationMembershipModel.organization_id == organization_id,
                OrganizationMembershipModel.status == "active",
            )
        )
        return list(rows.all())

    async def create_invitation(
        self,
        actor_id: uuid.UUID,
        organization_id: uuid.UUID,
        email: str,
    ) -> tuple[OrganizationInvitationModel, str]:
        if not await self._authz.user_has_permission(actor_id, organization_id, "org.invite"):
            raise ForbiddenError()
        token = generate_opaque_token()
        invite = OrganizationInvitationModel(
            organization_id=organization_id,
            email=email.lower(),
            invited_by_user_id=actor_id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + timedelta(days=7),
        )
        self._session.add(invite)
        await self._session.commit()
        await self._session.refresh(invite)
        return invite, token

    async def accept_invitation(self, user_id: uuid.UUID, user_email: str, token: str) -> uuid.UUID:
        token_hash = hash_token(token)
        invite = await self._session.scalar(
            select(OrganizationInvitationModel).where(
                OrganizationInvitationModel.token_hash == token_hash,
                OrganizationInvitationModel.accepted_at.is_(None),
            )
        )
        if invite is None or invite.expires_at < datetime.now(UTC):
            raise ValidationError("Invalid or expired invitation")
        if invite.email != user_email.lower():
            raise ForbiddenError("Invitation email mismatch")
        existing = await self._authz.get_membership(user_id, invite.organization_id)
        if existing is None:
            membership = OrganizationMembershipModel(
                organization_id=invite.organization_id, user_id=user_id, status="active"
            )
            self._session.add(membership)
            await self._session.flush()
            from app.modules.rbac.constants import TEAM_MEMBER_ROLE_ID

            await self._authz.assign_role_to_membership(membership.id, TEAM_MEMBER_ROLE_ID)
        invite.accepted_at = datetime.now(UTC)
        await self._session.commit()
        return invite.organization_id

    @staticmethod
    def serialize_org(org: OrganizationModel) -> dict[str, object]:
        return {
            "id": str(org.id),
            "name": org.name,
            "slug": org.slug,
            "owner_user_id": str(org.owner_user_id),
            "created_at": org.created_at.isoformat(),
            "updated_at": org.updated_at.isoformat(),
        }
