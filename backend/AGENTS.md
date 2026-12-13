# 后端开发规范（`backend/`）

- 使用 Python 3.12+（当前开发环境为 3.13）和 `uv` 执行依赖管理、Lint 与测试命令。
- 通过 FastAPI `lifespan`（`app/core/database.py`）统一管理 `pymongo.AsyncMongoClient` 生命周期。
- 严格遵循分层职责：
  - `api/v1/endpoints/`：仅负责 HTTP 参数解析、校验与依赖注入。
  - `services/`：负责记录归一化、SLO 判定、Run/Series 分组、对比差值与 Verdict 计算。
  - `repositories/`：负责构建 MongoDB 查询条件、执行异步查询以及基线标记更新。
  - `schemas/`：定义强类型 Pydantic v2 模型（前后端权威契约）。
- 所有涉及 `scope`（`DataScope`）的查询，必须先通过 `repositories/perf_repository.py` 中的 `SCOPE_TO_COLLECTION` 白名单映射后再访问集合或视图。
- 遵守数据库写操作边界：仅允许 `update_run_baseline` 与 `replace_existing_baseline_for_version_topology` 写入 `perf_latency`，且只能更新 `baseline` 字段。
- 测试说明：
  - `tests/test_perf_service.py` 与 `tests/test_baseline_marking.py` 为纯离线单测/Mock 测试。
  - `tests/test_api.py` 为实时集成测试，会直接查询 `.env` 指向的 MongoDB 实例。
- 完成后端改动前，运行 `uv run ruff check .` 和 `uv run pytest -v`（无 MongoDB 环境时至少跑通离线单测）。
