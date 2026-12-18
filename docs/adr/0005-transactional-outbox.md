# ADR 0005: Transactional outbox for async side effects

## Status

Accepted

## Context

Use cases must persist business data and trigger side effects (email, notifications, Stripe reconciliation). Publishing directly to Celery/Redis after `commit` risks:

- Message published but transaction rolled back (inconsistent).
- Transaction committed but publish fails (lost event).

PostgreSQL and Redis do not share a single ACID transaction.

## Decision

Implement the **transactional outbox** pattern:

1. In the same DB transaction as business writes, insert into `outbox_messages`.
2. Commit once.
3. Celery beat task polls unpublished rows and dispatches handlers.
4. Mark `published_at` after successful handoff to broker (or process inline in worker with idempotent handlers).

Handlers must be **idempotent** (delivery at-least-once).

## Consequences

### Positive

- Events are never lost once the business transaction commits.
- Clear audit trail of pending work.

### Negative

- Slight latency before side effects run (poll interval).
- Requires outbox cleanup and monitoring of stuck rows.

## References

- [docs/diagrams/background-jobs.mmd](../diagrams/background-jobs.mmd)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)