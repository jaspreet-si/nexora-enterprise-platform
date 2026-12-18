# ADR 0008: Celery with Redis broker

## Status

Accepted

## Context

Nexora needs asynchronous email, notifications, outbox relay, report generation, and scheduled cleanup. Options include Celery, ARQ, Dramatiq, or managed queues (SQS).

## Decision

Use **Celery** with **Redis** as:

- Message broker
- Result backend (short-lived task results)
- Beat scheduler for periodic tasks

Separate worker deployments from API. Queues: `default`, `email`, `billing`, `low_priority`.

Task design:

- Idempotent handlers
- Retry with exponential backoff and max retries
- Hard time limits
- Structured logging with `correlation_id` propagated from outbox payload

## Consequences

### Positive

- Mature ecosystem, well-understood ops patterns.
- Redis already required for cache and rate limits.

### Negative

- Celery is sync-first; async SQLAlchemy requires per-task event loop wrapper.
- Redis broker is less durable than SQS — mitigated by outbox at-least-once and idempotent consumers. Future: SQS broker adapter if needed.

## References

- [DEPLOYMENT.md](../../DEPLOYMENT.md)
- [docs/diagrams/background-jobs.mmd](../diagrams/background-jobs.mmd)