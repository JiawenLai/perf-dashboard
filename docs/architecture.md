# 系统架构总览

## 数据流

```text
MongoDB (perf_db)
  ├── perf_latency（原始明细集合；只读 + 仅支持 PATCH 更新 baseline 标记）
  ├── table_acg_single_instance_latency（单机视图）
  ├── table_acg_cluster_instance_latency（集群视图）
  ├── table_acg_single_instance_latency_baseline（单机基线视图）
  └── table_acg_cluster_instance_latency_baseline（集群基线视图）
        │
        ▼  PyMongo Async（AsyncMongoClient，由 FastAPI lifespan 管理）
FastAPI 后端（backend/app/）
  ├── core/          配置加载（pydantic-settings）与 MongoManager 连接管理
  ├── repositories/  Scope 白名单映射、MongoDB 查询过滤、数据读取与基线标记更新
  ├── services/      记录归一化、SLO 判定、Run/Series 分组、对比差值与 Verdict 计算
  ├── schemas/       Pydantic v2 请求/响应模型（前后端权威接口契约）
  └── api/v1/        /api/v1 下的 REST 接口
        │
        ▼  JSON over HTTP（/api/v1；开发期 Vite 代理至 :8000，生产期经反向代理转发）
Vue 3 SPA 前端（frontend/src/）
  ├── router/             Vue Router（HTML5 History 模式）
  ├── api/ & types/       Fetch 客户端与 TS 类型（镜像 backend/app/schemas/perf.py）
  ├── features/runs/      压测轮次列表（/）与单轮详情页（/runs/:runId）
  ├── features/baselines/ 版本基线档案与演进趋势（/baselines）
  ├── features/compare/   多组对比、KPI 差值、叠加图表与并发差异矩阵（/compare）
  ├── features/explorer/  可复用筛选面板、趋势图、记录明细表与详情抽屉
  └── components/ & utils/ ECharts 封装、透视矩阵、场景分类与格式化工具
```

## REST API 列表（`/api/v1`）

| 方法与路径 | 读写 | 说明 |
| :--- | :--- | :--- |
| `GET /api/v1/health` | 只读 | 服务与 MongoDB 连通性检查（`ok` / `degraded`），并返回 `perf_latency` 及 4 个视图的文档数 |
| `GET /api/v1/filters` | 只读 | 返回指定 `scope` 下的筛选项枚举（版本、用例、模型、接入路径等）、各视图数量及并发/时间范围 |
| `GET /api/v1/records` | 只读 | 多维条件查询明细记录，返回汇总 KPI（`RecordsSummary`）和按曲线分组的 `PerfSeries`；支持 `slo_status`、`has_errors` 后置过滤 |
| `GET /api/v1/runs` | 只读 | 按压测轮次聚合返回 `RunSummary` 列表（按最新开始时间倒序）及 `baseline_versions`；支持 `?baseline_only=true` |
| `PATCH /api/v1/runs/{run_id}/baseline` | **写入** | 标记或取消某个轮次的 `baseline` 状态；当 `replace_existing=true` 时自动清除同版本同拓扑下其他轮次的基线标记 |
| `GET /api/v1/series` | 只读 | 返回可选对比曲线列表（`execution_id::testcaseID`）及系统自动生成的对比预设（`ComparePreset`）；支持 `?baseline_only=true` |
| `POST /api/v1/compare` | 只读 | 将 1 组基准曲线与 1~3 组目标曲线按 `concurrency` 对齐对比，返回各项指标差值、SLO 迁移及 `verdict` 结论 |

> 查询上限说明：`PerfRepository` 中 `find_records` / `find_all_docs` 单次最多返回 `5000` 条，`find_docs_by_series_pairs` / `find_docs_by_run_id` 最多返回 `2000` 条。

## 前端路由与页面职责

| 路由 | 名称 | 组件 | 职责 |
| :--- | :--- | :--- | :--- |
| `/` | `runs` | `features/runs/RunsListView.vue` | 浏览压测轮次列表、搜索筛选、标注/取消版本基线 |
| `/runs/:runId` | `run-detail` | `features/runs/RunDetailView.vue` | 下钻查看单轮压测记录、场景透视矩阵、网关开销、并发趋势图与明细抽屉 |
| `/baselines` | `baselines` | `features/baselines/BaselineView.vue` | 查看各版本基线归档及跨版本性能演进 |
| `/compare` | `compare` | `features/compare/CompareView.vue` | 基准组与 1~3 组目标曲线的叠加对比、快捷预设、KPI 卡片与并发差异表 |

## 相关文档

- 业务术语、SLO 判定、基线互斥与对比 Verdict 计算口径：见 [`docs/domain.md`](./domain.md)
- MongoDB 集合/视图、字段映射、样例 JSON 与建索引脚本：见 [`docs/mongo-schema.md`](./mongo-schema.md)
- 本地环境、环境变量矩阵与生产部署运维：见 [`docs/deployment.md`](./deployment.md)
