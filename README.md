# perf-dashboard（PerfBench Platform）

可扩展的 ACG / LLM 性能测试与分析平台（前端 **Vue 3 + TypeScript + ECharts** 微内核 Shell，后端 **FastAPI + MongoDB** 模块化单体）。

## 平台架构与核心能力

平台以 **“微内核底座 + 垂直业务模块”** 架构组织，便于持续扩展压测任务编排、测试资产管理、数据入库网关与质量门禁等新能力：

1. **平台工作台与扩展底座（Platform — `/platform`）**
   - 后端提供 `ModuleRegistry`、`EventBus`、`MetricRegistry`、`RunnerAdapter` 插件协议及 `/api/v1/platform/info` 能力发现接口
   - 前端提供可折叠左侧模块化导航 `AppShell`、`PlatformModule` 注册中心、统一 `httpClient` 与通用 SSE 实时流封装（`useEventStream`）
2. **性能看板与基线分析模块（Analytics — `/`、`/runs/:runId`、`/baselines`、`/compare`）**
   - **压测轮次总览与下钻**：按压测轮次聚合展示版本、拓扑、场景分布、SLO 达标统计；下钻查看场景透视矩阵、Gateway vs Direct 网关开销、ECharts 并发扩展曲线、多维筛选明细表与记录详情抽屉，并支持一键标注/取消版本基线
   - **版本基线档案与演进**：集中管理各版本单机/集群基线，追踪跨版本 TTFT 延迟与吞吐演进趋势
   - **多基线对比分析**：支持 1 组基准曲线与 1~3 组目标曲线叠加对比，按并发度对齐计算绝对差值与变化百分比、SLO 状态迁移（如 `FAIL->PASS`）与综合 Verdict 结论

## 快速启动

### 方式一：本地开发联调

```powershell
# 1. 准备环境变量
Copy-Item .env.example .env

# 2. 若本地无 MongoDB，可一键拉起容器（自动创建 4 个视图与 6 个索引）
docker compose --profile local-mongo up -d mongo
# 如需导入 16 条本地演示数据（同时满足 tests/test_api.py 集成测试）：
Get-Content -Raw deploy/mongo-seed.js | docker compose --profile local-mongo exec -T mongo mongosh "mongodb://admin:change_me_123@127.0.0.1:27017/perf_db?authSource=admin"

# 3. 启动后端（FastAPI，API 文档：http://127.0.0.1:8000/docs）
cd backend; uv sync; uv run uvicorn app.main:app --reload --port 8000

# 4. 启动前端（Vue 3 + Vite，访问：http://localhost:5173）
cd frontend; pnpm install; pnpm dev
```

### 方式二：Docker Compose 部署（推荐用于内网 Linux）

```bash
cp .env.example .env
# 复用外部 MongoDB：
docker compose up -d --build
# 或同机启动 MongoDB：
docker compose --profile local-mongo up -d --build
```

离线镜像打包（`docker save` / `docker load`）、内网源覆盖与 Nginx 反代详情见 [部署与运维指南](docs/deployment.md)。

## 质量校验

```powershell
# 后端代码检查与测试
cd backend; uv run ruff check .
# 仅离线单测（无需 MongoDB）：
cd backend; uv run pytest tests/test_perf_service.py tests/test_baseline_marking.py tests/test_platform_framework.py -v
# 全量测试（tests/test_api.py 会连接真实 MongoDB perf_db）：
cd backend; uv run pytest -v

# 前端类型检查与生产构建
cd frontend; pnpm typecheck; pnpm build
```

## 文档导航

| 文档 | 内容说明 |
| :--- | :--- |
| [系统架构总览](docs/architecture.md) | 模块化单体与前端微内核架构、完整 REST API 列表、路由与模块职责 |
| [新功能模块扩展指南](docs/extending.md) | 如何新增前后端业务模块、领域事件、指标 Profile、Runner 插件与演进路线 |
| [业务概念与计算口径](docs/domain.md) | Run/Series/场景分类、SLO 判定、基线互斥与对比 Verdict 算法 |
| [MongoDB 数据结构](docs/mongo-schema.md) | `perf_latency` 字段映射、样例 JSON、4 个视图、6 个索引与初始化脚本 |
| [部署与运维指南](docs/deployment.md) | Docker Compose 在线/离线部署、环境变量矩阵、备份回滚与常见排障 |
