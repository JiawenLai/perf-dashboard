from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from app.core.platform_schemas import HealthResponse


class VersionCatalog(BaseModel):
    versions: list[str]
    run_version: str | None = None


class VersionCounts(BaseModel):
    runs: int
    benchmarks: int


class DataScope(StrEnum):
    ALL = "all"
    SINGLE = "single"
    CLUSTER = "cluster"
    SINGLE_BASELINE = "single_baseline"
    CLUSTER_BASELINE = "cluster_baseline"


class BuildInfo(BaseModel):
    product: str = "ACG"
    version: str | None = None
    build_time: str | None = None
    git_branch: str | None = None
    git_commit_id: str | None = None


class RunEnvInfo(BaseModel):
    hw_info_id: str | None = None
    testbed_id: str | None = None
    hardware: dict[str, Any] = Field(default_factory=dict)
    software: dict[str, Any] = Field(default_factory=dict)


class SloConfig(BaseModel):
    tier: str | None = None
    p90_acg_overhead_ms: float | None = None
    success_rate_min: float | None = None


class RunSloPolicy(BaseModel):
    tier: str | None = None
    default: SloConfig = Field(default_factory=SloConfig)
    by_input: dict[str, SloConfig] = Field(default_factory=dict)


class RequestCounts(BaseModel):
    total: int = 0
    succeeded: int = 0
    failed: int = 0
    cancelled: int = 0
    success_rate: float | None = None


class AcgPhaseStats(BaseModel):
    mean: float | None = None
    p50: float | None = None
    p90: float | None = None
    p99: float | None = None


class AcgLifecycleUs(BaseModel):
    req_to_mock: AcgPhaseStats | None = None  # I1 - O0
    resp_to_perf: AcgPhaseStats | None = None  # O3 - I2


class ResourceMetrics(BaseModel):
    cpu_avg_pct: float | None = None
    cpu_peak_pct: float | None = None
    mem_peak_mb: float | None = None
    net_in_mbps: float | None = None
    net_out_mbps: float | None = None
    active_fds_peak: int | None = None


class ErrorInfo(BaseModel):
    dist: dict[str, int] = Field(default_factory=dict)
    details: list[dict[str, Any]] = Field(default_factory=list)


class SteadyWindowInfo(BaseModel):
    steady_start_s: float | None = None
    steady_end_s: float | None = None


class TraceFileInfo(BaseModel):
    path: str
    format: str = "parquet"
    total_count: int = 0
    size_bytes: int = 0
    available: bool = False


class PerfRecord(BaseModel):
    id: str
    benchmark_id: str
    series_key: str
    run_id: str
    testcase_id: str
    concurrency: int
    deploy_mode: str = "single"  # "single" | "cluster" (3-node)
    node_count: int = 1
    topology: str = "single"
    baseline: bool = False
    build_info: BuildInfo = Field(default_factory=BuildInfo)
    version: str | None = None
    access_path: str | None = None
    router_type: str | None = None
    router_algorithm: str | None = None
    router_config: dict[str, Any] = Field(default_factory=dict)
    token_ratio: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    test_mode: str = "step_steady"
    mode_config: dict[str, Any] = Field(default_factory=dict)
    hw_info_id: str | None = None
    testbed_id: str | None = None
    model: str | None = None
    engine: str | None = None
    counts: RequestCounts = Field(default_factory=RequestCounts)
    mean_ttft: float | None = None
    p50_ttft: float | None = None
    p90_ttft: float | None = None
    p95_ttft: float | None = None
    p99_ttft: float | None = None
    max_ttft: float | None = None
    p99_p50_ratio: float | None = None
    mean_throughput: float | None = None
    throughput: float | None = None
    completion_tok_s: float | None = None
    prompt_tok_s: float | None = None
    rps: float | None = None
    mean_e2el: float | None = None
    p50_e2el: float | None = None
    p90_e2el: float | None = None
    p99_e2el: float | None = None
    mean_tpot: float | None = None
    p50_tpot: float | None = None
    p90_tpot: float | None = None
    p99_tpot: float | None = None
    mean_itl: float | None = None
    p50_itl: float | None = None
    p90_itl: float | None = None
    p99_itl: float | None = None
    max_itl: float | None = None
    success_rate: float | None = None
    slo: SloConfig | None = None
    slo_acg_passed: bool | None = None
    slo_success_passed: bool | None = None
    slo_passed: bool | None = None
    duration_s: float | None = None
    steady_window: SteadyWindowInfo | None = None
    p90_acg_overhead_ms: float | None = None
    acg_lifecycle_us: AcgLifecycleUs | None = None
    resource_metrics: ResourceMetrics = Field(default_factory=ResourceMetrics)
    errors: ErrorInfo = Field(default_factory=ErrorInfo)
    error_count: int = 0
    env: RunEnvInfo = Field(default_factory=RunEnvInfo)
    trace_file: TraceFileInfo | None = None
    run_started_at: datetime | None = None
    run_finished_at: datetime | None = None


