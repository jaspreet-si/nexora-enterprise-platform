<<<<<<< HEAD
# nexora-enterprise-platform
=======
# Nexora Enterprise Platform

Multi-tenant enterprise workflow and management SaaS backend — organizations, teams, projects, tasks, workflows, billing, and audit.

**Status:** Phase 2 foundation implemented (runnable API shell). Phase 3 adds business modules.

### Quick start (local)

```bash
uv sync --python 3.13 --extra dev
cp .env.example .env
docker compose up -d postgres redis mailpit
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Requires [uv](https://docs.astral.sh/uv/). It creates `.venv` and installs dependencies; use `uv run …` or `source .venv/bin/activate` for bare commands.

Health: `GET http://localhost:8000/api/v1/health/live`

## Stack (planned)

| Layer | Technology |
| --- | --- |
| API | Python 3.13, FastAPI, Pydantic v2 |
| Data | PostgreSQL, SQLAlchemy 2 async, Alembic |
| Cache / queue | Redis, Celery |
| Auth | JWT, OAuth2, Argon2id, server-side sessions |
| Billing | Stripe (adapter pattern) |
| Observability | Structured logs, OpenTelemetry, Prometheus, Grafana, Sentry |

## Architecture highlights

- **Modular monolith** with Clean Architecture layers per business module
- **Tenant context** via `X-Organization-Id` header with membership verification
- **Permission-based RBAC** enforced on every sensitive operation
- **Transactional outbox** for reliable async processing
- **One async DB engine per worker**; request-scoped sessions (no global session singleton)

```mermaid
flowchart LR
  Client --> API[FastAPI]
  API --> PG[(PostgreSQL)]
  API --> Redis[(Redis)]
  Workers[Celery] --> PG
  Workers --> Redis
```

## Documentation

| Document | Description |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System design, patterns, SOLID |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Functional and non-functional requirements |
| [DATABASE_DESIGN.md](DATABASE_DESIGN.md) | Schema and indexing |
| [API_DOCUMENTATION.md](API_DOCUMENTATION.md) | REST API v1 contract |
| [SECURITY.md](SECURITY.md) | Threat model and controls |
| [TESTING.md](TESTING.md) | Test strategy |
| [DEPLOYMENT.md](DEPLOYMENT.md) | AWS reference deployment |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Implementation phases |
| [docs/adr/](docs/adr/) | Architecture decision records |

Diagrams: [docs/diagrams/](docs/diagrams/).

## Quick links

- [Development guide](DEVELOPMENT_GUIDE.md) (local setup — Phase 2)
- [Contributing](CONTRIBUTING.md)
- [Performance SLOs](PERFORMANCE.md)

## Decisions locked in Phase 1

- Tenant resolution: **`X-Organization-Id`** ([ADR 0002](docs/adr/0002-tenant-context-header.md))
- First payment provider: **Stripe** ([ADR 0006](docs/adr/0006-stripe-billing-adapter.md))
- OAuth IdPs (initial): Google and Microsoft

## License

TBD.
>>>>>>> master
