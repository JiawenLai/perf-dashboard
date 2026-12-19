# 业务概念与计算口径

本文档记录项目中的核心业务规则，对应代码实现位于 `backend/app/modules/analytics/service.py`、`backend/app/modules/analytics/router.py`、`backend/app/modules/analytics/trace_loader.py`、`backend/app/core/metrics.py`、`frontend/src/modules/analytics/utils/scenario.ts` 和 `frontend/src/modules/analytics/utils/acgLifecycle.ts`。

## 核心概念

- **压测轮次（Run / `run_id`，存储于 `perf_runs`）**：一次完整的压测任务集合，记录产品构建信息 `build_info`（`product` / `version` / `build_time` / `git_branch` / `git_commit_id`）、部署形态 `deploy_mode`、轮次基线标记 `is_baseline`、测试模式 `test_mode`、软硬件环境 `env` 以及轮次级 SLO 策略 `slo`。
- **压测工况点（Benchmark / `benchmark_id`，存储于 `perf_benchmarks`）**：同一轮次下某一组 `(routing, workload.input_tokens, workload.output_tokens, workload.concurrency)` 的聚合结果，唯一键为 `(run_id, testcase_id, workload.concurrency)`。
- **性能曲线（Series / `series_key`）**：按 `{run_id}::{testcase_id}` 分组，内部工况点按 `workload.concurrency` 升序排列。
- **部署形态（`deploy_mode`）**：产品仅区分两种形态，不再拆分为冗余的 `product_type / topology / node_count` 字段：
  - `single` → 单机（逻辑节点数 `1`，前端展示为 `单机`）
  - `cluster` → 3 节点集群（逻辑节点数 `3`，前端展示为 `3节点集群`）
- **路由与场景分类（`routing`，见 `frontend/src/modules/analytics/utils/scenario.ts`）**：
  - `direct`（直连 Mock）：`access_path === "direct"` 或 `router_type === "direct"`
  - `aggregate`（聚合路由）：`router_type === "aggregate"`，可细分 `algorithm`（如 `round_robin`、`least_conn`）
  - `semantic`（语义路由）：`router_type === "semantic"`，可细分 `algorithm`（如 `embedding_cosine` 等）
  - `other`（其他类型）：不满足上述条件的记录
- **输入输出规格（`token_ratio` / `workload.label`）**：格式如 `1K:1K`、`70K:1K`、`300K:1K`；前后端统一按数值大小排序（`1K < 70K < 300K`，避免按字符串字典序把 `300K` 排在 `70K` 前面）。

## 版本范围

- 顶栏单选版本，按 `perf_runs.build_info.version` 精确匹配。各版本按最近一轮的 `started_at` 降序排列，时间相同时按版本字符串升序排列。空版本不参与选择。
- 新访问默认最近压测的版本。刷新和分享链接沿用 URL 中的 `version`。没有版本参数的旧轮次、档位链接可按 `run_id` 定位版本。未知版本显示提示，由用户选择有效版本。
- 切换版本会清空已选轮次和分页位置，轮次列表保留部署形态、基线、时间范围与排序。从轮次或档位详情切换时返回轮次列表。
- 轮次对比默认同版本。主动选择跨版本对比后，基准 A 使用 `base_version`，目标 B 保持当前版本。基线页仅在「跨版本演进」汇总各版本已标记的基线。
- 版本筛选用于区分业务数据，不提供访问权限控制。`/api/v1/health` 继续报告数据库整体健康情况和集合总量。

## 工作台压测概览

- 顶部统计覆盖当前版本的全部轮次。请求数累加 `counts.total`，单请求轨迹数累加 `trace_file.total_count`（登记数量，未检查文件可用性）。基线轮次按当前版本已标记的轮次计数。
- 最近五轮按开始时间倒序显示，点击进入轮次详情。性能时间范围按轮次开始时间筛选，工作台默认最近七天。该范围只作用于性能指标与趋势。
- SLO 达标率为达标工况数除以已评估工况数，复用 `normalize_record`。请求成功率使用计数完整的工况，按总请求数加权。首字与端到端平均时延使用各工况的均值，按成功请求数加权。网关平均时延仅纳入网关转发与响应两段均有均值的工况，换算成毫秒后以成功请求数加权。
- 平均 QPS 为有上报值的工况 QPS 算术平均。峰值 QPS 为上述工况上报值的最大值，卡片标注对应场景并链接到工况详情。趋势基于轮次开始时间按 UTC 汇总，短跨度按小时，其余按天或多天。空范围显示空状态，缺失值显示占位符。
- 链路动效示意请求与响应方向。告警区显示监控待接入状态，待监控对接后展示实际告警。

