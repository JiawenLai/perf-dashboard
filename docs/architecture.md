# Architecture Overview

## Data Flow

```text
MongoDB (perf_db)
  ├── perf_latency (collection)
  ├── table_acg_single_instance_latency (view)
  ├── table_acg_cluster_instance_latency (view)
  ├── table_acg_single_instance_latency_baseline (view)
  └── table_acg_cluster_instance_latency_baseline (view)
        │
        ▼  PyMongo Async (AsyncMongoClient)
FastAPI Backend (backend/app/)
  ├── repositories/  MongoDB filter builders & aggregation pipelines
  ├── services/      SLO evaluation, series grouping, baseline diff math
  ├── schemas/       Pydantic v2 response & query models
  └── api/v1/        REST endpoints under /api/v1
        │
        ▼  JSON over HTTP (Vite proxy /api -> :8000 in dev)
Vue 3 SPA (frontend/src/)
  ├── features/explorer/  Multi-dimensional filtering, scaling charts, detail drawer
  └── features/compare/   Multi-series baseline comparison, KPI deltas, diff matrix
```

## REST API Surface (`/api/v1`)

| Method & Path | Purpose |
| :--- | :--- |
| `GET /api/v1/health` | Service + MongoDB ping status and document counts across views |
| `GET /api/v1/filters` | Distinct filter facets (versions, testcases, models, access paths, etc.) and min/max concurrency |
| `GET /api/v1/records` | Filtered latency records, aggregated summary KPIs, and grouped series for charts |
| `GET /api/v1/series` | List of selectable benchmark series (`execution_id` + `testcaseID`) with metadata for comparison pickers |
| `POST /api/v1/compare` | Compare a reference baseline series against 1–3 target series, aligned by concurrency with delta & SLO transitions |

## SLO & Improvement Semantics

- **SLO Pass**: `P90_TTFT <= slo.p90_ttft_ms` AND `success_rate >= slo.success_rate_min` (when thresholds are present).
- **Lower-is-better metrics**: `mean_TTFT`, `P90_TTFT`, `mean_E2EL`, `P90_E2EL`, `cpu_avg_pct`, `mem_peak_mb`, `error_count`. Negative delta = improvement.
- **Higher-is-better metrics**: `throughput`, `mean_throughput`, `success_rate`. Positive delta = improvement.
