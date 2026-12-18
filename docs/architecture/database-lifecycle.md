# Database engine, connection pool, and session lifecycle

Nexora uses **SQLAlchemy 2.0 async** with **asyncpg** and **PostgreSQL**. This document defines how database resources are created, used, and destroyed — especially under multiple Uvicorn workers and Celery processes.

## Concepts

| Concept | What it is | Lifecycle |
| --- | --- | --- |
| **Engine** | Factory for connections; holds the **pool** configuration | One per **process** (worker); created at app startup; `dispose()` on shutdown |
| **Connection pool** | Bounded set of open DB connections reused across requests | Lives with the engine; checks out/checks in connections |
| **Connection** | Single TCP connection to PostgreSQL | Checked out from pool for the duration of a transaction or statement scope |
| **Session (`AsyncSession`)** | ORM unit of work mapping; uses a connection during operations | **One per HTTP request** (or per Celery task); always closed after use |
| **Transaction** | `BEGIN` … `COMMIT`/`ROLLBACK` boundary | Nested under session via `async with session.begin():` or explicit commit |

### Mental model

```mermaid
flowchart TB
    subgraph process [One Uvicorn worker process]
        ENG[AsyncEngine singleton]
        POOL[QueuePool]
        ENG --> POOL
        REQ1[Request 1 AsyncSession]
        REQ2[Request 2 AsyncSession]
        REQ1 -->|checkout| POOL
        REQ2 -->|checkout| POOL
    end
    PG[(PostgreSQL)]
    POOL --> PG
```

**Not** allowed: one global `AsyncSession` shared by all requests in the process.

## Engine configuration (planned)

Environment variables (see `.env.example`):

| Variable | Typical default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | — | `postgresql+asyncpg://...` |
| `DB_POOL_SIZE` | 5 | Steady pool size |
| `DB_MAX_OVERFLOW` | 10 | Extra connections under burst |
| `DB_POOL_TIMEOUT` | 30 | Seconds to wait for a connection |
| `DB_POOL_RECYCLE` | 1800 | Recycle connections (RDS idle timeout) |
| `DB_POOL_PRE_PING` | true | Detect stale connections |

Central module: `app/infrastructure/database/engine.py` (Phase 2).

```python
# Illustrative — implementation in Phase 2
def create_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=settings.db_pool_pre_ping,
        echo=settings.db_echo,
    )
```

### FastAPI lifespan

```python
# Illustrative pattern
@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_engine(settings)
    app.state.engine = engine
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    yield
    await engine.dispose()
```

Each Uvicorn **worker process** runs its own lifespan → its own engine and pool.

## Session factory and request scope

Module: `app/infrastructure/database/session.py`.

```python
# Illustrative dependency
async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with factory() as session:
        try:
            yield session
        finally:
            await session.close()
```

Rules:

1. **Never** share one session across concurrent tasks (`asyncio.gather` on same session).
2. **Never** store session on a global or class attribute mutated per request.
3. On exception before commit, session rolls back (explicit or `session.begin()` context).
4. Read-only endpoints may use `session.execute()` without transaction or use explicit `begin()` for consistency.

## Unit of Work pattern

Module: `app/infrastructure/database/uow.py`.

**Problem:** Use cases need atomic commits and outbox inserts in the same transaction.

**Implementation sketch:**

```python
class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __aenter__(self) -> Self:
        self.session = self._session_factory()
        self._transaction = await self.session.begin()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if exc_type:
            await self._transaction.rollback()
        else:
            await self._transaction.commit()
        await self.session.close()
```

Use cases receive `UnitOfWork` or repositories bound to the active session from a single entry point per request handler.

### RLS hook (Phase 4)

When enabled, UoW executes:

```sql
SET LOCAL app.current_organization_id = :organization_id
```

before business SQL in tenant-scoped use cases.

## Celery workers

Celery tasks run in **separate processes** from the API.

| Rule | Reason |
| --- | --- |
| Create a new `AsyncSession` per task | Isolation and transaction boundaries |
| Do not pass API session into tasks | Process boundary; session is invalid |
| Use same engine factory pattern or sync engine for tasks | Document chosen approach in Phase 2 |

**Async in Celery:** wrap async repository calls with a dedicated event loop per task invocation (or use `asgiref`/small runner utility). Document in [DEVELOPMENT_GUIDE.md](../../DEVELOPMENT_GUIDE.md).

## Connection failure handling

- **Pool timeout:** Map to HTTP 503 with problem+json `code=db_unavailable`; log pool metrics.
- **Pre-ping failure:** Connection discarded; pool opens replacement; single retry at repository layer optional.
- **Startup:** `/health/ready` fails if `SELECT 1` cannot run.

## Monitoring pool utilization

Prometheus metrics (Phase 4):

- `db_pool_checked_out`
- `db_pool_overflow`
- `db_pool_checkout_seconds`
- `db_query_duration_seconds` (via OTEL SQLAlchemy instrumentation)

Alerts when checked-out connections approach `pool_size + max_overflow` sustained.

## Pool sizing worked example

Assume:

- 4 Uvicorn workers
- `pool_size=5`, `max_overflow=10` → max 15 connections per worker
- Worst case API: `4 × 15 = 60` connections
- 4 Celery workers with concurrency 4, smaller pool `pool_size=2`, `max_overflow=3` → `4 × 5 = 20`
- Total ~80 connections → RDS parameter `max_connections` should exceed 100 with headroom

Tune down pool sizes before adding workers.

## Anti-patterns

| Anti-pattern | Why harmful |
| --- | --- |
| New engine per request | Destroys pooling; exhausts PostgreSQL |
| Global `AsyncSession` | Race conditions; broken transactions |
| Long-running request holding connection | Pool starvation; set query timeouts |
| Passing session to background thread/task | Undefined behavior |

## Testing implications

Integration tests use testcontainers Postgres with a **single engine per test session** or per test via fixtures; still close sessions per test case. See [TESTING.md](../../TESTING.md).

## Related ADRs and docs

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [DATABASE_DESIGN.md](../../DATABASE_DESIGN.md)
- [PERFORMANCE.md](../../PERFORMANCE.md)