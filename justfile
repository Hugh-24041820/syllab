set shell := ["bash", "-lc"]

setup:
    uv sync --python 3.11 --extra dev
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

sync agent="unknown" task="manual":
    uv run python scripts/log_run.py --agent {{agent}} --task "{{task}}" -- pytest -q

start agent="unknown" task="manual":
    uv run python scripts/agent_gate.py start --agent {{agent}} --task "{{task}}"

end agent="unknown":
    uv run python scripts/agent_gate.py end --agent {{agent}}

status:
    uv run python scripts/agent_gate.py status

serve:
    uv run python -m http.server 8000 --directory docs
