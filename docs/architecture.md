# 系统架构总览

本系统已演进为可扩展的 **性能测试与分析平台**，采用 **后端模块化单体（FastAPI `core + modules`）+ 前端微内核 Shell（Vue 3 `core + shared + modules`）** 架构，现有性能压测看板作为核心业务模块 `analytics` 挂载运行。

## 数据流与模块分层

```text
MongoDB (perf_db — Data Plane)
  ├── report_focus（团队共享标记，按版本和轮次隔离）
  ├── perf_runs（压测轮次主表：build_info / deploy_mode / is_baseline / env / slo / test_mode）
  └── perf_benchmarks（压测点明细表：routing+algorithm / workload / counts / metrics / acg_lifecycle_us / resources / time_buckets / trace_file 指针）
Persistent Trace Storage（TRACE_STORAGE_DIR）
  └── data/traces/<run_id>/<benchmark_id>.parquet（Zstd 压缩 Parquet，兼容 .jsonl.gz，DuckDB 按需实时检索分页）
        │
        ▼  PyMongo Async（AsyncMongoClient，由 FastAPI lifespan 统一管理）
FastAPI 模块化单体后端（backend/app/）
  ├── main.py                应用装配：初始化 core 底座 + 挂载 ModuleRegistry
  ├── core/                  平台微内核（无具体业务耦合）
  │   ├── config.py          pydantic-settings 配置加载与启用模块控制
  │   ├── database.py        MongoManager 连接管理
  │   ├── module.py          BackendModule 契约 & ModuleRegistry 模块注册中心
  │   ├── events.py          EventBus 异步领域事件总线
  │   ├── metrics.py         MetricProfile & MetricRegistry 指标元信息注册表
  │   ├── runner.py          RunnerAdapter 插件协议 & RunnerRegistry 执行器注册表
  │   └── platform_router.py 平台级接口（/api/v1/health、/api/v1/platform/info）
  └── modules/               垂直业务域模块（每个模块自包含 router/schemas/service/repository）
      ├── registry.py        集中模块注册入口
      ├── focus/             报告重点关注，通过 analytics 的 ReportScope 校验版本和归属
      └── analytics/         性能看板与基线分析模块（原压测看板完整迁入）
        │
        ▼  JSON over HTTP（/api/v1；开发期 Vite 代理至 :8000，生产期经 Nginx 反代）
Vue 3 微内核平台前端（frontend/src/ — Naive UI + Tailwind CSS v4 + ECharts，全离线本地打包零 CDN）
  ├── App.vue                NConfigProvider（浅/深色主题覆写 + zhCN）+ NMessageProvider + NDialogProvider
  ├── core/                  平台微内核
  │   ├── layout/AppShell.vue    可折叠左侧模块化导航 + 顶栏状态栏 + 移动端抽屉
  │   ├── theme/naiveTheme.ts    Naive UI 浅/深色 GlobalThemeOverrides（本地字体栈，零外链）
  │   ├── registry/              PlatformModule 契约 & 模块集中注册中心
  │   ├── api/                   统一 httpClient（支持全局 Header 扩展）与 platformApi
  │   ├── realtime/              通用 SSE 实时流封装（useEventStream）
  │   └── state/                 平台全局轻量响应式状态（platformStore）
  ├── shared/                跨模块共享层（EChartCanvas、DeltaPill、SloBadge、GrafanaTimeRangePicker、format、timeRange）
  ├── modules/               垂直业务模块
  │   ├── platform/          平台工作台（/platform）：按注册清单加载业务概览，页面可见时每 30 秒单独刷新健康状态
  │   └── analytics/         性能看板模块（runs、baselines、compare、explorer）
  └── router/index.ts        自动从 core/registry 收集全部模块路由
```

## REST API 列表（`/api/v1`）

### 平台核心接口（`core/platform_router.py`）

| 方法与路径 | 读写 | 说明 |
| :--- | :--- | :--- |
| `GET /api/v1/health` | 只读 | 服务与 MongoDB 连通性检查（`ok` / `degraded`），聚合各模块 `health_probe` 返回 `perf_runs` 与 `perf_benchmarks` 文档数 |
| `GET /api/v1/platform/info` | 只读 | 返回平台元信息、已加载后端业务模块、已注册指标 Profile 列表、执行器插件与事件订阅列表 |

### 性能分析模块接口（`modules/analytics/router.py`）

普通查询和基线写入使用单个 `version` 参数，省略时采用最近一次压测所属的版本。工况通过 `run_id` 关联所属版本。读取档位、轨迹或标注基线时，如果所属轮次与指定版本不一致，接口返回 404。