class PerfSeries(BaseModel):
    series_key: str
    label: str
    short_label: str
    run_id: str
    testcase_id: str
    baseline: bool
    version: str | None = None
    build_info: BuildInfo = Field(default_factory=BuildInfo)
    deploy_mode: str = "single"
    node_count: int = 1
    topology: str = "single"
    access_path: str | None = None
    router_type: str | None = None
    router_algorithm: str | None = None
    token_ratio: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    test_mode: str = "step_steady"
    hw_info_id: str | None = None
    model: str | None = None
    engine: str | None = None
    slo: SloConfig | None = None
    run_started_at: datetime | None = None
    concurrencies: list[int] = Field(default_factory=list)
    point_count: int = 0
    slo_pass_count: int = 0
    min_p90_ttft: float | None = None
    max_throughput: float | None = None
    min_success_rate: float | None = None
    total_errors: int = 0
    points: list[PerfRecord] = Field(default_factory=list)


class RecordsSummary(BaseModel):
    total_records: int = 0
    series_count: int = 0
    baseline_records: int = 0
    slo_pass_count: int = 0
    slo_fail_count: int = 0
    slo_pass_rate: float | None = None
    best_p90_ttft: float | None = None
    avg_p90_ttft: float | None = None
    max_throughput: float | None = None
    avg_success_rate: float | None = None
    total_errors: int = 0


class RecordsResponse(BaseModel):
    scope: DataScope
    total: int
    summary: RecordsSummary
    records: list[PerfRecord]
    series: list[PerfSeries]


class FilterFacetsResponse(BaseModel):
    scope: DataScope
    scope_counts: dict[str, int]
    versions: list[str]
    access_paths: list[str]
    router_types: list[str]
    router_algorithms: list[str] = Field(default_factory=list)
    token_ratios: list[str]
    test_modes: list[str] = Field(default_factory=list)
    testcase_ids: list[str]
    hw_info_ids: list[str]
    models: list[str]
    engines: list[str]
    run_ids: list[str]
    concurrencies: list[int]
    deploy_modes: list[str] = Field(default_factory=list)
    concurrency_min: int | None = None
    concurrency_max: int | None = None
    date_min: datetime | None = None
    date_max: datetime | None = None


class ComparePreset(BaseModel):
    id: str
    title: str
    description: str
    baseline_key: str
    target_keys: list[str]


class SeriesListResponse(BaseModel):
    series: list[PerfSeries]
    presets: list[ComparePreset]


class CapacitySummaryItem(BaseModel):
    token_ratio: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    max_pass_concurrency: int | None = None
    max_tested_concurrency: int | None = None
    p90_ttft_at_max: float | None = None
    best_throughput: float | None = None


