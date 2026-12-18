.PHONY: install run mcp test lint eval usage docker

install:
	uv sync

run:
	uv run python -m proofline

mcp:
	uv run python -m proofline.mcp_server.server

test:
	uv run pytest -q

lint:
	uv run ruff check proofline tests evals && uv run mypy proofline

eval:
	uv run python -m evals.run

usage:
	uv run python -c "from proofline.config import get_settings as g; from proofline.storage.repo import Repo; import json; print(json.dumps(Repo(g().db_path).usage_stats(), indent=2))"

docker:
	docker compose up --build
