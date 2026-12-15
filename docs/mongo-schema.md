# MongoDB 数据结构（`perf_db`）

## 集合与视图

所有查询均通过 `DataScope` 白名单（位于 `backend/app/modules/analytics/repository.py` 中的 `SCOPE_TO_COLLECTION`）映射到以下集合或视图：

| `DataScope` | MongoDB 名称 | 类型 | 过滤条件 / 范围 |
| :--- | :--- | :--- | :--- |
| `all` | `perf_latency` | Collection（主集合） | 全部压测延迟明细记录（唯一事实来源） |
| `single` | `table_acg_single_instance_latency` | View（视图） | `{ node_count: 1 }` |
| `cluster` | `table_acg_cluster_instance_latency` | View（视图） | `{ node_count: { $gt: 1 } }` |
| `single_baseline` | `table_acg_single_instance_latency_baseline` | View（视图） | `{ node_count: 1, baseline: true }` |
| `cluster_baseline` | `table_acg_cluster_instance_latency_baseline` | View（视图） | `{ node_count: { $gt: 1 }, baseline: true }` |

## 读写权限边界

- **上游写入方**（压测执行器 / 数据入库管道）：负责向 `perf_latency` 写入完整压测文档。
  - `<!-- TODO: 补充上游压测入库脚本或仓库地址、触发方式及写入频率 -->`
- **本平台分析模块（`perf-platform` / `analytics`）**：
  - **读取** `perf_latency` 及其 4 个视图。
  - **唯一写入操作**：通过 `PATCH /api/v1/runs/{run_id}/baseline` 更新 `perf_latency` 中文档的 `baseline` 布尔字段（`update_run_baseline`、`replace_existing_baseline_for_version_topology`）。
  - 严禁修改性能指标、SLO 阈值、软硬件环境字段，严禁删除文档。

## 实体层级与键关系

```text
run_id（压测轮次，包含一次完整回归下的多个用例/配置；若为空则回退使用 execution_id）
  └── (execution_id, testcaseID)  ──► series_key = "{execution_id}::{testcaseID}"（一条并发扩展曲线）
        └── concurrency（int >= 1）──► 单条 perf_latency 文档（唯一约束：uniq_exec_case_conc）
```

## 字段映射表（`perf_latency`）

> **大小写注意**：MongoDB 原始字段混用了大小写（如 `testcaseID`、`P90_TTFT`、`mean_TTFT`、`P90_E2EL`、`mean_E2EL`），后端归一化到 API 响应（`PerfRecord`）后会统一转为 `snake_case`。

