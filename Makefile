.PHONY: install install-dev lint format typecheck test test-integration migrate run \
	compose-up compose-down dev-db-up dev-db-down doctor

UV ?= uv

install:
	$(UV) sync

install-dev:
	$(UV) sync --extra dev
	$(UV) run pre-commit install || true

lint:
	$(UV) run ruff check app tests migrations
	$(UV) run ruff format --check app tests migrations

format:
	$(UV) run ruff format app tests migrations

typecheck:
	$(UV) run mypy app

test:
	$(UV) run pytest tests/unit tests/api -q

test-integration:
	$(UV) run pytest tests/integration -q

test-all:
	$(UV) run pytest tests -q

migrate:
	$(UV) run alembic upgrade head

run:
	$(UV) run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Prefer dev-db when the Compose plugin is missing (common on docker.io-only installs).
COMPOSE := $(shell docker compose version >/dev/null 2>&1 && echo "docker compose" || echo "")

compose-up:
	@if [ -n "$(COMPOSE)" ]; then \
		$(COMPOSE) up -d postgres redis mailpit; \
	else \
		echo "docker compose not available; starting Postgres via scripts/dev-db.sh"; \
		bash scripts/dev-db.sh up; \
	fi

compose-down:
	@if [ -n "$(COMPOSE)" ]; then \
		$(COMPOSE) down; \
	else \
		bash scripts/dev-db.sh down; \
	fi

dev-db-up:
	bash scripts/dev-db.sh up

dev-db-down:
	bash scripts/dev-db.sh down

doctor:
	bash scripts/doctor.sh