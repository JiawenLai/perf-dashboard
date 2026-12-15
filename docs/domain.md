# 业务概念与计算口径

本文档记录项目中的核心业务规则，对应代码实现位于 `backend/app/modules/analytics/service.py`、`backend/app/modules/analytics/router.py`、`backend/app/core/metrics.py` 和 `frontend/src/modules/analytics/utils/scenario.ts`。

## 核心概念

- **压测轮次（Run / `run_id`）**：一次完整的压测任务集合，内部可能包含多条曲线、多个场景和多个并发点。若文档的 `run_id` 缺失或为 `null`，系统会回退使用 `execution_id` 作为轮次键。
- **性能曲线（Series / `series_key`）**：按 `{execution_id}::{testcaseID}` 分组，内部点按 `concurrency` 升序排列。
- **部署拓扑（Topology）**：
  - `node_count == 1` → `single`（前端展示为 `单机`）
  - `node_count > 1` → `cluster({node_count}N)`（前端展示为 `{N}节点集群`）
  - 若同一轮次下包含多种 `node_count`，前端展示为 `混合拓扑`；后端在做基线替换判定时，仅当该轮次**所有**记录均满足 `node_count == 1` 才视为单机，否则按集群处理。
- **场景分类（Scenario，见 `frontend/src/modules/analytics/utils/scenario.ts`）**：
  - `direct`（直连 Mock）：`access_path === "direct"` 或 `router_type === "direct"`
  - `aggregate`（聚合路由）：`router_type === "aggregate"`
  - `semantic`（语义路由）：`router_type === "semantic"`
  - `other`（其他类型）：不满足上述条件的记录

## SLO 达标判定规则

单条记录判定（`normalize_record`）：
1. `slo_ttft_passed`：`P90_TTFT <= slo.p90_ttft_ms`（仅当两个值均非空时评估）。
2. `slo_success_passed`：`success_rate >= slo.success_rate_min`（仅当两个值均非空时评估）。
3. `slo_passed`：
   - 所有已评估的检查项全部通过 → `True`
   - 任意已评估的检查项不通过 → `False`
   - 缺失 `slo` 配置或两项均无法评估 → `None`（界面展示为 `N/A`）

汇总指标计算（`RecordsSummary`）：
- `slo_pass_rate = slo_pass_count / len(已评估记录)`（`slo_passed is None` 的记录不计入分母）。

## 基线标注与互斥规则

实现位于 `PATCH /api/v1/runs/{run_id}/baseline`：
1. **版本号校验**：将轮次标记为 `baseline = true` 时，该轮次必须包含至少一个非空 `version` 字段，否则返回 `HTTP 422`。有效版本号取 `sorted(versions)[-1]`。
2. **更新范围**：批量更新该轮次下全部匹配文档的 `baseline` 字段（匹配 `run_id == {run_id}`，或 `run_id` 为空/缺失且 `execution_id == {run_id}`）。
3. **同版本同拓扑互斥（`replace_existing`，默认 `true`）**：当设置 `baseline = true` 时，自动清除**其他轮次**中具有相同 `version` 且相同拓扑（同为 `node_count == 1`，或同为 `node_count > 1`）的 `baseline` 标记（置为 `false`）。取消基线（`baseline = false`）时不影响其他轮次。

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
  1. **版本迭代对比**：以基线曲线为基准，匹配相同 `testcase_id` 与 `node_count` 的最多 3 条非基线曲线。
  2. **网关开销评估**：以 `direct` 直连曲线为基准，匹配相同 `version`、`node_count`、`token_ratio` 的最多 2 条 `gateway` 曲线。
  3. **跨基线对比**：当存在 `>= 2` 条基线曲线时，以第 1 条基线对比其余最多 3 条基线。
- **网关开销（`computeGatewayOverheads`，位于 `frontend/src/modules/analytics/utils/scenario.ts`）**：
  - 将 `aggregate` / `semantic` 记录与相同 `(node_count, token_ratio, concurrency)` 下的 `direct` 记录配对，计算平均 TTFT 额外耗时（ms 与 %）以及吞吐变化百分比。
