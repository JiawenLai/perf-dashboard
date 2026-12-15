from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from app.core.platform_schemas import HealthResponse


class DataScope(StrEnum):
    ALL = "all"
    SINGLE = "single"
    CLUSTER = "cluster"
    SINGLE_BASELINE = "single_baseline"
    CLUSTER_BASELINE = "cluster_baseline"


class SloConfig(BaseModel):
    tier: str | None = None
    p90_ttft_ms: float | None = None
    success_rate_min: float | None = None


class ResourceMetrics(BaseModel):
    cpu_avg_pct: float | None = None
    mem_peak_mb: float | None = None


class ErrorInfo(BaseModel):
    dist: dict[str, int] = Field(default_factory=dict)
    details: list[dict[str, Any]] = Field(default_factory=list)


class PerfRecord(BaseModel):
    id: str
    series_key: str
    execution_id: str
    run_id: str | None = None
    testcase_id: str
    concurrency: int
    node_count: int
    topology: str
    baseline: bool = False
    version: str | None = None
    date_version: str | None = None
    product_type: str | None = None
    cpu_type: str | None = None
    access_path: str | None = None
    router_type: str | None = None
    token_ratio: str | None = None
    hw_info_id: str | None = None
    model: str | None = None
    engine: str | None = None
    gateway_ver: str | None = None
    mean_ttft: float | None = None
    p90_ttft: float | None = None
    mean_throughput: float | None = None
    throughput: float | None = None
    mean_e2el: float | None = None
    p90_e2el: float | None = None
    success_rate: float | None = None
    slo: SloConfig | None = None
    slo_ttft_passed: bool | None = None
    slo_success_passed: bool | None = None
    slo_passed: bool | None = None
    sample_count: int | None = None
    duration_s: float | None = None
    resource_metrics: ResourceMetrics = Field(default_factory=ResourceMetrics)
    errors: ErrorInfo = Field(default_factory=ErrorInfo)
    error_count: int = 0
    env_key_hardware_config: dict[str, Any] = Field(default_factory=dict)
    env_key_software_config: dict[str, Any] = Field(default_factory=dict)
    run_started_at: datetime | None = None
    run_finished_at: datetime | None = None


class PerfSeries(BaseModel):
    series_key: str
    label: str
    short_label: str
    execution_id: str
    run_id: str | None = None
    testcase_id: str
    baseline: bool
    version: str | None = None
    date_version: str | None = None
    node_count: int
    topology: str
    product_type: str | None = None
    access_path: str | None = None
    router_type: str | None = None
    token_ratio: str | None = None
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
    date_versions: list[str]
    access_paths: list[str]
    router_types: list[str]
    token_ratios: list[str]
    product_types: list[str]
    testcase_ids: list[str]
    hw_info_ids: list[str]
    models: list[str]
    engines: list[str]
    run_ids: list[str]
    concurrencies: list[int]
    node_counts: list[int]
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


class RunSummary(BaseModel):
    run_id: str
    versions: list[str] = Field(default_factory=list)
    primary_version: str | None = None
    date_versions: list[str] = Field(default_factory=list)
    primary_date_version: str | None = None
    baseline: bool = False
    topologies: list[str] = Field(default_factory=list)
    node_counts: list[int] = Field(default_factory=list)
    testcase_ids: list[str] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    access_paths: list[str] = Field(default_factory=list)
    router_types: list[str] = Field(default_factory=list)
    token_ratios: list[str] = Field(default_factory=list)
    concurrencies: list[int] = Field(default_factory=list)
    record_count: int = 0
    series_count: int = 0
    slo_pass_count: int = 0
    slo_fail_count: int = 0
    best_p90_ttft: float | None = None
    max_throughput: float | None = None
    total_errors: int = 0
    run_started_at: datetime | None = None
    series_keys: list[str] = Field(default_factory=list)


class RunListResponse(BaseModel):
    runs: list[RunSummary]
    baseline_versions: list[str] = Field(default_factory=list)


class SetRunBaselineRequest(BaseModel):
    baseline: bool
    replace_existing: bool = True


class SetRunBaselineResponse(BaseModel):
    run_id: str
    baseline: bool
    version: str | None = None
    topology: str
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


__all__ = [
    "ComparePreset",
    "CompareRequest",
    "CompareResponse",
    "ConcurrencyDiffRow",
    "DataScope",
    "ErrorInfo",
    "FilterFacetsResponse",
    "HealthResponse",
    "MetricDelta",
    "PerfRecord",
    "PerfSeries",
    "RecordsResponse",
    "RecordsSummary",
    "ResourceMetrics",
    "RunListResponse",
    "RunSummary",
    "SeriesListResponse",
    "SetRunBaselineRequest",
    "SetRunBaselineResponse",
    "SloConfig",
    "TargetComparisonSummary",
    "TargetConcurrencyDiff",
]
