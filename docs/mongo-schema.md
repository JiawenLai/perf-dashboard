# MongoDB 数据结构（`perf_db`）

压测结果使用两张核心表和按需加载的 Parquet 文件。团队标记单独保存。

## 集合与持久化文件布局

| 层次 | 名称 / 路径 | 职责 |
| :--- | :--- | :--- |
| **轮次主表** | `perf_runs` | 1 轮压测 = 1 文档；保存 `build_info`（产品/版本/构建时间/Git 分支与 Commit）、`deploy_mode`（`single` 单节点 \| `cluster` 3节点集群）、`is_baseline`、`test_mode`、`env`（硬件与软件档案）、`slo`（全轮统一阈值，保留历史按规格配置）及起止时间 |
| **压测点明细表** | `perf_benchmarks` | 1 个测试点 = 1 文档；保存路由与算法、数值化负载档位、时间窗口、成功/失败/取消计数、与 `perf-benchmark` 对齐的核心性能指标、`acg_lifecycle_us`（`req_to_mock: I1-O0` & `resp_to_perf: O3-I2`）、ACG 运行期动态资源监控、错误分布、10s 时序分桶 `time_buckets`、3 节点均衡 `by_node` 与冷文件相对路径 `trace_file` |
| **团队标记** | `report_focus` | 首次关注时创建。每轮一个文档，使用复合 `_id: {version, run_id}` 和内置唯一索引，`benchmark_ids` 为关注档位 ID 数组 |
| **全量单请求持久化** | `data/traces/<run_id>/<benchmark_id>.parquet` | 持久化保存在 `perf-platform` 服务器数据卷（Zstd 压缩 Parquet，同时兼容 `.jsonl.gz`）；表里仅存相对路径 `trace_file.path`，前端点开单请求明细时由后端 DuckDB 实时按需检索分页 |

> 轮次总览列表（`GET /api/v1/runs?page=...&include_stats=false`）**仅查 `perf_runs` 单表**（零关联 `perf_benchmarks`）；下钻报告、2D 热力矩阵与趋势对比查询对 `perf_benchmarks` 自动投影 `{ time_buckets: 0, by_node: 0 }`，不拉取大数组，也不扫描磁盘 Parquet 文件。

## 读写权限边界

- **上游写入方**（压测完成后的持久化/入库流程）：写入 `perf_runs`、`perf_benchmarks`，并将全量单请求 Parquet 文件持久化同步至 `TRACE_STORAGE_DIR`。
- **本平台分析模块（`perf-platform` / `analytics`）**：
  - **读取** `perf_runs`、`perf_benchmarks` 及 `TRACE_STORAGE_DIR` 下的持久化追踪文件。
  - **唯一写入操作**：通过 `PATCH /api/v1/runs/{run_id}/baseline` 原子更新 `perf_runs` 文档的 `is_baseline` 布尔字段（同 `build_info.version` + `deploy_mode` 互斥替换）。

- **团队关注模块（`focus`）** 仅写入 `report_focus`。标记使用 `$addToSet`，取消使用 `$pull`，均以版本和轮次匹配单个文档。取消最后一项后数组为空。部署账号需有该集合的读、插入、更新权限。

## 实体层级与唯一约束

```text
perf_runs.run_id（唯一约束：uniq_run_id）
  └── (run_id, testcase_id)  ──► series_key = "{run_id}::{testcase_id}"（一条并发扩展曲线）
        └── workload.concurrency ──► 单条 perf_benchmarks 文档（唯一约束：uniq_run_case_conc / uniq_benchmark_id）
              └── trace_file.path ──► 服务器持久化 .parquet（Zstd）全量单请求 16 时间戳明细
```

## 表 1：`perf_runs` 字段说明

| 字段路径 | 类型 | 说明 |
| :--- | :--- | :--- |
| `run_id` | `string` (unique) | 轮次唯一 ID |
| `build_info` | `object` | `{ product, version, build_time, git_branch, git_commit_id }` |
| `deploy_mode` | `enum` | 仅两值：`"single"`（单节点）\| `"cluster"`（3节点集群） |
| `is_baseline` | `bool` | 版本+部署形态基线开关（权威字段） |
| `test_mode` / `mode_config` | `string` / `object` | 测试模式（当前 `"step_steady"`，预留未来新压测方式）及窗口配置 `{ ramp_up_s, steady_s, cooldown_s }` |
| `env` | `object` | 统一环境档案：`{ hw_info_id, testbed_id, hardware: {...}, software: {...} }` |
| `slo` | `object` | 本轮 SLO 策略（统一读取 `default`，历史 `by_input` 不参与判定。经 ACG 网关消耗 P90 上限 + 成功率下限）：`{ tier, default: { p90_acg_overhead_ms, success_rate_min }, by_input: { "1K:1K": {...}, "300K:1K": {...} } }` |
| `started_at` / `finished_at` | `ISODate` | 本轮压测起止时间 |

## 表 2：`perf_benchmarks` 字段说明

