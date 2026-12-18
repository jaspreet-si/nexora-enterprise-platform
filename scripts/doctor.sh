#!/usr/bin/env bash
# Quick local dev checks (database URL, Redis, Docker).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

URL="${DATABASE_URL:-postgresql+asyncpg://nexora:nexora@localhost:5432/nexora}"
REDIS="${REDIS_URL:-redis://localhost:6379/0}"

echo "== Nexora doctor =="
echo "DATABASE_URL=${URL}"
echo "REDIS_URL=${REDIS}"
echo ""

if command -v docker >/dev/null 2>&1; then
  if docker compose version >/dev/null 2>&1; then
    echo "[ok]  docker compose (plugin) available"
  else
    echo "[!!]  docker installed but 'docker compose' missing — use: make dev-db-up"
    echo "      Or: sudo apt install docker-compose-v2"
  fi
  if docker info >/dev/null 2>&1; then
    echo "[ok]  docker daemon (user)"
  elif sudo docker info >/dev/null 2>&1; then
    echo "[ok]  docker daemon (sudo)"
  else
    echo "[!!]  cannot access docker daemon (add user to group or use setup-local-postgres.sql)"
  fi
else
  echo "[!!]  docker not installed"
fi

if ss -tln 2>/dev/null | grep -q ':5432'; then
  echo "[info] something listens on 5432 (often system PostgreSQL — wrong password for nexora is common)"
fi

echo ""
echo "== Database ping =="
uv run python - <<PY
import asyncio, os, sys
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

url = os.environ.get("DATABASE_URL", "$URL")

async def main() -> None:
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        print("[ok]  database connection")
    except Exception as e:
        print(f"[fail] database: {type(e).__name__}: {e}")
        print("       Try: make dev-db-up")
        print("       Then: export DATABASE_URL=postgresql+asyncpg://nexora:nexora@127.0.0.1:5433/nexora")
        print("       Or: sudo -u postgres psql -f scripts/setup-local-postgres.sql")
        sys.exit(1)
    finally:
        await engine.dispose()

asyncio.run(main())
PY

echo ""
echo "== Redis ping =="
uv run python - <<'PY'
import os, sys
try:
    import redis
    r = redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
    r.ping()
    print("[ok]  redis")
except Exception as e:
    print(f"[!!]  redis: {e}")
PY

echo ""
echo "Doctor finished."