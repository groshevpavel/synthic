.PHONY: install test lint format clean docker-test docker-up docker-down

install:
	uv sync --all-extras --group dev

test:
	uv run --all-extras --group dev pytest -v

lint:
	uv run --group dev ruff check src tests
	uv run --all-groups --all-extras mypy src/synthic

format:
	uv run --group dev ruff format src tests
	uv run --group dev ruff check --fix src tests

clean:
	rm -rf .pytest_cache .coverage htmlcov dist build *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

docker-test:
	docker-compose up --build test

docker-up:
	docker-compose up -d postgres

docker-down:
	docker-compose down -v
