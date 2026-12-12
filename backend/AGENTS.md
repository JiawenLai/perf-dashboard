# Backend Agent Rules (`backend/`)

- Use Python 3.13 + `uv` for all dependency and test commands.
- Use `pymongo.AsyncMongoClient` managed in FastAPI `lifespan` (`app/core/database.py`).
- Keep layering strict:
  - `api/v1/endpoints/` handles HTTP parsing and dependency injection only.
  - `services/` implements SLO evaluation, series grouping, and comparison delta math.
  - `repositories/` builds MongoDB filters and executes async collection/view queries.
  - `schemas/` defines Pydantic v2 models with explicit types.
- Always map `scope` against an explicit allowlist of valid MongoDB collection/view names before querying.
- Run `uv run ruff check .` and `uv run pytest -v` before finishing backend changes.
