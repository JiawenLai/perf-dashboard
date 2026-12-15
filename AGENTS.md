# AGENTS.md — perf-dashboard

可扩展的 ACG / LLM 性能测试与分析平台（前端 **Vue 3 + TypeScript + ECharts** 微内核 Shell，后端 **FastAPI + PyMongo Async** 模块化单体，结果面数据源 **MongoDB `perf_db`**）。现有压测看板以 `analytics` 业务模块挂载在平台骨架之上。

## 常用命令

### 后端（`backend/`，使用 `uv` 管理）
- 同步依赖：`cd backend; uv sync`
- 启动开发服务：`cd backend; uv run uvicorn app.main:app --reload --port 8000`
- 代码检查：`cd backend; uv run ruff check .`
- 运行全部测试：`cd backend; uv run pytest -v`（注意：`tests/test_api.py` 会连接真实 MongoDB `perf_db`；仅跑离线单测请执行 `uv run pytest tests/test_perf_service.py tests/test_baseline_marking.py tests/test_platform_framework.py -v`）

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
  - `backend/` — FastAPI 模块化单体后端：`app/core/`（平台微内核：模块注册中心、事件总线、指标注册表、Runner 插件协议、平台接口）+ `app/modules/`（垂直业务域模块，当前包含 `analytics/`）。
  - `frontend/` — Vue 3 微内核平台前端：`src/core/`（`AppShell`、模块注册中心、统一 HTTP Client、SSE 实时流、全局平台状态）+ `src/shared/`（跨模块复用组件/图表/工具）+ `src/modules/`（垂直业务模块，当前包含 `platform/` 与 `analytics/`）。
  - `deploy/` & `docker-compose.yml` — 内网 Linux Docker Compose 编排（Nginx + FastAPI + 可选 `local-mongo`）、Dockerfile 与 MongoDB 初始化脚本。
  - `docs/` — 架构、扩展开发指南、业务口径、MongoDB 数据结构与部署运维文档。
- **前后端契约**：
  - 平台级模型定义在 `backend/app/core/platform_schemas.py`，对应前端 `frontend/src/shared/types/platform.ts` 与 `frontend/src/core/api/platformApi.ts`。
  - 各业务模块模型定义在 `backend/app/modules/<domain>/schemas.py`，对应前端 `frontend/src/modules/<domain>/types/` 与 `api/`（例如 `analytics` 模块）。
- **模块解耦红线**：
  - 后端禁止跨模块直接访问对方数据库集合/表，跨模块协作通过模块 `service` 接口或 `app/core/events.py` 事件总线解耦。
  - 前端严格遵循单向依赖：`modules/*` → `shared/*` → `core/*`，严禁 `core/` 或 `shared/` 反向依赖具体业务模块。
- **数据库安全红线（`perf_latency`）**：
  - 现有分析接口为**只读**。
  - **唯一**允许修改既有压测结果文档的写操作是 `PATCH /api/v1/runs/{run_id}/baseline`，且仅允许修改 `perf_latency` 文档的 `baseline` 布尔字段。
  - 未经明确要求，严禁插入、删除数据，或篡改性能指标、SLO 阈值、软硬件环境等其他字段。
- **子目录规范**：修改 Python 代码前阅读 `backend/AGENTS.md`，修改 Vue/TS 代码前阅读 `frontend/AGENTS.md`。
- **文档同步规则**：凡新增或修改业务模块、REST 接口、MongoDB schema/视图/索引、前端路由、业务计算口径或部署/环境变量配置，必须在同一次变更中同步更新 `docs/` 下对应文档。

## 文档索引（按需阅读）

| 文档 | 适用场景 |
| :--- | :--- |
| `docs/architecture.md` | 了解模块化单体与微内核前端架构、完整 REST API 列表、路由与模块职责 |
| `docs/extending.md` | 新增前后端业务模块、注册领域事件、指标 Profile 或压测执行器插件 |
| `docs/domain.md` | 修改 SLO 判定、基线互斥替换、对比差值/Verdict 算法或场景分类逻辑 |
| `docs/mongo-schema.md` | 编写 MongoDB 查询/聚合、核对字段大小写与类型、或在本地重建视图与索引 |
| `docs/deployment.md` | 配置 `.env`、启动本地 MongoDB、Nginx/生产构建、CORS 配置或健康检查排障 |
