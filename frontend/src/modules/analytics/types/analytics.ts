export type DataScope =
  | 'all'
  | 'single'
  | 'cluster'
  | 'single_baseline'
  | 'cluster_baseline'

export interface BuildInfo {
  product: string
  version: string | null
  build_time: string | null
  git_branch: string | null
  git_commit_id: string | null
}

export interface RunEnvInfo {
  hw_info_id: string | null
  testbed_id: string | null
  hardware: Record<string, unknown>
  software: Record<string, unknown>
}

export interface SloConfig {
  tier: string | null
  p90_acg_overhead_ms: number | null
  success_rate_min: number | null
}

export interface RunSloPolicy {
  tier: string | null
  default: SloConfig
  by_input: Record<string, SloConfig>
}

export interface RequestCounts {
  total: number
  succeeded: number
  failed: number
  cancelled: number
  success_rate: number | null
}

export interface AcgPhaseStats {
  mean: number | null
  p50: number | null
  p90: number | null
  p99: number | null
}

export interface AcgLifecycleUs {
  req_to_mock: AcgPhaseStats | null // I1 - O0
  resp_to_perf: AcgPhaseStats | null // O3 - I2
}

export interface ResourceMetrics {
  cpu_avg_pct: number | null
  cpu_peak_pct: number | null
  mem_peak_mb: number | null
  net_in_mbps: number | null
  net_out_mbps: number | null
  active_fds_peak: number | null
}

export interface ErrorInfo {
  dist: Record<string, number>
  details: Array<Record<string, unknown>>
}

export interface SteadyWindowInfo {
  steady_start_s: number | null
  steady_end_s: number | null
}

export interface TraceFileInfo {
  path: string
  format: string
  total_count: number
  size_bytes: number
  available: boolean
}

export interface PerfRecord {
  id: string
  benchmark_id: string
  series_key: string
  run_id: string
  testcase_id: string
  concurrency: number
  deploy_mode: 'single' | 'cluster' | string
  node_count: number
  topology: string
  baseline: boolean
  build_info: BuildInfo
  version: string | null
  access_path: string | null
  router_type: string | null
  router_algorithm: string | null
  router_config: Record<string, unknown>
  token_ratio: string | null
  input_tokens: number | null
  output_tokens: number | null
  test_mode: string
  mode_config: Record<string, unknown>
  hw_info_id: string | null
  testbed_id: string | null
  model: string | null
  engine: string | null
  counts: RequestCounts
  mean_ttft: number | null
  p50_ttft: number | null
  p90_ttft: number | null
  p95_ttft: number | null
  p99_ttft: number | null
  max_ttft: number | null
  p99_p50_ratio: number | null
  mean_throughput: number | null
  throughput: number | null
  completion_tok_s: number | null
  prompt_tok_s: number | null
  rps: number | null
  mean_e2el: number | null
  p50_e2el: number | null
  p90_e2el: number | null
  p99_e2el: number | null
  mean_tpot: number | null
  p50_tpot: number | null
  p90_tpot: number | null
  p99_tpot: number | null
  mean_itl: number | null
  p50_itl: number | null
  p90_itl: number | null
  p99_itl: number | null
  max_itl: number | null
  success_rate: number | null
  slo: SloConfig | null
  slo_acg_passed: boolean | null
  slo_success_passed: boolean | null
  slo_passed: boolean | null
  duration_s: number | null
  steady_window: SteadyWindowInfo | null
  p90_acg_overhead_ms: number | null
  acg_lifecycle_us: AcgLifecycleUs | null
  resource_metrics: ResourceMetrics
  errors: ErrorInfo
  error_count: number
  env: RunEnvInfo
  trace_file: TraceFileInfo | null
  run_started_at: string | null
  run_finished_at: string | null
}

