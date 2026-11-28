.PHONY: run test lint

run:
	uv run uvicorn main:app --host 0.0.0.0 --port 8080

test:
	uv run --locked python -m pytest

lint:
	uv run --locked ruff check .