class RunSummary(BaseModel):
    run_id: str
    build_info: BuildInfo = Field(default_factory=BuildInfo)
    primary_version: str | None = None
    deploy_mode: str = "single"
    node_count: int = 1
    baseline: bool = False
    test_mode: str = "step_steady"
    mode_config: dict[str, Any] = Field(default_factory=dict)
    env: RunEnvInfo = Field(default_factory=RunEnvInfo)
    slo: RunSloPolicy | None = None
    testcase_ids: list[str] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    access_paths: list[str] = Field(default_factory=list)
    router_types: list[str] = Field(default_factory=list)
    router_algorithms: list[str] = Field(default_factory=list)
    token_ratios: list[str] = Field(default_factory=list)
    concurrencies: list[int] = Field(default_factory=list)
    capacity_summary: list[CapacitySummaryItem] = Field(default_factory=list)
    record_count: int = 0
    series_count: int = 0
    slo_pass_count: int = 0
    slo_fail_count: int = 0
    best_p90_ttft: float | None = None
    max_throughput: float | None = None
    total_errors: int = 0
    run_started_at: datetime | None = None
    run_finished_at: datetime | None = None
    duration_s: float | None = None
    series_keys: list[str] = Field(default_factory=list)


class RunListStats(BaseModel):
    total_runs: int = 0
    baseline_count: int = 0
    single_count: int = 0
    cluster_count: int = 0


class OverviewRun(BaseModel):
    run_id: str
    started_at: datetime | None
    product: str
    version: str | None
    deploy_mode: str
    test_mode: str
    benchmarks: int
    slo_passed: int
    slo_failed: int


class OverviewPeak(BaseModel):
    benchmark_id: str
    run_id: str
    version: str | None
    deploy_mode: str
    test_mode: str
    token_ratio: str | None
    concurrency: int
    rps: float


class OverviewPerformance(BaseModel):
    benchmarks: int = 0
    slo_passed: int = 0
    slo_failed: int = 0
    success_rate: float | None = None
    mean_ttft_ms: float | None = None
    mean_e2el_ms: float | None = None
    mean_gateway_ms: float | None = None
    mean_rps: float | None = None
    peak_rps: float | None = None


class OverviewTrendPoint(BaseModel):
    started_at: datetime
    slo_rate: float | None
    mean_ttft_ms: float | None
    mean_e2el_ms: float | None
    peak_rps: float | None


class OverviewResponse(BaseModel):
    stats: RunListStats
    baseline_versions: int
    test_modes: int
    benchmarks: int = 0
    requests: int = 0
    traces: int = 0
    recent: list[OverviewRun]
    performance: OverviewPerformance
    trend: list[OverviewTrendPoint]
    bucket_hours: int
    peak: OverviewPeak | None


class RunListResponse(BaseModel):
    runs: list[RunSummary]
    total: int = 0
    page: int = 1
    page_size: int = 20
    total_pages: int = 1
    baseline_versions: list[str] = Field(default_factory=list)
    available_versions: list[str] = Field(default_factory=list)
    available_test_modes: list[str] = Field(default_factory=list)
    stats: RunListStats = Field(default_factory=RunListStats)


class SetRunBaselineRequest(BaseModel):
    baseline: bool
    replace_existing: bool = True


class SetRunBaselineResponse(BaseModel):
    run_id: str
    baseline: bool
    version: str | None = None
    deploy_mode: str
    updated_count: int
    replaced_run_ids: list[str] = Field(default_factory=list)
    replaced_count: int = 0


class CompareRequest(BaseModel):
    baseline_key: str = Field(..., min_length=1)
    target_keys: list[str] = Field(..., min_length=1, max_length=3)


class MetricDelta(BaseModel):
    baseline: float | None = None
    target: float | None = None
    abs_delta: float | None = None
    pct_delta: float | None = None
    improved: bool | None = None


class TargetConcurrencyDiff(BaseModel):
    target_key: str
    target_label: str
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
    baseline_slo_passed: bool | None = None
    target_slo_passed: bool | None = None
    slo_transition: str


class ConcurrencyDiffRow(BaseModel):
    concurrency: int
    shared_with_baseline: bool
    baseline_point: PerfRecord | None = None
    target_points: dict[str, PerfRecord | None] = Field(default_factory=dict)
    diffs: dict[str, TargetConcurrencyDiff] = Field(default_factory=dict)


