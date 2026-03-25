.PHONY: install lint typecheck test run-api

install:
	uv sync --all-extras

lint:
	uv run ruff check src tests
	uv run ruff format --check src tests

typecheck:
	uv run pyright

test:
	uv run pytest tests/ -v

run-api:
	uv run uvicorn pdf_rag.api:app --reload --port 8000
