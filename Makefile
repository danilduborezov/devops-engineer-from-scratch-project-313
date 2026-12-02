.PHONY: build run dev frontend test lint

build:
	uv sync --frozen
	npm ci
	mkdir -p public
	cp -R node_modules/@hexlet/project-devops-deploy-crud-frontend/dist/. public/

run:
	uv run --frozen uvicorn main:app --host 0.0.0.0 --port "$${PORT:-8080}"

dev:
	npx --no-install concurrently --kill-others --names api,ui "$(MAKE) run" "$(MAKE) frontend"

frontend:
	npx --no-install start-hexlet-devops-deploy-crud-frontend

test:
	uv run --locked python -m pytest

lint:
	uv run --locked ruff check .
