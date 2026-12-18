#!/usr/bin/env bash
# Start Nexora dev Postgres without Docker Compose (plugin often missing on Ubuntu docker.io).
# Uses host port 5433 so we do not clash with a system PostgreSQL on 5432.
set -euo pipefail

CONTAINER_NAME="${NEXORA_DEV_PG_CONTAINER:-nexora-dev-postgres}"
IMAGE="${NEXORA_DEV_PG_IMAGE:-postgres:16-alpine}"
HOST_PORT="${NEXORA_DEV_PG_PORT:-5433}"
DB_USER="${NEXORA_DEV_PG_USER:-nexora}"
DB_PASSWORD="${NEXORA_DEV_PG_PASSWORD:-nexora}"
DB_NAME="${NEXORA_DEV_PG_DB:-nexora}"

docker_cmd() {
  if docker info >/dev/null 2>&1; then
    docker "$@"
    return
  fi
  if sudo docker info >/dev/null 2>&1; then
    sudo docker "$@"
    return
  fi
  cat >&2 <<'EOF'
Cannot talk to the Docker daemon.

Fix one of:
  1. sudo usermod -aG docker "$USER"   # then log out and back in
  2. Install Compose: sudo apt install docker-compose-v2
  3. Use system Postgres instead: sudo -u postgres psql -f scripts/setup-local-postgres.sql
EOF
  exit 1
}

cmd="${1:-}"

case "$cmd" in
  up)
    if docker_cmd ps -a --format '{{.Names}}' | grep -qx "$CONTAINER_NAME"; then
      docker_cmd start "$CONTAINER_NAME" >/dev/null
      echo "Started existing container $CONTAINER_NAME"
    else
      docker_cmd run -d \
        --name "$CONTAINER_NAME" \
        -e "POSTGRES_USER=$DB_USER" \
        -e "POSTGRES_PASSWORD=$DB_PASSWORD" \
        -e "POSTGRES_DB=$DB_NAME" \
        -p "${HOST_PORT}:5432" \
        "$IMAGE" >/dev/null
      echo "Created $CONTAINER_NAME on 127.0.0.1:${HOST_PORT}"
    fi
    echo ""
    echo "Export before migrate / pytest:"
    echo "  export DATABASE_URL=postgresql+asyncpg://${DB_USER}:${DB_PASSWORD}@127.0.0.1:${HOST_PORT}/${DB_NAME}"
    ;;
  down)
    docker_cmd rm -f "$CONTAINER_NAME" 2>/dev/null || true
    echo "Removed $CONTAINER_NAME (if it existed)."
    ;;
  status)
    docker_cmd ps -a --filter "name=^${CONTAINER_NAME}$" --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
    ;;
  *)
    echo "Usage: $0 {up|down|status}" >&2
    exit 2
    ;;
esac