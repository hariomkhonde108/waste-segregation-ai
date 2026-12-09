.PHONY: help dev-backend dev-frontend test lint build up down logs

help:
	@echo "Waste Segregation AI — available targets:"
	@echo "  make dev-backend   Run FastAPI backend locally with auto-reload"
	@echo "  make dev-frontend  Run Vite frontend dev server locally"
	@echo "  make test          Run fast backend/ML unit tests and frontend tests"
	@echo "  make lint          Run ruff linter and frontend TypeScript check"
	@echo "  make build         Build Docker images via docker compose"
	@echo "  make up            Start backend and frontend containers in detached mode"
	@echo "  make down          Stop and remove containers"
	@echo "  make logs          Follow container logs"

dev-backend:
	uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

test:
	pytest -m "not slow_model"
	cd frontend && npm test

lint:
	ruff check backend ml tests
	cd frontend && npm run typecheck

build:
	docker compose build

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f
