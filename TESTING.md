# Testing strategy

Nexora uses **pytest** with layered tests: unit, integration, API, security, concurrency, and performance. Phase 1 defines strategy; suites are implemented alongside modules (Phase 2+).

## Goals

- Prevent regressions in **tenant isolation**, **auth**, and **RBAC**.
- Keep **domain** and **application** layers fast and mostly I/O-free in unit tests.
- Use **real PostgreSQL and Redis** (testcontainers) for integration tests where practical.
- Measure meaningful coverage on business logic, not boilerplate routers.

## Test layout (planned)

```
tests/
  unit/
  integration/
  api/
  security/
  concurrency/
  performance/
  factories/
  conftest.py
```

## Tooling

| Tool | Purpose |
| --- | --- |
| pytest | Test runner |
| pytest-asyncio | Async tests (`asyncio_mode=auto`) |
| httpx | `AsyncClient` against FastAPI app |
| factory_boy | Object factories |
| testcontainers | Postgres + Redis containers |
| coverage.py | Coverage reports |
| Locust or k6 | Load tests (`tests/performance/`) |

## Pyramid

```mermaid
flowchart TB
  unit[Unit_tests_many]
  integ[Integration_tests]
  api[API_tests]
  sec[Security_tests]
  unit --> integ --> api
  api --> sec
```

## Unit tests

**Scope:** `domain/`, `application/` (use cases with mocked ports).

**Examples:**

- Workflow transition guards reject invalid state changes.
- Password policy validation.
- Refresh token reuse policy (pure logic).
- Permission resolution given roles and bindings.
- Plan limit enforcement given `limits` JSON.

**Rules:**

- No database; use fakes for repositories.
- Fast (&lt; 1s entire unit suite target).

## Integration tests

**Scope:** `infrastructure/` repositories, Unit of Work, outbox insert + poll.

**Infrastructure:**

- pytest fixture starts Postgres (testcontainers) once per session.
- Alembic upgrade head before tests.
- Transaction rollback per test or truncated tables.

**Examples:**

- `OrganizationRepository.create` enforces unique slug.
- `TaskRepository.list` filters by `organization_id`.
- Outbox message not visible to relay until commit.
- Session + refresh token rotation in DB.

## API tests

**Scope:** Full HTTP stack with test app, real DB, mocked external services (Stripe, email).

**Patterns:**

```python
# Illustrative
async def test_create_task_returns_201(client, auth_headers, org_headers):
    response = await client.post(
        f"/api/v1/projects/{project_id}/tasks",
        json={"title": "Test"},
        headers={**auth_headers, **org_headers},
    )
    assert response.status_code == 201
```

**Coverage:**

- Happy paths per resource.
- Validation 422.
- 401 without token.
- 403 without permission.
- Pagination shapes (offset and cursor).

## Security tests

Dedicated `tests/security/`. **Mandatory in CI.**

### Tenant isolation catalog

| Test | Assertion |
| --- | --- |
| `test_cross_org_project_read_forbidden` | User in org A + header B → 403 |
| `test_cross_org_task_update_forbidden` | Valid user, wrong org, task uuid from other org → 403/404 |
| `test_missing_org_header_on_tenant_route` | 400/422 with clear problem type |
| `test_non_member_org_header` | 403 |
| `test_cache_isolation` | Toggle org header; data does not leak (integration + Redis) |

### Authentication

| Test | Assertion |
| --- | --- |
| `test_refresh_rotates_token` | Old refresh invalid after use |
| `test_refresh_reuse_revokes_family` | Replayed old refresh kills session |
| `test_logout_invalidates_session` | Refresh fails after logout |
| `test_rate_limit_login` | 429 after threshold |

### Authorization / IDOR

| Test | Assertion |
| --- | --- |
| `test_viewer_cannot_delete_project` | 403 |
| `test_member_cannot_manage_billing` | 403 |
| `test_admin_routes_require_super_admin` | 403 for org admin |

### Webhooks

| Test | Assertion |
| --- | --- |
| `test_stripe_webhook_invalid_signature` | 400 |
| `test_stripe_webhook_duplicate_event_id` | Idempotent 200 |

Cross-reference [SECURITY.md](SECURITY.md).

## Concurrency tests

`tests/concurrency/` using `asyncio.gather`:

- Parallel task creates with same idempotency key → one resource.
- Parallel invitation accept → single membership.
- Optimistic conflict on concurrent PATCH (409 if version implemented).

## Performance tests

`tests/performance/` (not run on every PR by default):

- Locust/k6 scenarios: login, list tasks, create task.
- Monitor p95 latency and pool checkout under load.
- Document baselines in [PERFORMANCE.md](PERFORMANCE.md).

## Factories

Factory Boy factories per aggregate (`UserFactory`, `OrganizationFactory`, …) with traits (`admin`, `verified`).

## Fixtures (conftest)

- `app` — FastAPI test application.
- `db_session` — integration session.
- `client` — httpx AsyncClient.
- `authenticated_user` — user + tokens + org membership.

## Coverage targets

| Package | Target |
| --- | --- |
| `app/**/domain` | ≥ 90% |
| `app/**/application` | ≥ 85% |
| `app/**/infrastructure` | ≥ 70% |
| `app/api` | ≥ 60% (thin) |

**Overall:** ≥ 80% on combined domain + application. Do not pad coverage with trivial asserts.

## CI pipeline (Phase 4)

GitHub Actions jobs:

1. Ruff lint
2. Mypy
3. `pytest tests/unit tests/integration tests/api tests/security --cov`
4. pip-audit / bandit
5. Optional: performance job on main nightly

## Running locally (Phase 2+)

Documented in [DEVELOPMENT_GUIDE.md](DEVELOPMENT_GUIDE.md):

```bash
make test
make test-integration
make test-security
```

## Test data hygiene

- No production credentials or data.
- Random emails per test run.
- Containers destroyed after CI job.

## Traceability

Name tests with requirement ids where useful: `test_refresh_rotates_token_AUTH_04`.