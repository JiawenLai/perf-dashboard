# perf-platform（PerfBench Platform）

可扩展的 ACG / LLM 性能测试与分析平台（前端 **Vue 3 + TypeScript + Naive UI + Tailwind CSS v4 + ECharts** 微内核 Shell，全量本地打包适配内网离线部署；后端 **FastAPI + PyMongo Async + DuckDB** 模块化单体，数据面采用 **MongoDB 两表 `perf_runs` / `perf_benchmarks` + 服务端 Zstd Parquet 全量单请求轨迹按需加载**）。

## 平台架构与核心能力

平台以 **“微内核底座 + 垂直业务模块”** 架构组织，便于持续扩展压测资产管理（`infra`）、压测任务编排、数据入库网关与质量门禁等新能力：

1. **平台工作台与扩展底座（Platform — `/platform`）**
   - 工作台展示全库统计、动态链路示意、按时间范围汇总的性能指标、最近压测轮次和告警区
   - 后端提供 `ModuleRegistry`、`EventBus`、`MetricRegistry`、`RunnerAdapter` 插件协议及 `/api/v1/platform/info` 能力发现接口
   - 前端提供可折叠左侧模块化导航 `AppShell`、`PlatformModule` 注册中心、统一 `httpClient` 与通用 SSE 实时流封装（`useEventStream`）
2. **性能看板与基线分析模块（Analytics — `/`、`/runs/:runId`、`/runs/:runId/benchmarks/:benchmarkId`、`/baselines`、`/compare`）**
   - **压测轮次总览与轮次详情**：首页单表分页浏览 `perf_runs`（7 核心列 + Grafana 风格时间范围选择器）；进入单轮报告后以 4 个清晰视图展示「概览（各场景 SLO 下最高合规并发）」、「全量明细（未达标整行标红）」、「矩阵与多算法」及「扩展曲线与拐点」，顶栏支持版本悬浮一键复制 5 项产品构建 JSON
   - **可分享的独立并发档位详情页**：支持 `?tab=&node=&trace=` URL 直链分享、同场景并发档位快切（`C=100 | 200 | 400 | 600`）；按需加载 ACG 网关两段耗时（`I1-O0` / `O3-I2`）、爬坡/稳态 10s 时间轴与 3 节点负载均衡，以及基于 DuckDB 的单请求轨迹检索与 **ACG 双层网关 16 时间戳 U 型往返架构图 + 5 泳道微秒时间轴 + 公式联动高亮**
   - **版本基线档案与多基线对比**：支持同版本同部署形态基线互斥标注、跨版本演进趋势，以及 1 基准 vs 1~3 目标并发对齐差值、SLO 迁移与综合 Verdict 结论

## 快速启动

### 方式一：本地开发联调

```bash
# 1. 准备环境变量
cp .env.example .env

# 2. 若本地无 MongoDB，可一键拉起容器（自动创建 perf_runs / perf_benchmarks 与 6 个索引）
docker compose --profile local-mongo up -d mongo

# 3. 导入真实压测数据（5 轮次 / 270 工况点，同时满足 tests/test_api.py 集成测试）
#    需先在压测机用 deploy/import_real_runs.py build 生成数据包，详细命令见 docs/deployment.md
#    仅本地演示（28 轮次 / 523 工况点，不满足 test_api.py 断言）可改用：
# docker compose --profile local-mongo exec -T mongo mongosh \
#   "mongodb://admin:change_me_123@127.0.0.1:27017/perf_db?authSource=admin" < deploy/mongo-seed.js

# 4. 启动后端（FastAPI，API 文档：http://127.0.0.1:8000/docs）
cd backend && uv sync && uv run uvicorn app.main:app --reload --port 8000

# 5. 服务端 Parquet 全量单请求轨迹：真实数据由 import_real_runs.py 一并生成；
#    仅演示数据（./data/traces）需执行：
cd backend && uv run python ../deploy/generate_demo_traces.py \
  --mongo-uri "mongodb://admin:change_me_123@127.0.0.1:27017/perf_db?authSource=admin" \
  --out ../data/traces --per-point 400

# 6. 启动前端（Vue 3 + Vite，访问：http://localhost:5173）
cd frontend && pnpm install && pnpm dev
```

### 方式二：Docker Compose 部署（推荐用于内网 Linux）

```bash
cp .env.example .env
# 复用外部 MongoDB：
docker compose up -d --build
# 或同机启动 MongoDB：
docker compose --profile local-mongo up -d --build
```

离线镜像打包（`docker save` / `docker load`）、内网源覆盖、Trace 数据卷挂载与 Nginx 反代详情见 [部署与运维指南](docs/deployment.md)。

## 质量校验

```bash
# 后端代码检查与测试
cd backend && uv run ruff check .
# 仅离线单测（无需 MongoDB）：
cd backend && uv run pytest tests/test_perf_service.py tests/test_baseline_marking.py tests/test_platform_framework.py -v
# 全量测试（tests/test_api.py 会连接真实 MongoDB perf_db 与 TRACE_STORAGE_DIR）：
cd backend && uv run pytest -v

# 前端类型检查与生产构建
cd frontend && pnpm typecheck && pnpm build
```

## 文档导航

| 文档 | 内容说明 |
| :--- | :--- |
| [系统架构总览](docs/architecture.md) | 模块化单体与前端微内核架构、完整 REST API 列表、路由与模块职责 |
| [新功能模块扩展指南](docs/extending.md) | 如何新增前后端业务模块、领域事件、指标 Profile、Runner 插件与演进路线 |
| [业务概念与计算口径](docs/domain.md) | Run/Series/路由分类、SLO 判定、ACG 网关耗时、基线互斥与对比 Verdict 算法 |
| [MongoDB 与 Parquet 数据结构](docs/mongo-schema.md) | `perf_runs` / `perf_benchmarks` 两表模型、6 个索引、Parquet 单请求格式与初始化脚本 |
| [部署与运维指南](docs/deployment.md) | Docker Compose 在线/离线部署、环境变量矩阵、`data/traces` 数据卷、备份回滚与排障 |