| 字段路径 | 类型 | 说明 |
| :--- | :--- | :--- |
| `benchmark_id` | `string` (unique) | 压测点短唯一 ID |
| `run_id` / `testcase_id` | `string` | 所属轮次与用例标识 |
| `routing` | `object` | `{ access_path ("direct"\|"gateway"), router_type ("direct"\|"aggregate"\|"semantic"), algorithm (如 round_robin / least_conn / embedding_cosine), config: {} }` |
| `workload` | `object` | `{ input_tokens (int), output_tokens (int), label ("1K:1K"\|"70K:1K"\|"300K:1K"), concurrency (int) }` |
| `window` | `object` | `{ started_at, finished_at, duration_s, steady_start_s, steady_end_s }` |
| `counts` | `object` | 可追溯请求计数：`{ total, succeeded, failed, cancelled, success_rate }` |
| `metrics` | `object` | 严格对齐 `perf-benchmark` 原生支持：`ttft_ms` (`mean/p50/p90/p95/p99/max`)、`e2el_ms` (`mean/p50/p90/p99`)、`tpot_ms` (`mean/p50/p90/p99`)、`itl_ms` (`mean/p50/p90/p99/max`)、`throughput` (`total_tok_s / completion_tok_s / prompt_tok_s / per_req_tok_s / rps`) |
| `acg_lifecycle_us` | `object \| null` | 直连 Mock 为 `null`；含两段核心网关耗时（每段 `{ mean, p50, p90, p99 }`，µs）：`req_to_mock`（`I1 - O0`，请求过 ACG 到 Mock）、`resp_to_perf`（`O3 - I2`，响应过 ACG 到 Perf） |
| `resources` | `object` | 压测该并发期间从被测 ACG 产品采集的动态资源快照：`{ cpu_avg_pct, cpu_peak_pct, mem_peak_mb, net_in_mbps, net_out_mbps, active_fds_peak }` |
| `errors` | `object` | `{ dist: Record<string, int>, details: Array<{ code, msg }> }` |
| `time_buckets[]` | `array` | 10s 粒度爬坡/稳态/收尾时序分桶（列表查询投影排除，点开下钻才加载） |
| `by_node[]` | `array` | 3 节点集群各节点均衡对比（列表查询投影排除） |
| `trace_file` | `object \| null` | 全量单请求持久化文件相对路径指针：`{ path, format: "parquet", total_count, size_bytes, sha256? }` |
| `extra` | `object` | 未来扩展压测模式的专属指标保留位 |

## 索引清单（6 个）

- `perf_runs`：`uniq_run_id` (`{ run_id: 1 }`)、`idx_run_version_mode_baseline` (`{ "build_info.version": 1, deploy_mode: 1, is_baseline: 1 }`)、`idx_run_started_at` (`{ started_at: -1 }`)
- `perf_benchmarks`：`uniq_benchmark_id` (`{ benchmark_id: 1 }`)、`uniq_run_case_conc` (`{ run_id: 1, testcase_id: 1, "workload.concurrency": 1 }`)、`idx_run_matrix` (`{ run_id: 1, "routing.router_type": 1, "routing.algorithm": 1, "workload.input_tokens": 1, "workload.concurrency": 1 }`)

## 初始化与数据导入脚本

- 建表与索引：[`deploy/mongo-init.js`](../deploy/mongo-init.js)
- **真实压测数据导入（当前数据口径）**：[`deploy/import_real_runs.py`](../deploy/import_real_runs.py)
  - `build` 读取产品构建信息，生成 `manifest.json`、`perf_runs.json`、`perf_benchmarks.jsonl` 与 `traces/<run_id>/<benchmark_id>.parquet`。新轮次 ID 由产品、版本、部署形态、数据集名和矩阵开始时间生成。工况 ID 还包含场景和并发数。旧版 5 轮沿用原 ID。
  - `import --dry-run` 仅预检。正式导入按 `run_id`、`benchmark_id` 与工况组合唯一键检查重复。新轮次的 `is_baseline` 初始化为 `false`，已有轮次保留人工标记和原始信息，补录新工况时仅将结束时间向后延长。已有工况不会被替换。
  - 新包在 `trace_file.sha256` 中记录文件摘要。旧包没有摘要时导入端现场计算。校验通过后在同目录临时文件上完成复制，使用硬链接发布，保留已有文件。详见[增量导入流程](deployment.md#构建预检和写入)。
  - 原始导入样本为 5 轮 / 270 个压测点：`run-20261213-direct`（单节点直连 Mock，30 点）、`run-20261214-cluster-r1` / `run-20261214-cluster-r2`（3 节点集群 aggregate+semantic，各 60 点）、`run-20261215-single137-r1` / `run-20261215-single137-r2`（单节点 aggregate+semantic，各 60 点）；路由算法 aggregate=`round_robin`、semantic=`cost_first`、直连无算法。
  - 口径：指标、计数与单请求轨迹均只保留各压测点的 **hold 窗口**（爬坡 20s 后持续 60s）；`time_buckets` 也只覆盖 hold 窗口且 `phase="steady"`；原始结果缺少运行期资源监控、节点名与逐请求 ITL P99，`resources` / `by_node` / `itl_p99_us` 等对应字段为 `null` 或空数组，不做伪造。
- 演示/联调数据（可选，非当前线上数据）：[`deploy/mongo-seed.js`](../deploy/mongo-seed.js) 导入 28 轮 / 523 个压测点；[`deploy/generate_demo_traces.py`](../deploy/generate_demo_traces.py) 生成匹配的 Zstd Parquet 全量追踪文件。`backend/tests/test_api.py` 覆盖原始真实样本和多版本演示样本。