## 数据详情与团队关注

- 报告矩阵按访问路径、路由类型、算法和输入输出规格分组，分别计算 SLO 达标率。无工况显示「未测试」，无有效判定时显示「未评估」。点击数值可定位该场景的全部数据。
- 并发趋势与轮次信息的最高达标档位按用例（`series_key`）分组。同一访问路径下若多个用例采用相同输入输出规格，图例和档位表会附上用例 ID。
- 数据详情默认按并发、输入输出规格、访问路径依次排列。并发列支持按并发数切换升降序，输入输出列支持按输入 Token 数及输出 Token 数切换升降序，缺失值排在最后。切换排序、筛选条件或每页条数时回到第一页。
- 数据详情的时延数据以 ms 为计算单位，展示时按数值大小换算为 µs、ms 或 s。
- **TTFT 损耗**按双层网关生命周期计算，单请求为 `(I1 - O0) + (O3 - I2)`。报告沿用平台的网关统计口径，展示两段耗时各自的 P90 之和 `(req_to_mock.p90 + resp_to_perf.p90) / 1000`（ms），复用 `p90_acg_overhead_ms`。该值与逐请求求和后再取 P90 的统计量有区别。直连或任一段 P90 缺失时显示「—」。
- 重点关注是同一平台团队共享的标记。所有访问该报告的成员均可添加和取消。关注状态在打开报告、窗口重新获得焦点或可见页面每隔 30 秒时同步。标记仅用于筛选，不改变原始结果、SLO 或基线状态。

## SLO 达标判定与最大合规并发

同一轮次的所有输入输出规格统一使用 `perf_runs.slo.default`，旧版扁平配置读取 `slo` 顶层阈值。历史 `by_input` 留在库中，不参与判定。轮次列表、报告、基线和对比均按统一标准实时计算。

1. 单工况点判定（`normalize_record`）：
   - **ACG 网关总消耗 P90（`p90_acg_overhead_ms`）**：由 `acg_lifecycle_us` 实时聚合计算 `(req_to_mock.p90 + resp_to_perf.p90) / 1000`（单位 ms）；直连 Mock 时为 `None`。
   - `slo_acg_passed`：`p90_acg_overhead_ms <= slo.p90_acg_overhead_ms`（仅当经过 ACG 且两个值均非空时评估；直连 Mock 不评估此项）。
   - `slo_success_passed`：`counts.success_rate >= slo.success_rate_min`（仅当两个值均非空时评估；同时保留 `counts.total / succeeded / failed / cancelled` 便于溯源）。
   - `slo_passed`：所有已评估检查项均通过 → `True`；任一不通过 → `False`；无可用检查项 → `None`（界面展示为 `N/A`）。
2. 汇总与动态容量计算：
   - `slo_pass_rate = slo_pass_count / len(已评估记录)`（`slo_passed is None` 不计入分母）。
   - `perf_runs` 不落库冗余的 `capacity_summary[]` / `totals`，由后端实时按 `(routing, token_ratio)` 聚合计算最大 SLO 合规并发（`max_compliant_concurrency`）及各轮次汇总统计。

## ACG 网关生命周期与单请求全量轨迹

1. **聚合级网关耗时（`perf_benchmarks.acg_lifecycle_us`，单位微秒 µs）**：
   - 直连 Mock 时为 `null`。
   - 经 ACG 网关时，聚合两段核心耗时（每段含 `mean / p50 / p90 / p99`）：
     - `req_to_mock`：`I1 - O0`（请求进入外侧网关到发出给上游 Mock）
     - `resp_to_perf`：`O3 - I2`（上游 Mock 返回响应到外侧网关写完给压测机）
2. **全量单请求 16 时间戳持久化与按需加载**：
   - 全量请求明细持久化在 `perf-platform` 服务端 `TRACE_STORAGE_DIR/<run_id>/<benchmark_id>.parquet`（Zstd 压缩 Parquet，同时兼容 `.jsonl.gz`），MongoDB 仅保存 `trace_file` 元信息（`path / format / total_count / size_bytes`）。
   - 前端打开详情抽屉并切到单请求 Tab 时，通过 `GET /api/v1/benchmarks/traces` 由后端 DuckDB 实时过滤/排序/分页读取，前端 `acgLifecycle.ts` 使用 `BigInt` 还原 16 个微秒级时间戳（`O0..O3 / OBF..OLL / I0..I3 / IBF..ILL`）并绘制单请求瀑布图。