| MongoDB 字段名 | 类型 | 必填 / 可选 | API 字段（`PerfRecord`） | 说明 |
| :--- | :--- | :--- | :--- | :--- |
| `_id` | `ObjectId \| string` | 必填 | `id`（字符串化） | 文档主键 |
| `execution_id` | `string` | 必填 | `execution_id` | `series_key` 与唯一索引组成部分 |
| `run_id` | `string` | 可选 | `run_id` | 压测轮次 ID；缺失或为 `null` 时回退取 `execution_id` |
| `testcaseID` | `string` | 必填 | `testcase_id` | 用例 ID，`series_key` 与唯一索引组成部分 |
| `concurrency` | `int`（`>= 1`） | 必填 | `concurrency` | 并发数 / 压测负载档位 |
| `node_count` | `int`（`>= 1`） | 必填（默认 `1`） | `node_count` | `1` 表示单机，`> 1` 表示多节点集群 |
| `baseline` | `bool` | 可选（默认 `false`） | `baseline` | 版本基线标记（允许本系统通过 `PATCH` 修改） |
| `version` | `string` | 可选 | `version` | 版本号（如 `v1.1.0`）；标注为基线时必须存在 |
| `date_version` | `string` | 可选 | `date_version` | 日期版本标签（如 `20261210`） |
| `product_type` | `string` | 可选 | `product_type` | 产品形态（如 `ACG-Standard`、`ACG-Cluster`） |
| `cpu_type` | `string` | 可选 | `cpu_type` | CPU 架构/型号 |
| `access_path` | `string` | 可选 | `access_path` | 接入路径：`direct` \| `gateway` |
| `router_type` | `string` | 可选 | `router_type` | 路由类型：`semantic` \| `aggregate` \| `direct` |
| `token_ratio` | `string` | 可选 | `token_ratio` | 输入:输出 Token 配比（如 `1024:512`） |
| `hw_info_id` | `string` | 可选 | `hw_info_id` | 硬件环境档位 ID |
| `mean_TTFT` | `float`（ms） | 可选 | `mean_ttft` | 平均首 Token 延迟 |
| `P90_TTFT` | `float`（ms） | 可选 | `p90_ttft` | P90 首 Token 延迟（核心 SLO 延迟指标） |
| `mean_E2EL` | `float`（ms） | 可选 | `mean_e2el` | 平均端到端延迟 |
| `P90_E2EL` | `float`（ms） | 可选 | `p90_e2el` | P90 端到端延迟 |
| `mean_throughput` | `float`（tok/s） | 可选 | `mean_throughput` | 单请求平均吞吐 |
| `throughput` | `float`（tok/s） | 可选 | `throughput` | 系统总吞吐 |
| `success_rate` | `float`（`0.0~1.0`） | 可选 | `success_rate` | 请求成功率小数（非百分比；核心 SLO 可靠性指标） |
| `slo` | `object` | 可选 | `slo` | `{ tier, p90_ttft_ms, success_rate_min }` |
| `env_key_hardware_config` | `object` | 可选 | `env_key_hardware_config` | 硬件配置字典（GPU/CPU/内存等） |
| `env_key_software_config` | `object` | 可选 | `env_key_software_config` | `{ engine, model, cuda, gateway, gateway_ver, ... }`；其中 `model`、`engine`、`gateway_ver` 会提升为 API 顶层字段 |
| `custom.sample_count` | `int` | 可选 | `sample_count` | 采样请求数 |
| `custom.duration_s` | `float` | 可选 | `duration_s` | 压测持续时长（秒） |
| `custom.run_finished_at` | `ISODate` | 可选 | `run_finished_at` | 压测结束时间 |
| `custom.resource_metrics` | `object` | 可选 | `resource_metrics` | `{ cpu_avg_pct, mem_peak_mb }` |
| `custom.errors` | `object` | 可选 | `errors` | `{ dist: Record<string, int>, details: Array<object> }`；`error_count = sum(dist.values())` |
| `run_started_at` | `ISODate` | 可选 | `run_started_at` | 压测开始时间 |

## 文档样例（真实演示 JSON）

> `<!-- TODO: 若线上生产文档有超出下方范围的额外固定字段，可补充说明或替换为脱敏生产文档 -->`

单机与集群差异主要体现在 `env_key_hardware_config`（单机含 `gpu`/`cpu`/`mem_gb`/`nic`，集群含 `nodes`/`gpu_per_node`/`cpu`/`mem_gb_per_node`/`interconnect`）；存在报错时 `custom.errors.details` 元素形态为 `{ "code": 504, "msg": "..." }`。

```json
{
  "execution_id": "exec-20261212-cluster-v11",
  "run_id": "run-20261212-v1.1-cluster",
  "testcaseID": "acg_gw_aggregate_2048_512",
  "concurrency": 128,
  "node_count": 4,
  "baseline": false,
  "version": "v1.1.0",
  "date_version": "20261212",
  "product_type": "ACG-Cluster",
  "cpu_type": "x86_64",
  "access_path": "gateway",
  "router_type": "aggregate",
  "token_ratio": "2048:512",
  "hw_info_id": "hw-cluster-4x-h100-01",
  "mean_TTFT": 1890,
  "P90_TTFT": 2420,
  "mean_E2EL": 24250,
  "P90_E2EL": 28900,
  "mean_throughput": 22.9,
  "throughput": 2931.2,
  "success_rate": 0.96,
  "slo": {
    "tier": "L2",
    "p90_ttft_ms": 2500,
    "success_rate_min": 0.99
  },
  "env_key_hardware_config": {
    "nodes": 4,
    "gpu_per_node": "8x H100 80GB",
    "cpu": "Intel Xeon Platinum 8480+",
    "mem_gb_per_node": 1024,
    "interconnect": "InfiniBand 400G"
  },
  "env_key_software_config": {
    "engine": "vLLM 0.6.4",
    "model": "DeepSeek-V3",
    "cuda": "12.4",
    "gateway": "acg-router",
    "gateway_ver": "v1.1.0"
  },
  "run_started_at": { "$date": "2026-12-12T08:00:00Z" },
  "custom": {
    "sample_count": 200,
    "duration_s": 600,
    "run_finished_at": { "$date": "2026-12-12T08:10:00Z" },
    "resource_metrics": {
      "cpu_avg_pct": 89.5,
      "mem_peak_mb": 86400
    },
    "errors": {
      "dist": {
        "504_timeout": 5,
        "502_bad_gateway": 3
      },
      "details": [
        {
          "code": 504,
          "msg": "upstream request timeout after 30s"
        }
      ]
    }
  }
}
```

