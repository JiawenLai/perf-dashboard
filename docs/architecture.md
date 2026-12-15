# 系统架构总览

本系统已演进为可扩展的 **性能测试与分析平台**，采用 **后端模块化单体（FastAPI `core + modules`）+ 前端微内核 Shell（Vue 3 `core + shared + modules`）** 架构，现有性能压测看板作为核心业务模块 `analytics` 挂载运行。

## 数据流与模块分层

```text
MongoDB (perf_db — Data Plane)
  ├── perf_latency（原始明细集合；只读 + 仅支持 PATCH 更新 baseline 标记）
  ├── table_acg_single_instance_latency（单机视图）
  ├── table_acg_cluster_instance_latency（集群视图）
  ├── table_acg_single_instance_latency_baseline（单机基线视图）
  └── table_acg_cluster_instance_latency_baseline（集群基线视图）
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
      └── analytics/         性能看板与基线分析模块（原 perf-dashboard 完整迁入）
        │
        ▼  JSON over HTTP（/api/v1；开发期 Vite 代理至 :8000，生产期经 Nginx 反代）
Vue 3 微内核平台前端（frontend/src/）
  ├── core/                  平台微内核
  │   ├── layout/AppShell.vue    可折叠左侧模块化导航 + 顶栏状态栏 + 移动端抽屉
  │   ├── registry/              PlatformModule 契约 & 模块集中注册中心
  │   ├── api/                   统一 httpClient（支持全局 Header 扩展）与 platformApi
  │   ├── realtime/              通用 SSE 实时流封装（useEventStream）
  │   └── state/                 平台全局轻量响应式状态（platformStore）
  ├── shared/                跨模块共享层（EChartCanvas、DeltaPill、SloBadge、MultiSelectMenu、format）
  ├── modules/               垂直业务模块
  │   ├── platform/          平台工作台（/platform）：展示已加载模块、指标体系与扩展插槽
  │   └── analytics/         性能看板模块（runs、baselines、compare、explorer）
  └── router/index.ts        自动从 core/registry 收集全部模块路由
```

## REST API 列表（`/api/v1`）

### 平台核心接口（`core/platform_router.py`）

| 方法与路径 | 读写 | 说明 |
| :--- | :--- | :--- |
| `GET /api/v1/health` | 只读 | 服务与 MongoDB 连通性检查（`ok` / `degraded`），聚合各模块 `health_probe` 返回 `perf_latency` 及 4 个视图文档数 |
| `GET /api/v1/platform/info` | 只读 | 返回平台元信息、已加载后端业务模块、已注册指标 Profile 列表、执行器插件与事件订阅列表 |

### 性能分析模块接口（`modules/analytics/router.py`）

| 方法与路径 | 读写 | 说明 |
| :--- | :--- | :--- |
| `GET /api/v1/filters` | 只读 | 返回指定 `scope` 下的筛选项枚举（版本、用例、模型、接入路径等）、各视图数量及并发/时间范围 |
| `GET /api/v1/records` | 只读 | 多维条件查询明细记录，返回汇总 KPI（`RecordsSummary`）和按曲线分组的 `PerfSeries`；支持 `slo_status`、`has_errors` 后置过滤 |
| `GET /api/v1/runs` | 只读 | 按压测轮次聚合返回 `RunSummary` 列表（按最新开始时间倒序）及 `baseline_versions`；支持 `?baseline_only=true` |
| `PATCH /api/v1/runs/{run_id}/baseline` | **写入** | 标记或取消某个轮次的 `baseline` 状态；`replace_existing=true` 时自动清除同版本同拓扑下其他轮次的基线标记，并发布 `analytics.baseline_updated` 领域事件 |
| `GET /api/v1/series` | 只读 | 返回可选对比曲线列表（`execution_id::testcaseID`）及系统自动生成的对比预设（`ComparePreset`）；支持 `?baseline_only=true` |
| `POST /api/v1/compare` | 只读 | 将 1 组基准曲线与 1~3 组目标曲线按 `concurrency` 对齐对比，返回各项指标差值、SLO 迁移及 `verdict` 结论 |

> 查询上限说明：`PerfRepository` 中 `find_records` / `find_all_docs` 单次最多返回 `5000` 条，`find_docs_by_series_pairs` / `find_docs_by_run_id` 最多返回 `2000` 条。

## 前端路由与模块职责

所有路由由 `frontend/src/core/registry/index.ts` 自动聚合各模块的 `routes` 注册：

| 路由 | 名称 | 所属模块 | 组件 | 职责 |
| :--- | :--- | :--- | :--- | :--- |
| `/platform` | `platform-overview` | `platform` | `modules/platform/views/PlatformOverviewView.vue` | 查看平台已加载模块、后端指标体系、执行器插槽与健康状态 |
| `/` | `runs` | `analytics` | `modules/analytics/features/runs/RunsListView.vue` | 浏览压测轮次列表、搜索筛选、标注/取消版本基线 |
| `/runs/:runId` | `run-detail` | `analytics` | `modules/analytics/features/runs/RunDetailView.vue` | 下钻查看单轮压测记录、场景透视矩阵、网关开销、并发趋势图与明细抽屉 |
| `/baselines` | `baselines` | `analytics` | `modules/analytics/features/baselines/BaselineView.vue` | 查看各版本基线归档及跨版本性能演进 |
| `/compare` | `compare` | `analytics` | `modules/analytics/features/compare/CompareView.vue` | 基准组与 1~3 组目标曲线的叠加对比、快捷预设、KPI 卡片与并发差异表 |

## 相关文档

- 新增业务模块、插件与事件扩展指南：见 [`docs/extending.md`](./extending.md)
- 业务术语、SLO 判定、基线互斥与对比 Verdict 计算口径：见 [`docs/domain.md`](./domain.md)
- MongoDB 集合/视图、字段映射、样例 JSON 与建索引脚本：见 [`docs/mongo-schema.md`](./mongo-schema.md)
- 本地环境、环境变量矩阵与生产部署运维：见 [`docs/deployment.md`](./deployment.md)
