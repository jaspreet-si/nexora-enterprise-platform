# ADR 0001: Modular monolith over microservices

## Status

Accepted

## Context

Nexora has many business modules (auth, orgs, projects, tasks, billing, etc.) and must scale to thousands of users across organizations. We need clear boundaries without operational overhead that exceeds team size and deployment maturity.

Microservices would split deployables by domain but introduce distributed transactions, network latency, and complex local development for early phases.

## Decision

Build Nexora as a **single deployable modular monolith**:

- One API process fleet (horizontally scaled).
- Business modules isolated by packages and dependency rules.
- Clean Architecture layers inside each module.
- Async work offloaded to Celery workers (same codebase, different process).

Extract services later only with measured boundaries (e.g. billing webhook processor) if scale or team structure demands it.

## Consequences

### Positive

- Simpler transactions and tenant consistency within PostgreSQL.
- One migration stream, one integration test stack.
- Faster feature delivery in Phases 2–3.

### Negative

- All modules scale together unless workers are split by queue.
- Requires discipline to enforce module boundaries via reviews and import linting.

## References

- [ARCHITECTURE.md](../../ARCHITECTURE.md)