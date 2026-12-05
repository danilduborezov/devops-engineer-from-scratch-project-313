.PHONY: build run dev frontend test lint

build:
	uv sync --project backend --frozen
	npm ci
	mkdir -p public
	cp -R node_modules/@hexlet/project-devops-deploy-crud-frontend/dist/. public/

run:
	uv run --project backend --frozen uvicorn backend.main:app --host 0.0.0.0 --port "$${PORT:-8080}"

dev:
	npx --no-install concurrently --kill-others --names api,ui "$(MAKE) run" "$(MAKE) frontend"

frontend:
	npx --no-install start-hexlet-devops-deploy-crud-frontend

test:
	uv run --project backend --locked python -m pytest backend/tests

lint:
	uv run --project backend --locked ruff check backend
