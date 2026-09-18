.PHONY: install test lint format clean docker-test docker-up docker-down

install:
	pip install -e ".[postgres,dev]"

test:
	pytest -v --cov=synthic --cov-report=term-missing

lint:
	ruff check src tests
	mypy src

format:
	ruff format src tests
	ruff check --fix src tests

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
