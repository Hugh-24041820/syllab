set shell := ["bash", "-lc"]

setup:
    uv sync --python 3.11 --extra dev --extra import
    uv run pre-commit install --hook-type pre-commit
    uv run pre-commit install --hook-type pre-push

lint:
    uv run ruff check .

fmt:
    uv run ruff format .

typecheck:
    uv run mypy

test:
    uv run pytest

check: lint test

verify:
    uv run python scripts/verify.py

serve:
    uv run python -m http.server 8000 --directory docs