export interface PerfSeries {
  series_key: string
  label: string
  short_label: string
  run_id: string
  testcase_id: string
  baseline: boolean
  version: string | null
  build_info: BuildInfo
  deploy_mode: 'single' | 'cluster' | string
  node_count: number
  topology: string
  access_path: string | null
  router_type: string | null
  router_algorithm: string | null
  token_ratio: string | null
  input_tokens: number | null
  output_tokens: number | null
  test_mode: string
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
  access_paths: string[]
  router_types: string[]
  router_algorithms: string[]
  token_ratios: string[]
  test_modes: string[]
  testcase_ids: string[]
  hw_info_ids: string[]
  models: string[]
  engines: string[]
  run_ids: string[]
  concurrencies: number[]
  deploy_modes: string[]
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
  routerAlgorithms: string[]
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

export interface CapacitySummaryItem {
  token_ratio: string
  input_tokens: number | null
  output_tokens: number | null
  max_pass_concurrency: number | null
  max_tested_concurrency: number | null
  p90_ttft_at_max: number | null
  best_throughput: number | null
}

export interface RunSummary {
  run_id: string
  build_info: BuildInfo
  primary_version: string | null
  deploy_mode: 'single' | 'cluster' | string
  node_count: number
  baseline: boolean
  test_mode: string
  mode_config: Record<string, unknown>
  env: RunEnvInfo
  slo: RunSloPolicy | null
  testcase_ids: string[]
  models: string[]
  access_paths: string[]
  router_types: string[]
  router_algorithms: string[]
  token_ratios: string[]
  concurrencies: number[]
  capacity_summary: CapacitySummaryItem[]
  record_count: number
  series_count: number
  slo_pass_count: number
  slo_fail_count: number
  best_p90_ttft: number | null
  max_throughput: number | null
  total_errors: number
  run_started_at: string | null
  run_finished_at: string | null
  duration_s: number | null
  series_keys: string[]
}

export interface RunListStats {
  total_runs: number
  baseline_count: number
  single_count: number
  cluster_count: number
}

export interface RunListResponse {
  runs: RunSummary[]
  total: number
  page: number
  page_size: number
  total_pages: number
  baseline_versions: string[]
  available_versions: string[]
  available_test_modes: string[]
  stats: RunListStats
}

export interface SetRunBaselineResponse {
  run_id: string
  baseline: boolean
  version: string | null
  deploy_mode: string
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

export interface TimeBucketPoint {
  t_s: number
  phase: 'ramp_up' | 'steady' | 'cooldown' | string
  active_conc: number | null
  rps: number | null
  p50_ttft_ms: number | null
  p90_ttft_ms: number | null
  p99_ttft_ms: number | null
  p90_gw_ms: number | null
  err_cnt: number
  cpu_pct: number | null
  mem_gb: number | null
}

export interface NodeBalanceStat {
  node_id: string
  req_count: number
  req_share: number | null
  p90_ttft_ms: number | null
  p90_req_to_mock_ms: number | null
  p90_resp_to_perf_ms: number | null
  error_rate: number | null
}

export interface TraceNodes {
  loadgen: string | null
  outer: string | null
  inner: string | null
  mock: string | null
}

export interface TraceClientUs {
  ttft: number | null
  e2el: number | null
  itl_p99: number | null
}

export interface RequestTraceItem {
  req_id: string
  trace_id: string | null
  offset_s: number
  phase: string
  status: string
  http_status: number | null
  error_msg: string | null
  nodes: TraceNodes
  client_us: TraceClientUs
  req_to_mock_us: number | null
  resp_to_perf_us: number | null
  acg_us: Record<string, number | null> | null
}

export interface BenchmarkDetailResponse {
  benchmark_id: string
  run_id: string
  testcase_id: string
  concurrency: number
  has_detail: boolean
  time_buckets: TimeBucketPoint[]
  by_node: NodeBalanceStat[]
  trace_file: TraceFileInfo | null
}

export interface TraceListResponse {
  benchmark_id: string
  format: string
  total: number
  page: number
  page_size: number
  has_more: boolean
  items: RequestTraceItem[]
}

export type { HealthResponse } from '@/shared/types/platform'

export interface OverviewRun {
  run_id: string
  started_at: string | null
  product: string
  version: string | null
  deploy_mode: string
  test_mode: string
  benchmarks: number
  slo_passed: number
  slo_failed: number
}

export interface OverviewPerformance {
  benchmarks: number
  slo_passed: number
  slo_failed: number
  success_rate: number | null
  mean_ttft_ms: number | null
  mean_e2el_ms: number | null
  mean_gateway_ms: number | null
  mean_rps: number | null
  peak_rps: number | null
}

export interface OverviewTrendPoint {
  started_at: string
  slo_rate: number | null
  mean_ttft_ms: number | null
  mean_e2el_ms: number | null
  peak_rps: number | null
}

export interface OverviewPeak {
  benchmark_id: string
  run_id: string
  version: string | null
  deploy_mode: string
  test_mode: string
  token_ratio: string | null
  concurrency: number
  rps: number
}

export interface OverviewResponse {
  stats: RunListStats
  baseline_versions: number
  test_modes: number
  benchmarks: number
  requests: number
  traces: number
  recent: OverviewRun[]
  performance: OverviewPerformance
  trend: OverviewTrendPoint[]
  bucket_hours: number
  peak: OverviewPeak | null
}
