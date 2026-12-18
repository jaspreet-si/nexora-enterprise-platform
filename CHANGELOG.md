# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once releases begin.

## [Unreleased]

### Added

- Enterprise modules (1–19):
  - Auth: register, verify, login, refresh (rotation + reuse detection), sessions, password flows
  - Users, organizations (invitations, members), RBAC seed and permission dependencies
  - Teams, projects, tasks, workflows; comments; notifications with SSE `/notifications/stream`
  - Billing plans, subscription read APIs, Stripe webhook idempotency (adapter stub for local)
  - Audit logging, Redis cache-aside, rate limiting, tenant middleware
  - Celery worker/beat, transactional outbox email, MinIO in compose
  - Prometheus metrics route, Bandit in CI, expanded pytest suites
  - Migrations `20250325_0002` (auth/outbox) and `20250325_0003` (enterprise schema + RBAC seed)
  - [docs/IMPLEMENTATION_AUDIT.md](docs/IMPLEMENTATION_AUDIT.md) post-implementation matrix

- Phase 2 foundation:
  - FastAPI application (`app/main.py`) with lifespan, CORS, security headers, request IDs
  - Pydantic Settings, structured logging, problem+json exception handlers
  - Async SQLAlchemy engine, session factory, Unit of Work
  - Redis connection pool
  - Health endpoints `/api/v1/health/live` and `/api/v1/health/ready`
  - Alembic with initial PostgreSQL extensions migration
  - Dockerfile, `docker-compose.yml`, Makefile, pre-commit, GitHub Actions CI
  - Pytest suite (unit, API, integration)

- Phase 1 architecture and documentation:
  - [ARCHITECTURE.md](ARCHITECTURE.md), [DATABASE_DESIGN.md](DATABASE_DESIGN.md), [SECURITY.md](SECURITY.md)
  - [API_DOCUMENTATION.md](API_DOCUMENTATION.md), [TESTING.md](TESTING.md), [DEPLOYMENT.md](DEPLOYMENT.md)
  - [PERFORMANCE.md](PERFORMANCE.md), [DEVELOPMENT_GUIDE.md](DEVELOPMENT_GUIDE.md), [CONTRIBUTING.md](CONTRIBUTING.md)
  - [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md), [docs/ROADMAP.md](docs/ROADMAP.md)
  - Architecture docs, Mermaid diagrams, ADRs 0001–0008
  - `.env.example` configuration catalog

### API

- Documented `/api/v1` contract (no running server yet).

## [0.0.0] — Phase 1

Documentation-only milestone. Implementation begins in Phase 2 after review.