## 基线标注与互斥规则

实现位于 `PATCH /api/v1/runs/{run_id}/baseline`（唯一允许修改既有压测结果的写操作）：

1. **版本号校验**：将轮次标记为 `baseline = true` 时，该轮次 `build_info.version` 必须非空，否则返回 `HTTP 422`。
2. **原子更新范围**：仅更新 `perf_runs` 中该轮次文档的 `is_baseline` 布尔字段（不再批量改写明细表，也不额外存储 `baseline_marked_at`）。
3. **同版本同部署形态互斥（`replace_existing`，默认 `true`）**：设置 `is_baseline = true` 时，自动清除**其他轮次**中相同 `build_info.version` 且相同 `deploy_mode`（同为 `single` 或同为 `cluster`）的 `is_baseline` 标记（置为 `false`）；取消基线（`false`）不影响其他轮次。

## 基线对比与 Verdict 判定规则

实现位于 `compare_series`（`backend/app/modules/analytics/service.py`，指标优劣方向由 `backend/app/core/metrics.py` 中的 `MetricProfile` 声明）：

- **并发对齐**：将 1 组基准曲线与 1~3 组目标曲线按 `concurrency` 精确对齐。
  - `all_concurrencies`：基准组与所有目标组并发点的并集。
  - `shared_concurrencies`：基准组与至少一个目标组共同拥有的并发点。
  - 仅在基准组与目标组**同时存在数据**的并发点计算差值。
- **指标优劣方向**：
  - **越低越好**（`improved = abs_delta < 0`）：`p90_ttft`、`mean_ttft`、`p90_e2el`、`mean_e2el`、`cpu_avg_pct`、`mem_peak_mb`、`error_count`。
  - **越高越好**（`improved = abs_delta > 0`）：`throughput`、`mean_throughput`、`success_rate`。
  - 变化百分比公式：`pct_delta = round(((target - baseline) / abs(baseline)) * 100, 2)`（若 `baseline == 0` 或任一值为空则为 `null`）。
  - `TargetComparisonSummary.avg_success_rate_delta` 以百分点表示（`abs_delta * 100`）。
- **SLO 状态迁移**：格式为 `{PASS|FAIL|N/A}->{PASS|FAIL|N/A}`；`FAIL->PASS` 计入 `slo_recovered_count`，`PASS->FAIL` 计入 `slo_regressed_count`。
- **综合结论（`verdict`）阈值**（基于重叠并发点上的 `avg_p90_ttft_pct_delta` 与 `avg_throughput_pct_delta`）：
  - 波动死区：`±1.0%`（`ttft_better < -1.0`、`ttft_worse > 1.0`、`tp_better > 1.0`、`tp_worse < -1.0`）。
  - `improved`：`(ttft_better and not tp_worse)` 或 `(tp_better and not ttft_worse)`。
  - `regressed`：`(ttft_worse and not tp_better)` 或 `(tp_worse and not ttft_better)`。
  - `mixed`：存在互相冲突的信号（如延迟降低但吞吐明显下降，或反之）。
  - `neutral`：无重叠并发点，或两项指标变化均在 `±1.0%` 以内。

## 自动对比预设与网关开销计算

- **自动预设（`build_compare_presets`）**：
  1. **版本迭代对比**：以基线曲线为基准，匹配相同 `testcase_id` 与 `deploy_mode` 的最多 3 条非基线曲线。
  2. **网关开销评估**：以 `direct` 直连曲线为基准，匹配相同 `version`、`deploy_mode`、`token_ratio` 的最多 2 条 `gateway` 曲线。
  3. **跨基线对比**：当存在 `>= 2` 条基线曲线时，以第 1 条基线对比其余最多 3 条基线。
- **网关开销（`computeGatewayOverheads`，位于 `frontend/src/modules/analytics/utils/scenario.ts`）**：
  - 将 `aggregate` / `semantic`（按路由类型+算法细分）记录与相同 `(deploy_mode, token_ratio, concurrency)` 下的 `direct` 记录配对，计算 P90/平均 TTFT 额外耗时（ms 与 %）以及吞吐变化百分比。
