.PHONY: help install dev test lint format typecheck db-up db-down db-reset db-migrate run run-dry export clean

# Default target
help:
	@echo "Available commands:"
	@echo "  make install     - Install production dependencies"
	@echo "  make dev         - Install dev dependencies"
	@echo "  make test        - Run tests"
	@echo "  make lint        - Run linter"
	@echo "  make format      - Format code"
	@echo "  make typecheck   - Run type checker"
	@echo "  make db-up       - Start PostgreSQL container"
	@echo "  make db-down     - Stop PostgreSQL container"
	@echo "  make db-reset    - Drop and recreate database"
	@echo "  make db-migrate  - Run database migrations"
	@echo "  make run         - Run the pipeline"
	@echo "  make run-dry     - Run pipeline in dry-run mode"
	@echo "  make export      - Export extractions to CSV"

# =============================================================================
# Python Environment
# =============================================================================

install:
	uv sync --no-dev

dev:
	uv sync

# =============================================================================
# Database Management
# =============================================================================

DB_NAME := finstat
DB_USER := finstat
DB_PASS := finstat
DB_HOST := localhost
DB_PORT := 5432

db-up:
	@echo "Starting PostgreSQL..."
	@docker compose up -d postgres
	@echo "Waiting for PostgreSQL to be ready..."
	@until docker compose exec -T postgres pg_isready -U $(DB_USER) > /dev/null 2>&1; do \
		sleep 1; \
	done
	@echo "PostgreSQL is ready!"

db-down:
	@echo "Stopping PostgreSQL..."
	@docker compose down

db-reset: db-up
	@echo "Dropping database $(DB_NAME)..."
	@PGPASSWORD=$(DB_PASS) dropdb -h $(DB_HOST) -p $(DB_PORT) -U $(DB_USER) --if-exists $(DB_NAME) || true
	@echo "Creating database $(DB_NAME)..."
	@PGPASSWORD=$(DB_PASS) createdb -h $(DB_HOST) -p $(DB_PORT) -U $(DB_USER) $(DB_NAME)
	@echo "Running migrations..."
	@uv run alembic upgrade head
	@echo "Database reset complete!"

db-migrate:
	uv run alembic upgrade head

db-revision:
	@if [ -z "$(msg)" ]; then \
		echo "Usage: make db-revision msg='your migration message'"; \
		exit 1; \
	fi
	uv run alembic revision --autogenerate -m "$(msg)"

db-shell:
	PGPASSWORD=$(DB_PASS) psql -h $(DB_HOST) -p $(DB_PORT) -U $(DB_USER) $(DB_NAME)

# =============================================================================
# Code Quality
# =============================================================================

test:
	uv run pytest tests/ -v

test-cov:
	uv run pytest tests/ -v --cov=src/finstat --cov-report=term-missing --cov-report=html

lint:
	uv run ruff check src/ tests/

format:
	uv run ruff format src/ tests/
	uv run ruff check --fix src/ tests/

typecheck:
	uv run mypy src/

check: lint typecheck test
	@echo "All checks passed!"

# =============================================================================
# Running the Application
# =============================================================================

run:
	uv run finstat run

run-dry:
	uv run finstat run --dry-run

run-source:
	@if [ -z "$(source)" ]; then \
		echo "Usage: make run-source source=strategy_financial"; \
		exit 1; \
	fi
	uv run finstat run --source $(source)

export:
	uv run finstat export --schema sec_8k --format csv

status:
	uv run finstat status

# =============================================================================
# Cleanup
# =============================================================================

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
