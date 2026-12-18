"""Billing and subscription service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import ForbiddenError, NotFoundError
from app.infrastructure.billing.stripe_adapter import StripeAdapter
from app.infrastructure.database.models.billing import (
    BillingEventModel,
    PlanModel,
    SubscriptionModel,
)
from app.modules.authorization.application.service import AuthorizationService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class BillingService:
    def __init__(self, session: AsyncSession, stripe: StripeAdapter) -> None:
        self._session = session
        self._stripe = stripe
        self._authz = AuthorizationService(session)

    async def list_plans(self) -> list[PlanModel]:
        rows = await self._session.scalars(select(PlanModel))
        return list(rows.all())

    async def get_subscription(self, org_id: uuid.UUID) -> SubscriptionModel:
        sub = await self._session.scalar(
            select(SubscriptionModel).where(SubscriptionModel.organization_id == org_id)
        )
        if sub is None:
            raise NotFoundError("Subscription not found")
        return sub

    async def get_subscription_for_user(
        self, user_id: uuid.UUID, org_id: uuid.UUID
    ) -> SubscriptionModel:
        if not await self._authz.user_has_permission(user_id, org_id, "billing.read"):
            raise ForbiddenError()
        return await self.get_subscription(org_id)

    async def handle_stripe_webhook(
        self, payload: bytes, signature: str | None, body: dict[str, Any]
    ) -> BillingEventModel:
        if not self._stripe.verify_webhook_signature(payload, signature):
            raise ForbiddenError("Invalid Stripe signature")
        event_id, event_type, _data = self._stripe.parse_event(body)
        existing = await self._session.scalar(
            select(BillingEventModel).where(BillingEventModel.stripe_event_id == event_id)
        )
        if existing is not None:
            return existing
        event = BillingEventModel(
            stripe_event_id=event_id or f"stub-{uuid.uuid4()}",
            event_type=event_type or "unknown",
            payload=body,
            processed_at=datetime.now(UTC),
        )
        self._session.add(event)
        await self._session.commit()
        await self._session.refresh(event)
        return event
