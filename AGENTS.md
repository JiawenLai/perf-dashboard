# AGENTS.md — perf-dashboard

ACG / LLM 性能压测可视化与基线对比平台（前端 **Vue 3 + TypeScript + ECharts**，后端 **FastAPI + PyMongo Async**，数据源 **MongoDB `perf_db`**）。

## 常用命令

### 后端（`backend/`，使用 `uv` 管理）
- 同步依赖：`cd backend; uv sync`
- 启动开发服务：`cd backend; uv run uvicorn app.main:app --reload --port 8000`
- 代码检查：`cd backend; uv run ruff check .`
- 运行全部测试：`cd backend; uv run pytest -v`（注意：`tests/test_api.py` 会连接真实 MongoDB `perf_db`；仅跑离线单测请执行 `uv run pytest tests/test_perf_service.py tests/test_baseline_marking.py -v`）

### 前端（`frontend/`，使用 `pnpm` 管理）
- 安装依赖：`cd frontend; pnpm install`
- 启动开发服务：`cd frontend; pnpm dev`
- 类型检查：`cd frontend; pnpm typecheck`
- 生产构建：`cd frontend; pnpm build`

### 部署（根目录 `docker-compose.yml` + `deploy/`）
- 复用外部 MongoDB 部署：`docker compose up -d --build`
- 同机启动 MongoDB（自动初始化视图与索引）：`docker compose --profile local-mongo up -d --build`

## 架构与边界

- **仓库结构**：
  - `backend/` — 基于 MongoDB `perf_latency` 及其 4 个视图的 FastAPI 分析 API。
  - `frontend/` — 按功能拆分的 Vue 3 单页应用（`runs`、`baselines`、`compare`，以及可复用的 `explorer` 组件）。
  - `deploy/` & `docker-compose.yml` — 内网 Linux Docker Compose 编排（Nginx + FastAPI + 可选 `local-mongo`）、Dockerfile 与 MongoDB 初始化脚本。
  - `docs/` — 架构、业务口径、MongoDB 数据结构与部署运维文档。
- **前后端契约**：`backend/app/schemas/perf.py` 中的 Pydantic v2 模型是权威接口定义；修改后需同步更新 `frontend/src/types/perf.ts` 和 `frontend/src/api/perfApi.ts`。
- **数据库安全红线**：
  - 绝大多数接口为**只读**。
  - **唯一**允许的写操作是 `PATCH /api/v1/runs/{run_id}/baseline`，且仅允许修改 `perf_latency` 文档的 `baseline` 布尔字段。
  - 未经明确要求，严禁插入、删除数据，或篡改性能指标、SLO 阈值、软硬件环境等其他字段。
- **子目录规范**：修改 Python 代码前阅读 `backend/AGENTS.md`，修改 Vue/TS 代码前阅读 `frontend/AGENTS.md`。
- **文档同步规则**：凡新增或修改 REST 接口、MongoDB schema/视图/索引、前端路由、业务计算口径或部署/环境变量配置，必须在同一次变更中同步更新 `docs/` 下对应文档。

## 文档索引（按需阅读）

| 文档 | 适用场景 |
| :--- | :--- |
| `docs/architecture.md` | 了解系统数据流、完整 REST API 列表、前端路由与功能模块职责 |
| `docs/domain.md` | 修改 SLO 判定、基线互斥替换、对比差值/Verdict 算法或场景分类逻辑 |
| `docs/mongo-schema.md` | 编写 MongoDB 查询/聚合、核对字段大小写与类型、或在本地重建视图与索引 |
| `docs/deployment.md` | 配置 `.env`、启动本地 MongoDB、Nginx/生产构建、CORS 配置或健康检查排障 |
