# AGENTS.md — perf-dashboard

Full-stack LLM / ACG performance benchmark dashboard (**Vue 3 + TypeScript + ECharts** frontend, **FastAPI + PyMongo Async** backend, **MongoDB `perf_db`** data source).

## Quick Commands

### Backend (`backend/`, managed by `uv`)
- Sync dependencies: `cd backend; uv sync`
- Run dev server: `cd backend; uv run uvicorn app.main:app --reload --port 8000`
- Lint & format check: `cd backend; uv run ruff check .`
- Run tests: `cd backend; uv run pytest -v`

### Frontend (`frontend/`, managed by `pnpm`)
- Install dependencies: `cd frontend; pnpm install`
- Run dev server: `cd frontend; pnpm dev`
- Typecheck: `cd frontend; pnpm typecheck`
- Production build: `cd frontend; pnpm build`

## Architecture & Boundaries

- **Monorepo Layout**:
  - `backend/` — Read-only analytics REST API over MongoDB `perf_latency` and its 4 views.
  - `frontend/` — Feature-sliced Vue 3 SPA (`src/features/explorer`, `src/features/compare`).
  - `docs/` — Architecture notes and MongoDB schema documentation.
- **API Contract**: FastAPI Pydantic v2 schemas in `backend/app/schemas/` are the canonical contract. Mirror changes in `frontend/src/types/perf.ts`.
- **Database Safety**: All dashboard queries are **read-only**. Never mutate, drop, or rewrite `perf_latency` documents unless explicitly requested.
- **Sub-project Rules**: Read `backend/AGENTS.md` when editing Python code and `frontend/AGENTS.md` when editing Vue/TS code.

## Documentation Map

- `docs/architecture.md` — System data flow, API endpoints, and SLO calculation rules.
- `docs/mongo-schema.md` — Exact `perf_latency` schema, 4 MongoDB views, and existing indexes.
