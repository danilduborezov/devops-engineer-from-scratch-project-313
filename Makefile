.PHONY: run test lint

run:
	uv run --frozen uvicorn main:app --host 0.0.0.0 --port "$${PORT:-8080}"

test:
	uv run --locked python -m pytest

lint:
	uv run --locked ruff check .
