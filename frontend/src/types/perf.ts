export type DataScope =
  | 'all'
  | 'single'
  | 'cluster'
  | 'single_baseline'
  | 'cluster_baseline'

export interface SloConfig {
  tier: string | null
  p90_ttft_ms: number | null
  success_rate_min: number | null
}

export interface ResourceMetrics {
  cpu_avg_pct: number | null
  mem_peak_mb: number | null
}

export interface ErrorInfo {
  dist: Record<string, number>
  details: Array<Record<string, unknown>>
}

export interface PerfRecord {
  id: string
  series_key: string
  execution_id: string
  run_id: string | null
  testcase_id: string
  concurrency: number
  node_count: number
  topology: string
  baseline: boolean
  version: string | null
  date_version: string | null
  product_type: string | null
  cpu_type: string | null
  access_path: string | null
  router_type: string | null
  token_ratio: string | null
  hw_info_id: string | null
  model: string | null
  engine: string | null
  gateway_ver: string | null
  mean_ttft: number | null
  p90_ttft: number | null
  mean_throughput: number | null
  throughput: number | null
  mean_e2el: number | null
  p90_e2el: number | null
  success_rate: number | null
  slo: SloConfig | null
  slo_ttft_passed: boolean | null
  slo_success_passed: boolean | null
  slo_passed: boolean | null
  sample_count: number | null
  duration_s: number | null
  resource_metrics: ResourceMetrics
  errors: ErrorInfo
  error_count: number
  env_key_hardware_config: Record<string, unknown>
  env_key_software_config: Record<string, unknown>
  run_started_at: string | null
  run_finished_at: string | null
}

export interface PerfSeries {
  series_key: string
  label: string
  short_label: string
  execution_id: string
  run_id: string | null
  testcase_id: string
  baseline: boolean
  version: string | null
  date_version: string | null
  node_count: number
  topology: string
  product_type: string | null
  access_path: string | null
  router_type: string | null
  token_ratio: string | null
  hw_info_id: string | null
  model: string | null
  engine: string | null
  slo: SloConfig | null
  run_started_at: string | null
  concurrencies: number[]
  point_count: number
  slo_pass_count: number
  min_p90_ttft: number | null
  max_throughput: number | null
  min_success_rate: number | null
  total_errors: number
  points: PerfRecord[]
}

export interface RecordsSummary {
  total_records: number
  series_count: number
  baseline_records: number
  slo_pass_count: number
  slo_fail_count: number
  slo_pass_rate: number | null
  best_p90_ttft: number | null
  avg_p90_ttft: number | null
  max_throughput: number | null
  avg_success_rate: number | null
  total_errors: number
}

export interface RecordsResponse {
  scope: DataScope
  total: number
  summary: RecordsSummary
  records: PerfRecord[]
  series: PerfSeries[]
}

export interface FilterFacetsResponse {
  scope: DataScope
  scope_counts: Record<DataScope, number>
  versions: string[]
  date_versions: string[]
  access_paths: string[]
  router_types: string[]
  token_ratios: string[]
  product_types: string[]
  testcase_ids: string[]
  hw_info_ids: string[]
  models: string[]
  engines: string[]
  run_ids: string[]
  concurrencies: number[]
  node_counts: number[]
  concurrency_min: number | null
  concurrency_max: number | null
  date_min: string | null
  date_max: string | null
}

export interface ExplorerFilterState {
  scope: DataScope
  baseline: 'all' | 'true' | 'false'
  runIds: string[]
  versions: string[]
  accessPaths: string[]
  routerTypes: string[]
  tokenRatios: string[]
  productTypes: string[]
  testcaseIds: string[]
  hwInfoIds: string[]
  models: string[]
  concurrencies: number[]
  concurrencyMin: string
  concurrencyMax: string
  sloStatus: 'all' | 'passed' | 'failed'
  hasErrors: 'all' | 'true' | 'false'
  dateFrom: string
  dateTo: string
  keyword: string
  sortBy: string
  sortOrder: 'asc' | 'desc'
}

export interface ComparePreset {
  id: string
  title: string
  description: string
  baseline_key: string
  target_keys: string[]
}

export interface SeriesListResponse {
  series: PerfSeries[]
  presets: ComparePreset[]
}

export interface RunSummary {
  run_id: string
  versions: string[]
  primary_version: string | null
  date_versions: string[]
  primary_date_version: string | null
  baseline: boolean
  topologies: string[]
  node_counts: number[]
  testcase_ids: string[]
  models: string[]
  access_paths: string[]
  router_types: string[]
  token_ratios: string[]
  concurrencies: number[]
  record_count: number
  series_count: number
  slo_pass_count: number
  slo_fail_count: number
  best_p90_ttft: number | null
  max_throughput: number | null
  total_errors: number
  run_started_at: string | null
  series_keys: string[]
}

export interface RunListResponse {
  runs: RunSummary[]
  baseline_versions: string[]
}

export interface SetRunBaselineResponse {
  run_id: string
  baseline: boolean
  version: string | null
  topology: string
  updated_count: number
  replaced_run_ids: string[]
  replaced_count: number
}

export interface MetricDelta {
  baseline: number | null
  target: number | null
  abs_delta: number | null
  pct_delta: number | null
  improved: boolean | null
}

export interface TargetConcurrencyDiff {
  target_key: string
  target_label: string
  p90_ttft: MetricDelta
  mean_ttft: MetricDelta
  throughput: MetricDelta
  mean_throughput: MetricDelta
  p90_e2el: MetricDelta
  mean_e2el: MetricDelta
  success_rate: MetricDelta
  cpu_avg_pct: MetricDelta
  mem_peak_mb: MetricDelta
  error_count: MetricDelta
  baseline_slo_passed: boolean | null
  target_slo_passed: boolean | null
  slo_transition: string
}

export interface ConcurrencyDiffRow {
  concurrency: number
  shared_with_baseline: boolean
  baseline_point: PerfRecord | null
  target_points: Record<string, PerfRecord | null>
  diffs: Record<string, TargetConcurrencyDiff>
}

export interface TargetComparisonSummary {
  target_key: string
  target_label: string
  shared_concurrencies: number[]
  avg_p90_ttft_pct_delta: number | null
  avg_mean_ttft_pct_delta: number | null
  avg_throughput_pct_delta: number | null
  avg_p90_e2el_pct_delta: number | null
  avg_success_rate_delta: number | null
  baseline_slo_pass_count: number
  target_slo_pass_count: number
  slo_recovered_count: number
  slo_regressed_count: number
  verdict: 'improved' | 'regressed' | 'mixed' | 'neutral'
}

export interface CompareResponse {
  baseline: PerfSeries
  targets: PerfSeries[]
  summaries: TargetComparisonSummary[]
  all_concurrencies: number[]
  shared_concurrencies: number[]
  diff_rows: ConcurrencyDiffRow[]
}

export interface HealthResponse {
  status: string
  mongodb_connected: boolean
  database: string
  counts: Record<string, number>
}
