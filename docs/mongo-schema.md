# MongoDB Schema (`perf_db`)

## Collections & Views

| Name | Type | Filter / Scope |
| :--- | :--- | :--- |
| `perf_latency` | Collection | All benchmark latency records |
| `table_acg_single_instance_latency` | View | `{ node_count: 1 }` |
| `table_acg_cluster_instance_latency` | View | `{ node_count: { $gt: 1 } }` |
| `table_acg_single_instance_latency_baseline` | View | `{ node_count: 1, baseline: true }` |
| `table_acg_cluster_instance_latency_baseline` | View | `{ node_count: { $gt: 1 }, baseline: true }` |

## Document Fields (`perf_latency`)

- **Identity & Grouping**: `execution_id`, `run_id`, `testcaseID`, `concurrency` (`int >= 1`), `node_count` (`int >= 1`), `hw_info_id`
- **Classification**: `baseline` (`bool`), `version`, `date_version`, `product_type`, `access_path` (`direct` | `gateway`), `router_type` (`semantic` | `aggregate` | `direct`), `token_ratio`, `cpu_type`
- **Core Metrics**:
  - `mean_TTFT`, `P90_TTFT` (ms) — `P90_TTFT` is primary SLO metric
  - `mean_E2EL`, `P90_E2EL` (ms)
  - `mean_throughput` (per-request tok/s), `throughput` (total tok/s)
  - `success_rate` (`0.0` ~ `1.0`)
- **SLO Definition**: `slo: { tier, p90_ttft_ms, success_rate_min }`
- **Environment**: `env_key_hardware_config`, `env_key_software_config` (`engine`, `model`, `cuda`, `gateway`, `gateway_ver`)
- **Extended Payload**: `custom: { sample_count, duration_s, run_finished_at, resource_metrics: { cpu_avg_pct, mem_peak_mb }, errors: { dist: Record<string, number>, details: Array<object> } }`
- **Timestamps**: `run_started_at` (ISODate)

## Existing Indexes

- `uniq_exec_case_conc`: `{ execution_id: 1, testcaseID: 1, concurrency: 1 }` (unique)
- `idx_run_conc`: `{ run_id: 1, concurrency: 1 }`
- `idx_baseline`: `{ hw_info_id: 1, testcaseID: 1, node_count: 1, concurrency: 1, run_started_at: -1 }` (partial `baseline: true`)
- `idx_slo_ttft`: `{ testcaseID: 1, node_count: 1, P90_TTFT: 1 }`
- `idx_env_trend`: `{ hw_info_id: 1, testcaseID: 1, run_started_at: -1 }`
- `idx_run_started_at`: `{ run_started_at: -1 }`
