"""Billing routes."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from app.api.schemas.envelope import ok
from app.core.config import Settings
from app.dependencies.auth import get_current_user
from app.dependencies.authorization import require_org_permission
from app.dependencies.container import get_settings
from app.dependencies.database import get_db_session
from app.infrastructure.billing.stripe_adapter import StripeAdapter
from app.modules.auth.application.service import CurrentUser
from app.modules.billing.application.service import BillingService
from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/billing", tags=["billing"])


async def get_billing_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> BillingService:
    return BillingService(session, StripeAdapter(settings))


@router.get("/plans")
async def list_plans(
    service: Annotated[BillingService, Depends(get_billing_service)],
) -> dict[str, Any]:
    plans = await service.list_plans()
    data = [
        {
            "id": str(p.id),
            "code": p.code,
            "name": p.name,
            "amount_cents": p.amount_cents,
            "interval": p.interval,
        }
        for p in plans
    ]
    return ok(data)


@router.get("/organizations/{organization_id}/subscription")
async def get_subscription(
    organization_id: UUID,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    _: Annotated[UUID, require_org_permission("billing.read")],
    service: Annotated[BillingService, Depends(get_billing_service)],
) -> dict[str, Any]:
    sub = await service.get_subscription_for_user(user.id, organization_id)
    return ok(
        {
            "id": str(sub.id),
            "organization_id": str(sub.organization_id),
            "plan_id": str(sub.plan_id),
            "status": sub.status,
            "stripe_subscription_id": sub.stripe_subscription_id,
        }
    )


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    service: Annotated[BillingService, Depends(get_billing_service)],
    stripe_signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None,
) -> dict[str, Any]:
    import json

    payload = await request.body()
    body = json.loads(payload or b"{}")
    event = await service.handle_stripe_webhook(payload, stripe_signature, body)
    return ok({"event_id": event.stripe_event_id, "processed": event.processed_at is not None})
