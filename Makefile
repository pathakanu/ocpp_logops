.PHONY: infra migrate backend collector test lint clean

# ── Infrastructure ────────────────────────────────────────────────────────────
infra:
	docker compose up -d postgres redis
	@echo "Waiting for postgres..."
	@until docker compose exec postgres pg_isready -U urjza -d urjza_ops; do sleep 1; done
	@echo "Postgres ready."

# ── Migrations ────────────────────────────────────────────────────────────────
migrate:
	DATABASE_URL=$(shell grep DATABASE_URL .env | cut -d= -f2-) alembic upgrade head

migrate-down:
	DATABASE_URL=$(shell grep DATABASE_URL .env | cut -d= -f2-) alembic downgrade -1

migrate-generate:
	DATABASE_URL=$(shell grep DATABASE_URL .env | cut -d= -f2-) alembic revision --autogenerate -m "$(msg)"

# ── Run services locally ──────────────────────────────────────────────────────
backend:
	uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

collector-stdin:
	@echo "Pipe your CSMS stdout to this:"
	@echo "  ./cs 2>&1 | COLLECTOR_MODE=stdin python -m collector.main"

# ── Tests ─────────────────────────────────────────────────────────────────────
test:
	pytest collector/tests/ -v

test-parser:
	pytest collector/tests/test_parser.py -v --tb=short

# ── Lint ──────────────────────────────────────────────────────────────────────
lint:
	ruff check collector/ backend/
	mypy collector/parser.py --ignore-missing-imports

# ── Dev setup ─────────────────────────────────────────────────────────────────
install:
	pip install -r collector/requirements.txt
	pip install -r backend/requirements.txt
	pip install pytest ruff mypy

env:
	cp .env.example .env
	@echo ".env created — fill in API keys before running"

# ── Full stack via Docker ─────────────────────────────────────────────────────
up:
	docker compose up -d

down:
	docker compose down

clean:
	docker compose down -v
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
