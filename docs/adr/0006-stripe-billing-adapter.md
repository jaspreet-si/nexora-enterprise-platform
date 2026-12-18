# ADR 0006: Stripe as first billing adapter

## Status

Accepted

## Context

Organizations need subscription plans, self-service billing, and reliable payment state. Multiple providers exist; coupling domain logic to Stripe types would hinder future adapters.

## Decision

- Implement **`PaymentGatewayPort`** / **`BillingPort`** in application layer.
- **Stripe** is the first adapter: Checkout, Customer Portal, Customers, Subscriptions, signed webhooks.
- Store `stripe_customer_id`, `stripe_subscription_id`, `stripe_price_id` on plan/org tables.
- Webhook processing: verify `Stripe-Signature`, idempotent insert into `billing_events` by `stripe_event_id`, then update `organization_subscriptions`.
- Plan **limits** enforced in application services from mirrored subscription + plan JSON.

## Consequences

### Positive

- Industry-standard billing UX quickly.
- Clear seam for Paddle/Adyen later.

### Negative

- Stripe-specific fields in schema (acceptable with adapter boundary).
- Webhook ordering and retries require careful idempotency tests.

## References

- [API_DOCUMENTATION.md](../../API_DOCUMENTATION.md) billing section
- [DATABASE_DESIGN.md](../../DATABASE_DESIGN.md)