> 完整 16 条本地演示与集成测试数据已沉淀至 [`deploy/mongo-seed.js`](../deploy/mongo-seed.js)（幂等导入，不会覆盖已有文档）。

## 现有索引

- `uniq_exec_case_conc`：`{ execution_id: 1, testcaseID: 1, concurrency: 1 }`（唯一索引）
- `idx_run_conc`：`{ run_id: 1, concurrency: 1 }`
- `idx_baseline`：`{ hw_info_id: 1, testcaseID: 1, node_count: 1, concurrency: 1, run_started_at: -1 }`（部分索引：`{ baseline: true }`）
- `idx_slo_ttft`：`{ testcaseID: 1, node_count: 1, P90_TTFT: 1 }`
- `idx_env_trend`：`{ hw_info_id: 1, testcaseID: 1, run_started_at: -1 }`
- `idx_run_started_at`：`{ run_started_at: -1 }`

## 本地重建视图与索引脚本（`mongosh`）

仓库已提供幂等初始化脚本 [`deploy/mongo-init.js`](../deploy/mongo-init.js)：
- 使用 `docker compose --profile local-mongo up -d` 启动同机 MongoDB 时会自动执行；
- 对接外部空白 MongoDB 时，可直接手动执行：`mongosh "<MONGO_URI>" deploy/mongo-init.js`。

脚本核心内容（与 `deploy/mongo-init.js` 保持一致）：

```javascript
const db = db.getSiblingDB("perf_db");

db.createCollection("perf_latency");

// 创建 4 个内置视图
db.createView("table_acg_single_instance_latency", "perf_latency", [
  { $match: { node_count: 1 } }
]);
db.createView("table_acg_cluster_instance_latency", "perf_latency", [
  { $match: { node_count: { $gt: 1 } } }
]);
db.createView("table_acg_single_instance_latency_baseline", "perf_latency", [
  { $match: { node_count: 1, baseline: true } }
]);
db.createView("table_acg_cluster_instance_latency_baseline", "perf_latency", [
  { $match: { node_count: { $gt: 1 }, baseline: true } }
]);

// 创建 6 个索引
db.perf_latency.createIndex(
  { execution_id: 1, testcaseID: 1, concurrency: 1 },
  { name: "uniq_exec_case_conc", unique: true }
);
db.perf_latency.createIndex(
  { run_id: 1, concurrency: 1 },
  { name: "idx_run_conc" }
);
db.perf_latency.createIndex(
  { hw_info_id: 1, testcaseID: 1, node_count: 1, concurrency: 1, run_started_at: -1 },
  { name: "idx_baseline", partialFilterExpression: { baseline: true } }
);
db.perf_latency.createIndex(
  { testcaseID: 1, node_count: 1, P90_TTFT: 1 },
  { name: "idx_slo_ttft" }
);
db.perf_latency.createIndex(
  { hw_info_id: 1, testcaseID: 1, run_started_at: -1 },
  { name: "idx_env_trend" }
);
db.perf_latency.createIndex(
  { run_started_at: -1 },
  { name: "idx_run_started_at" }
);
```
