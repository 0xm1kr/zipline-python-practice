.PHONY: help run test lint migrate-up migrate-down docker-up docker-down install

help:
	@echo "Targets:"
	@echo "  install      - Install dependencies in a virtualenv"
	@echo "  run          - Run API locally (requires Postgres)"
	@echo "  test         - Run unit tests"
	@echo "  lint         - Run ruff check (if installed)"
	@echo "  migrate-up   - Apply database migrations"
	@echo "  migrate-down - Roll back last migration"
	@echo "  docker-up    - Start Postgres, migrate, and API via Docker"
	@echo "  docker-down  - Stop Docker services"

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt
	.venv/bin/pip install pytest httpx

run:
	uvicorn app.main:create_app --factory --host 0.0.0.0 --port $${PORT:-8080} --reload

test:
	pytest tests/ -q

lint:
	@command -v ruff >/dev/null 2>&1 && ruff check app tests || echo "ruff not installed, skipping"

migrate-up:
	goose -dir migrations postgres "$${DATABASE_URL:-postgres://delivery:delivery@localhost:5432/deliveries?sslmode=disable}" up

migrate-down:
	goose -dir migrations postgres "$${DATABASE_URL:-postgres://delivery:delivery@localhost:5432/deliveries?sslmode=disable}" down

docker-up:
	docker compose up --build

docker-down:
	docker compose down