| 方法与路径 | 读写 | 说明 |
| :--- | :--- | :--- |
| `GET /api/v1/versions` | 只读 | 非空版本按各自最近的 `started_at` 降序排列。可传 `run_id` 解析旧链接的 `run_version`。 |
| `GET /api/v1/versions/counts` | 只读 | 当前版本的轮次和工况点数量，供顶栏展示。 |
| `GET /api/v1/baselines/evolution` | 只读 | 仅在打开跨版本演进时请求，返回各版本已标注基线的工况。 |
| `GET /api/v1/analytics/overview` | 只读 | 当前版本工作台统计、最近 5 轮摘要，以及按 `started_from` 和 `started_to`（含边界，未指定时不限）聚合的性能指标及趋势。由 `PlatformModule.overview` 注册的异步组件在对应后端模块启用时加载。仅查询 MongoDB，不加载时间桶、节点分布和单请求文件。 |
| `GET /api/v1/filters` | 只读 | 返回指定 `scope` 下的筛选项枚举（版本、用例、路由类型、算法、输入规格等）、各维度数量及并发/时间范围 |
| `GET /api/v1/records` | 只读 | 多维条件查询明细记录（支持 `router_algorithm`、`test_mode`、`slo_status`、`has_errors`），返回汇总 KPI（`RecordsSummary`）和按曲线分组的 `PerfSeries` |
| `GET /api/v1/benchmarks/detail` | 只读 | 按 `benchmark_id` 按需获取单压测点 10s 时序桶、3 节点均衡及持久化追踪文件元信息 |
| `GET /api/v1/benchmarks/traces` | 只读 | 通过 DuckDB 实时按需检索持久化 `.parquet`（兼容 `.jsonl.gz`）单请求 16 时间戳明细，支持 `trace_id`/状态/阶段/节点过滤与分页 |
| `GET /api/v1/runs` | 只读 | 查询压测轮次列表（支持单表分页 `page`/`page_size`、筛选 `deploy_mode`/`baseline`/`version`/`test_mode`/`started_from`/`started_to`/`q` 与排序 `sort_by=started_at\|build_time\|version\|duration_s`）；分页查询默认 `include_stats=false`，**仅查 `perf_runs` 单表**（不关联 `perf_benchmarks`），并返回 `total`、`total_pages`、`stats` 与筛选项枚举。`q` 支持测试方式中文名与多关键词交集 |
| `PATCH /api/v1/runs/{run_id}/baseline` | **写入** | 原子更新 `perf_runs.is_baseline` 布尔字段；`replace_existing=true` 时自动清除同 `build_info.version + deploy_mode` 下其他轮次的基线标记，并发布 `analytics.baseline_updated` 领域事件 |
| `GET /api/v1/focus/runs/{run_id}?version=…` | 只读 | 返回该版本、轮次下的团队关注列表 `benchmark_ids`。版本必填 |
| `PATCH /api/v1/focus/runs/{run_id}?version=…` | **写入** | 请求体为 `{"benchmark_id": "…", "focused": true}`，传 `false` 取消。返回更新后的标记列表。版本、轮次或档位归属不匹配返回 404 |
| `GET /api/v1/series` | 只读 | 返回可选对比曲线列表（`{run_id}::{testcase_id}`）及系统自动生成的对比预设（`ComparePreset`）；支持 `?baseline_only=true` |
| `POST /api/v1/compare` | 只读 | 可显式传入 `base_version` 指定基准所属版本，目标均属于 `version`。将 1 组基准曲线与 1~3 组目标曲线按 `concurrency` 对齐对比，返回各项指标差值、SLO 迁移及 `verdict` 结论 |

> 查询上限说明：`PerfRepository` 中 `find_records` / `find_all_docs` 单次最多返回 `5000` 条，`find_docs_by_series_pairs` / `find_docs_by_run_id` 最多返回 `2000` 条。

## 前端路由与模块职责

所有路由由 `frontend/src/core/registry/index.ts` 自动聚合各模块的 `routes` 注册：

| 路由 | 名称 | 所属模块 | 组件 | 职责 |
| :--- | :--- | :--- | :--- | :--- |
| `/platform` | `platform-overview` | `platform` | `modules/platform/views/PlatformOverviewView.vue` | 展示压测链路、时段性能汇总、最近压测轮次和告警区 |
| `/` | `runs` | `analytics` | `modules/analytics/features/runs/RunsListView.vue` | 按版本分页浏览轮次，显式请求 `include_stats=true` 显示达标率。按达标率排序时取全部匹配摘要再分页。点击行按需获取该轮 `/records`，按访问路径展示 QPS、TTFT P90 和最高达标档位，支持跨页对比与基线标注 |
| `/runs/:runId` | `run-detail` | `analytics` | `modules/analytics/features/runs/RunDetailView.vue` | 单页压测报告。矩阵按访问路径和输入输出展示 SLO 达标率，联动 QPS 或 TTFT P90 曲线。数据详情支持路径、规格、未达标与团队关注筛选，每页可选 20、50 或 100 条。支持跳转档位，兼容 `?view=table` 定位明细、`?view=trends` 打开更多指标。 |
| `/runs/:runId/benchmarks/:benchmarkId` | `benchmark-detail` | `analytics` | `modules/analytics/features/runs/BenchmarkDetailView.vue` | 可分享的独立并发档位详情页（支持 `?tab=&node=&trace=` 直链、同场景并发快切、10s 时间轴/3节点均衡、单请求轨迹与 `AcgLifecycleVisualizer.vue` 双层网关 16 点 U 型架构 + 5 泳道微秒时间轴） |
| `/baselines` | `baselines` | `analytics` | `modules/analytics/features/baselines/BaselineView.vue` | 仅聚焦官方已标注基线版本（`baseline_only=true`），双 Tab 呈现「当前版本档案」单机与集群基线与「跨版本演进」（支持 `SLO 最高并发` 及过 ACG / TTFT / E2E / 成功率趋势，点击直达并发档位详情页） |
| `/compare` | `compare` | `analytics` | `modules/analytics/features/compare/CompareView.vue` | 两轮压测（基准 A vs 目标 B）全场景多指标对比（支持 `?version=&base_version=&a=&b=&tab=&scenario=` 直链、形态/SLO 差异提示、按指标汇总总览与逐档双线叠加明细） |

## 相关文档

- 新增业务模块、插件与事件扩展指南：见 [`docs/extending.md`](./extending.md)
- 业务术语、SLO 判定、基线互斥与对比 Verdict 计算口径：见 [`docs/domain.md`](./domain.md)
- MongoDB 集合/视图、字段映射、样例 JSON 与建索引脚本：见 [`docs/mongo-schema.md`](./mongo-schema.md)
- 本地环境、环境变量矩阵与生产部署运维：见 [`docs/deployment.md`](./deployment.md)
