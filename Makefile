.PHONY: help install lint format type-check test run clean

help:
	@echo "MetaDevDroid - Available commands:"
	@echo "  make install       - Install dependencies with Poetry"
	@echo "  make lint          - Run linting with ruff"
	@echo "  make format        - Format code with black and ruff"
	@echo "  make type-check    - Run type checking with mypy"
	@echo "  make test          - Run tests with pytest"
	@echo "  make test-cov      - Run tests with coverage report"
	@echo "  make run           - Run the FastAPI server"
	@echo "  make clean         - Clean up temporary files"
	@echo "  make pre-commit    - Run pre-commit checks"

install:
	poetry install

lint:
	poetry run ruff check src tests

format:
	poetry run black src tests
	poetry run ruff check --fix src tests

type-check:
	poetry run mypy src

test:
	poetry run pytest

test-cov:
	poetry run pytest --cov=src/metadevdroid --cov-report=html

run:
	poetry run uvicorn metadevdroid.api.app:create_app --factory --host 0.0.0.0 --port 8000 --reload

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name ".coverage" -delete

pre-commit:
	poetry run pre-commit run --all-files
