"""Billing stub webhook."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_stripe_webhook_stub_signature(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/billing/webhooks/stripe",
        headers={"Stripe-Signature": "stub-valid"},
        json={"id": "evt_test", "type": "customer.subscription.updated"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["processed"] is True