class TargetComparisonSummary(BaseModel):
    target_key: str
    target_label: str
    shared_concurrencies: list[int]
    avg_p90_ttft_pct_delta: float | None = None
    avg_mean_ttft_pct_delta: float | None = None
    avg_throughput_pct_delta: float | None = None
    avg_p90_e2el_pct_delta: float | None = None
    avg_success_rate_delta: float | None = None
    baseline_slo_pass_count: int = 0
    target_slo_pass_count: int = 0
    slo_recovered_count: int = 0
    slo_regressed_count: int = 0
    verdict: str


class CompareResponse(BaseModel):
    baseline: PerfSeries
    targets: list[PerfSeries]
    summaries: list[TargetComparisonSummary]
    all_concurrencies: list[int]
    shared_concurrencies: list[int]
    diff_rows: list[ConcurrencyDiffRow]


# --- On-Demand Benchmark Detail & Parquet/JSONL.gz Traces ---


class TimeBucketPoint(BaseModel):
    t_s: float
    phase: str = "steady"
    active_conc: int | None = None
    rps: float | None = None
    p50_ttft_ms: float | None = None
    p90_ttft_ms: float | None = None
    p99_ttft_ms: float | None = None
    p90_gw_ms: float | None = None
    err_cnt: int = 0
    cpu_pct: float | None = None
    mem_gb: float | None = None


class NodeBalanceStat(BaseModel):
    node_id: str
    req_count: int = 0
    req_share: float | None = None
    p90_ttft_ms: float | None = None
    p90_req_to_mock_ms: float | None = None
    p90_resp_to_perf_ms: float | None = None
    error_rate: float | None = None


class TraceNodes(BaseModel):
    loadgen: str | None = None
    outer: str | None = None
    inner: str | None = None
    mock: str | None = None


class TraceClientUs(BaseModel):
    ttft: int | None = None
    e2el: int | None = None
    itl_p99: int | None = None


class RequestTraceItem(BaseModel):
    req_id: str
    trace_id: str | None = None
    offset_s: float = 0.0
    phase: str = "steady"
    status: str = "ok"
    http_status: int | None = None
    error_msg: str | None = None
    nodes: TraceNodes = Field(default_factory=TraceNodes)
    client_us: TraceClientUs = Field(default_factory=TraceClientUs)
    req_to_mock_us: int | None = None
    resp_to_perf_us: int | None = None
    acg_us: dict[str, int | None] | None = None


class BenchmarkDetailResponse(BaseModel):
    benchmark_id: str
    run_id: str
    testcase_id: str
    concurrency: int
    has_detail: bool = True
    time_buckets: list[TimeBucketPoint] = Field(default_factory=list)
    by_node: list[NodeBalanceStat] = Field(default_factory=list)
    trace_file: TraceFileInfo | None = None


class TraceListResponse(BaseModel):
    benchmark_id: str
    format: str
    total: int
    page: int
    page_size: int
    has_more: bool
    items: list[RequestTraceItem] = Field(default_factory=list)


__all__ = [
    "AcgLifecycleUs",
    "AcgPhaseStats",
    "BenchmarkDetailResponse",
    "BuildInfo",
    "CapacitySummaryItem",
    "ComparePreset",
    "CompareRequest",
    "CompareResponse",
    "ConcurrencyDiffRow",
    "DataScope",
    "ErrorInfo",
    "FilterFacetsResponse",
    "HealthResponse",
    "MetricDelta",
    "NodeBalanceStat",
    "PerfRecord",
    "PerfSeries",
    "RecordsResponse",
    "RecordsSummary",
    "RequestCounts",
    "RequestTraceItem",
    "ResourceMetrics",
    "RunEnvInfo",
    "RunListResponse",
    "RunListStats",
    "RunSloPolicy",
    "RunSummary",
    "SeriesListResponse",
    "SetRunBaselineRequest",
    "SetRunBaselineResponse",
    "SloConfig",
    "SteadyWindowInfo",
    "TargetComparisonSummary",
    "TargetConcurrencyDiff",
    "TimeBucketPoint",
    "TraceClientUs",
    "TraceFileInfo",
    "TraceListResponse",
    "TraceNodes",
]
