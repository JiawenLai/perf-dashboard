import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.metrics import LLM_INFERENCE_PROFILE, MetricProfile
from app.modules.analytics.schemas import (
    AcgLifecycleUs,
    AcgPhaseStats,
    BenchmarkDetailResponse,
    BuildInfo,
    CapacitySummaryItem,
    ComparePreset,
    CompareResponse,
    ConcurrencyDiffRow,
    DataScope,
    ErrorInfo,
    FilterFacetsResponse,
    MetricDelta,
    NodeBalanceStat,
    OverviewPeak,
    OverviewPerformance,
    OverviewResponse,
    OverviewRun,
    OverviewTrendPoint,
    PerfRecord,
    PerfSeries,
    RecordsResponse,
    RecordsSummary,
    RequestCounts,
    ResourceMetrics,
    RunEnvInfo,
    RunListResponse,
    RunListStats,
    RunSloPolicy,
    RunSummary,
    SloConfig,
    SteadyWindowInfo,
    TargetComparisonSummary,
    TargetConcurrencyDiff,
    TimeBucketPoint,
    TraceFileInfo,
)
from app.modules.analytics.trace_loader import trace_file_exists

SERIES_KEY_SEP = "::"
_TOKEN_PART_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([kKmM])?\s*$")


def make_series_key(run_id: str, testcase_id: str) -> str:
    return f"{run_id}{SERIES_KEY_SEP}{testcase_id}"


def parse_series_key(series_key: str) -> tuple[str, str]:
    if SERIES_KEY_SEP not in series_key:
        raise ValueError(f"Invalid series_key format: {series_key!r}")
    run_id, tc_id = series_key.split(SERIES_KEY_SEP, 1)
    if not run_id or not tc_id:
        raise ValueError(f"Invalid series_key format: {series_key!r}")
    return run_id, tc_id


def _as_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _as_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _parse_token_part(raw: str) -> int | None:
    m = _TOKEN_PART_RE.match(raw)
    if not m:
        return None
    num = float(m.group(1))
    unit = (m.group(2) or "").lower()
    if unit == "k":
        return int(round(num * 1024))
    if unit == "m":
        return int(round(num * 1024 * 1024))
    return int(round(num))


def parse_token_ratio(token_ratio: str | None) -> tuple[int | None, int | None]:
    if not token_ratio or ":" not in token_ratio:
        return None, None
    left, right = token_ratio.split(":", 1)
    return _parse_token_part(left), _parse_token_part(right)


def token_ratio_sort_key(ratio: str) -> tuple[int, int, str]:
    inp, out = parse_token_ratio(ratio)
    return (inp if inp is not None else 10**9, out if out is not None else 10**9, ratio)


def parse_build_info(raw: Any) -> BuildInfo:
    if not isinstance(raw, dict):
        return BuildInfo()
    return BuildInfo(
        product=str(raw.get("product") or "ACG"),
        version=raw.get("version"),
        build_time=raw.get("build_time") or raw.get("buildTime"),
        git_branch=raw.get("git_branch") or raw.get("gitBranch"),
        git_commit_id=raw.get("git_commit_id") or raw.get("gitCommitID"),
    )


def parse_run_env(raw: Any) -> RunEnvInfo:
    if not isinstance(raw, dict):
        return RunEnvInfo()
    return RunEnvInfo(
        hw_info_id=raw.get("hw_info_id"),
        testbed_id=raw.get("testbed_id"),
        hardware=dict(raw.get("hardware") or {}),
        software=dict(raw.get("software") or {}),
    )


def _parse_slo_acg_ms(d: dict[str, Any]) -> float | None:
    val = _as_float(d.get("p90_acg_overhead_ms"))
    if val is not None:
        return val
    return _as_float(d.get("p90_ttft_ms"))


def parse_run_slo_policy(raw: Any) -> RunSloPolicy | None:
    if not isinstance(raw, dict):
        return None
    tier = raw.get("tier")
    raw_def = raw.get("default")
    if isinstance(raw_def, dict):
        default_cfg = SloConfig(
            tier=raw_def.get("tier") or tier,
            p90_acg_overhead_ms=_parse_slo_acg_ms(raw_def),
            success_rate_min=_as_float(raw_def.get("success_rate_min")),
        )
    else:
        default_cfg = SloConfig(
            tier=tier,
            p90_acg_overhead_ms=_parse_slo_acg_ms(raw),
            success_rate_min=_as_float(raw.get("success_rate_min")),
        )
    by_input: dict[str, SloConfig] = {}
    raw_by = raw.get("by_input")
    if isinstance(raw_by, dict):
        for k, v in raw_by.items():
            if isinstance(v, dict):
                by_input[str(k)] = SloConfig(
                    tier=v.get("tier") or tier,
                    p90_acg_overhead_ms=_parse_slo_acg_ms(v),
                    success_rate_min=_as_float(v.get("success_rate_min")),
                )
    return RunSloPolicy(tier=tier, default=default_cfg, by_input=by_input)


def resolve_slo_for_point(
    run_slo: RunSloPolicy | None,
    token_label: str | None,
) -> SloConfig | None:
    if run_slo is None:
        return None
    if token_label and token_label in run_slo.by_input:
        override = run_slo.by_input[token_label]
        return SloConfig(
            tier=override.tier or run_slo.tier,
            p90_acg_overhead_ms=(
                override.p90_acg_overhead_ms
                if override.p90_acg_overhead_ms is not None
                else run_slo.default.p90_acg_overhead_ms
            ),
            success_rate_min=(
                override.success_rate_min
                if override.success_rate_min is not None
                else run_slo.default.success_rate_min
            ),
        )
    return run_slo.default


def _parse_acg_phase(raw: Any) -> AcgPhaseStats | None:
    if not isinstance(raw, dict):
        return None
    return AcgPhaseStats(
        mean=_as_float(raw.get("mean")),
        p50=_as_float(raw.get("p50")),
        p90=_as_float(raw.get("p90")),
        p99=_as_float(raw.get("p99")),
    )


def _parse_acg_lifecycle(raw: Any) -> AcgLifecycleUs | None:
    if not isinstance(raw, dict):
        return None
    req = _parse_acg_phase(raw.get("req_to_mock"))
    resp = _parse_acg_phase(raw.get("resp_to_perf"))
    if req is None and resp is None:
        return None
    return AcgLifecycleUs(req_to_mock=req, resp_to_perf=resp)


def _parse_trace_file(raw: Any, trace_storage_dir: str | None) -> TraceFileInfo | None:
    if not isinstance(raw, dict) or not raw.get("path"):
        return None
    rel_path = str(raw["path"])
    available = (
        trace_file_exists(trace_storage_dir, rel_path) if trace_storage_dir is not None else False
    )
    return TraceFileInfo(
        path=rel_path,
        format=str(raw.get("format") or "parquet"),
        total_count=_as_int(raw.get("total_count")) or 0,
        size_bytes=_as_int(raw.get("size_bytes")) or 0,
        available=available,
    )


@dataclass
class _Mean:
    weighted_sum: float = 0
    weight: int = 0

    def add(self, value: float | None, weight: int = 1) -> None:
        if value is not None and weight > 0:
            self.weighted_sum += value * weight
            self.weight += weight

    @property
    def value(self) -> float | None:
        return self.weighted_sum / self.weight if self.weight else None


@dataclass
class _OverviewAggregate:
    benchmarks: int = 0
    passed: int = 0
    failed: int = 0
    success: _Mean = field(default_factory=_Mean)
    ttft: _Mean = field(default_factory=_Mean)
    e2el: _Mean = field(default_factory=_Mean)
    gateway: _Mean = field(default_factory=_Mean)
    rps: _Mean = field(default_factory=_Mean)
    peak: PerfRecord | None = None

    @property
    def slo_rate(self) -> float | None:
        evaluated = self.passed + self.failed
        return self.passed / evaluated if evaluated else None

    def add(self, record: PerfRecord) -> None:
        self.benchmarks += 1
        self.passed += record.slo_passed is True
        self.failed += record.slo_passed is False
        counts = record.counts
        if counts.total > 0 and counts.total == counts.succeeded + counts.failed + counts.cancelled:
            self.success.add(counts.succeeded / counts.total, counts.total)
        self.ttft.add(record.mean_ttft, counts.succeeded)
        self.e2el.add(record.mean_e2el, counts.succeeded)
        phases = record.acg_lifecycle_us
        if phases and record.access_path != "direct" and record.router_type != "direct":
            request_us = phases.req_to_mock.mean if phases.req_to_mock else None
            response_us = phases.resp_to_perf.mean if phases.resp_to_perf else None
            if request_us is not None and response_us is not None:
                self.gateway.add((request_us + response_us) / 1000, counts.succeeded)
        self.rps.add(record.rps)
        if record.rps is not None and (
            self.peak is None or self.peak.rps is None or record.rps > self.peak.rps
        ):
            self.peak = record


def _timestamp(value: datetime) -> float:
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).timestamp()


def build_overview(
    metadata: dict[str, Any],
    totals: dict[str, int],
    recent_runs: list[dict[str, Any]],
    performance_runs: list[dict[str, Any]],
    benchmarks: list[dict[str, Any]],
) -> OverviewResponse:
    run_map = {run["run_id"]: run for run in recent_runs + performance_runs}
    selected = {run["run_id"] for run in performance_runs}
    recent = {run["run_id"]: [0, 0, 0] for run in recent_runs}
    timestamps = {
        run["run_id"]: _timestamp(run["started_at"])
        for run in performance_runs
        if isinstance(run.get("started_at"), datetime)
    }
    span = max(timestamps.values()) - min(timestamps.values()) if timestamps else 0
    bucket_hours = 1 if span <= 48 * 3600 else 24 * math.ceil(span / (60 * 86400))
    bucket_seconds = bucket_hours * 3600
    buckets: dict[int, _OverviewAggregate] = defaultdict(_OverviewAggregate)
    overall = _OverviewAggregate()
    for doc in benchmarks:
        run_id = doc["run_id"]
        record = normalize_record(doc, run_map[run_id])
        if run_id in recent:
            recent[run_id][0] += 1
            recent[run_id][1] += record.slo_passed is True
            recent[run_id][2] += record.slo_passed is False
        if run_id in selected:
            overall.add(record)
            if run_id in timestamps:
                buckets[int(timestamps[run_id] // bucket_seconds)].add(record)

    recent_summaries = []
    for run in recent_runs:
        run_id = run["run_id"]
        build = parse_build_info(run.get("build_info"))
        count, passed, failed = recent[run_id]
        recent_summaries.append(OverviewRun(
            run_id=run_id,
            started_at=run.get("started_at"),
            product=build.product,
            version=build.version,
            deploy_mode=run.get("deploy_mode") or "single",
            test_mode=run.get("test_mode") or "step_steady",
            benchmarks=count,
            slo_passed=passed,
            slo_failed=failed,
        ))
    peak = overall.peak
    return OverviewResponse(
        stats=metadata["stats"],
        baseline_versions=len(metadata["baseline_versions"]),
        test_modes=len(metadata["available_test_modes"]),
        recent=recent_summaries,
        performance=OverviewPerformance(
            benchmarks=overall.benchmarks,
            slo_passed=overall.passed,
            slo_failed=overall.failed,
            success_rate=overall.success.value,
            mean_ttft_ms=overall.ttft.value,
            mean_e2el_ms=overall.e2el.value,
            mean_gateway_ms=overall.gateway.value,
            mean_rps=overall.rps.value,
            peak_rps=peak.rps if peak else None,
        ),
        trend=[
            OverviewTrendPoint(
                started_at=datetime.fromtimestamp(bucket * bucket_seconds, UTC),
                slo_rate=aggregate.slo_rate,
                mean_ttft_ms=aggregate.ttft.value,
                mean_e2el_ms=aggregate.e2el.value,
                peak_rps=aggregate.peak.rps if aggregate.peak else None,
            )
            for bucket, aggregate in sorted(buckets.items())
        ],
        bucket_hours=bucket_hours,
        peak=OverviewPeak.model_validate(peak, from_attributes=True) if peak else None,
        **totals,
    )


def normalize_record(
    bm_doc: dict[str, Any],
    run_doc: dict[str, Any] | None = None,
    *,
    trace_storage_dir: str | None = None,
) -> PerfRecord:
    run = run_doc or {}
    run_id = str(bm_doc.get("run_id") or run.get("run_id") or "")
    testcase_id = str(bm_doc.get("testcase_id") or "")
    benchmark_id = str(bm_doc.get("benchmark_id") or bm_doc.get("_id") or f"{run_id}:{testcase_id}")

    deploy_mode = str(run.get("deploy_mode") or "single")
    node_count = 3 if deploy_mode == "cluster" else 1
    topology = "cluster(3N)" if deploy_mode == "cluster" else "single"

    build_info = parse_build_info(run.get("build_info"))
    env = parse_run_env(run.get("env"))
    run_slo = parse_run_slo_policy(run.get("slo"))

    routing = bm_doc.get("routing") or {}
    workload = bm_doc.get("workload") or {}
    window = bm_doc.get("window") or {}
    raw_counts = bm_doc.get("counts") or {}
    metrics = bm_doc.get("metrics") or {}
    ttft = metrics.get("ttft_ms") or {}
    e2el = metrics.get("e2el_ms") or {}
    tpot = metrics.get("tpot_ms") or {}
    itl = metrics.get("itl_ms") or {}
    tp = metrics.get("throughput") or {}
    raw_res = bm_doc.get("resources") or {}
    raw_err = bm_doc.get("errors") or {}
    raw_err_dist = raw_err.get("dist") or {}
    err_dist = {str(k): int(v) for k, v in raw_err_dist.items() if _as_int(v) is not None}

    total_req = _as_int(raw_counts.get("total")) or 0
    succeeded = _as_int(raw_counts.get("succeeded")) or 0
    failed = _as_int(raw_counts.get("failed")) or 0
    cancelled = _as_int(raw_counts.get("cancelled")) or 0
    success_rate = _as_float(raw_counts.get("success_rate"))
    if success_rate is None and total_req > 0:
        success_rate = round(succeeded / total_req, 4)

    counts = RequestCounts(
        total=total_req,
        succeeded=succeeded,
        failed=failed,
        cancelled=cancelled,
        success_rate=success_rate,
    )
    error_count = sum(err_dist.values()) if err_dist else (failed + cancelled)

    token_label = workload.get("label")
    parsed_in, parsed_out = parse_token_ratio(token_label)
    input_tokens = _as_int(workload.get("input_tokens")) or parsed_in
    output_tokens = _as_int(workload.get("output_tokens")) or parsed_out
    concurrency = _as_int(workload.get("concurrency")) or 0

    p50_ttft = _as_float(ttft.get("p50"))
    p90_ttft = _as_float(ttft.get("p90"))
    p95_ttft = _as_float(ttft.get("p95"))
    p99_ttft = _as_float(ttft.get("p99"))
    max_ttft = _as_float(ttft.get("max"))
    p99_p50_ratio: float | None = None
    if p99_ttft is not None and p50_ttft is not None and p50_ttft > 0:
        p99_p50_ratio = round(p99_ttft / p50_ttft, 2)

    acg_lifecycle_us = _parse_acg_lifecycle(bm_doc.get("acg_lifecycle_us"))
    p90_acg_overhead_ms: float | None = None
    if acg_lifecycle_us is not None:
        req_p90 = acg_lifecycle_us.req_to_mock.p90 if acg_lifecycle_us.req_to_mock else None
        resp_p90 = acg_lifecycle_us.resp_to_perf.p90 if acg_lifecycle_us.resp_to_perf else None
        if req_p90 is not None or resp_p90 is not None:
            p90_acg_overhead_ms = round(((req_p90 or 0.0) + (resp_p90 or 0.0)) / 1000.0, 2)

    slo = resolve_slo_for_point(run_slo, token_label)
    slo_acg_passed: bool | None = None
    slo_success_passed: bool | None = None
    if slo is not None:
        if slo.p90_acg_overhead_ms is not None and p90_acg_overhead_ms is not None:
            slo_acg_passed = p90_acg_overhead_ms <= slo.p90_acg_overhead_ms
        if slo.success_rate_min is not None and success_rate is not None:
            slo_success_passed = success_rate >= slo.success_rate_min
    slo_checks = [c for c in (slo_acg_passed, slo_success_passed) if c is not None]
    slo_passed = all(slo_checks) if slo_checks else None

    steady_window: SteadyWindowInfo | None = None
    if window.get("steady_start_s") is not None or window.get("steady_end_s") is not None:
        steady_window = SteadyWindowInfo(
            steady_start_s=_as_float(window.get("steady_start_s")),
            steady_end_s=_as_float(window.get("steady_end_s")),
        )

    return PerfRecord(
        id=str(bm_doc.get("_id") or benchmark_id),
        benchmark_id=benchmark_id,
        series_key=make_series_key(run_id, testcase_id),
        run_id=run_id,
        testcase_id=testcase_id,
        concurrency=concurrency,
        deploy_mode=deploy_mode,
        node_count=node_count,
        topology=topology,
        baseline=bool(run.get("is_baseline", False)),
        build_info=build_info,
        version=build_info.version,
        access_path=routing.get("access_path"),
        router_type=routing.get("router_type"),
        router_algorithm=routing.get("algorithm"),
        router_config=dict(routing.get("config") or {}),
        token_ratio=token_label,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        test_mode=str(run.get("test_mode") or "step_steady"),
        mode_config=dict(run.get("mode_config") or {}),
        hw_info_id=env.hw_info_id,
        testbed_id=env.testbed_id,
        model=env.software.get("model"),
        engine=env.software.get("engine"),
        counts=counts,
        mean_ttft=_as_float(ttft.get("mean")),
        p50_ttft=p50_ttft,
        p90_ttft=p90_ttft,
        p95_ttft=p95_ttft,
        p99_ttft=p99_ttft,
        max_ttft=max_ttft,
        p99_p50_ratio=p99_p50_ratio,
        mean_throughput=_as_float(tp.get("per_req_tok_s")),
        throughput=_as_float(tp.get("total_tok_s")),
        completion_tok_s=_as_float(tp.get("completion_tok_s")),
        prompt_tok_s=_as_float(tp.get("prompt_tok_s")),
        rps=_as_float(tp.get("rps")),
        mean_e2el=_as_float(e2el.get("mean")),
        p50_e2el=_as_float(e2el.get("p50")),
        p90_e2el=_as_float(e2el.get("p90")),
        p99_e2el=_as_float(e2el.get("p99")),
        mean_tpot=_as_float(tpot.get("mean")),
        p50_tpot=_as_float(tpot.get("p50")),
        p90_tpot=_as_float(tpot.get("p90")),
        p99_tpot=_as_float(tpot.get("p99")),
        mean_itl=_as_float(itl.get("mean")),
        p50_itl=_as_float(itl.get("p50")),
        p90_itl=_as_float(itl.get("p90")),
        p99_itl=_as_float(itl.get("p99")),
        max_itl=_as_float(itl.get("max")),
        success_rate=success_rate,
        slo=slo,
        slo_acg_passed=slo_acg_passed,
        slo_success_passed=slo_success_passed,
        slo_passed=slo_passed,
        duration_s=_as_float(window.get("duration_s")),
        steady_window=steady_window,
        p90_acg_overhead_ms=p90_acg_overhead_ms,
        acg_lifecycle_us=acg_lifecycle_us,
        resource_metrics=ResourceMetrics(
            cpu_avg_pct=_as_float(raw_res.get("cpu_avg_pct")),
            cpu_peak_pct=_as_float(raw_res.get("cpu_peak_pct")),
            mem_peak_mb=_as_float(raw_res.get("mem_peak_mb")),
            net_in_mbps=_as_float(raw_res.get("net_in_mbps")),
            net_out_mbps=_as_float(raw_res.get("net_out_mbps")),
            active_fds_peak=_as_int(raw_res.get("active_fds_peak")),
        ),
        errors=ErrorInfo(
            dist=err_dist,
            details=list(raw_err.get("details") or []),
        ),
        error_count=error_count,
        env=env,
        trace_file=_parse_trace_file(bm_doc.get("trace_file"), trace_storage_dir),
        run_started_at=window.get("started_at") or run.get("started_at"),
        run_finished_at=window.get("finished_at") or run.get("finished_at"),
    )


def filter_records(
    records: list[PerfRecord],
    *,
    baseline: bool | None = None,
    versions: list[str] | None = None,
    access_paths: list[str] | None = None,
    router_types: list[str] | None = None,
    router_algorithms: list[str] | None = None,
    token_ratios: list[str] | None = None,
    test_modes: list[str] | None = None,
    testcase_ids: list[str] | None = None,
    hw_info_ids: list[str] | None = None,
    models: list[str] | None = None,
    engines: list[str] | None = None,
    run_ids: list[str] | None = None,
    concurrencies: list[int] | None = None,
    concurrency_min: int | None = None,
    concurrency_max: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    slo_status: str | None = None,
    has_errors: bool | None = None,
    keyword: str | None = None,
) -> list[PerfRecord]:
    out = records
    if baseline is not None:
        out = [r for r in out if r.baseline is baseline]

    def _in_str(items: list[PerfRecord], attr: str, allowed: list[str] | None) -> list[PerfRecord]:
        cleaned = {v for v in (allowed or []) if v}
        if not cleaned:
            return items
        return [r for r in items if getattr(r, attr) in cleaned]

    out = _in_str(out, "version", versions)
    out = _in_str(out, "access_path", access_paths)
    out = _in_str(out, "router_type", router_types)
    out = _in_str(out, "router_algorithm", router_algorithms)
    out = _in_str(out, "token_ratio", token_ratios)
    out = _in_str(out, "test_mode", test_modes)
    out = _in_str(out, "testcase_id", testcase_ids)
    out = _in_str(out, "hw_info_id", hw_info_ids)
    out = _in_str(out, "model", models)
    out = _in_str(out, "engine", engines)
    out = _in_str(out, "run_id", run_ids)

    if concurrencies:
        conc_set = set(concurrencies)
        out = [r for r in out if r.concurrency in conc_set]
    if concurrency_min is not None:
        out = [r for r in out if r.concurrency >= concurrency_min]
    if concurrency_max is not None:
        out = [r for r in out if r.concurrency <= concurrency_max]
    if date_from is not None:
        out = [r for r in out if r.run_started_at is not None and r.run_started_at >= date_from]
    if date_to is not None:
        out = [r for r in out if r.run_started_at is not None and r.run_started_at <= date_to]
    if slo_status == "passed":
        out = [r for r in out if r.slo_passed is True]
    elif slo_status == "failed":
        out = [r for r in out if r.slo_passed is False]
    if has_errors is True:
        out = [r for r in out if r.error_count > 0]
    elif has_errors is False:
        out = [r for r in out if r.error_count == 0]
    if keyword and keyword.strip():
        needle = keyword.strip().lower()
        out = [
            r
            for r in out
            if needle
            in " ".join(
                str(x or "")
                for x in (
                    r.run_id,
                    r.testcase_id,
                    r.version,
                    r.build_info.git_branch,
                    r.build_info.git_commit_id,
                    r.hw_info_id,
                    r.router_algorithm,
                    r.model,
                )
            ).lower()
        ]
    return out


def build_series_list(records: list[PerfRecord]) -> list[PerfSeries]:
    grouped: dict[str, list[PerfRecord]] = defaultdict(list)
    for rec in records:
        grouped[rec.series_key].append(rec)

    series_list: list[PerfSeries] = []
    for series_key, pts in grouped.items():
        pts_sorted = sorted(pts, key=lambda r: r.concurrency)
        first = pts_sorted[0]
        topo_cn = "单节点" if first.deploy_mode == "single" else "3节点集群"
        tag = "[基线] " if first.baseline else ""
        ver = first.version or "unknown"
        algo_suffix = f"({first.router_algorithm})" if first.router_algorithm else ""
        route_part = first.router_type or first.access_path or "-"
        ratio = first.token_ratio or "-"
        label = f"{tag}{ver} · {topo_cn} · {route_part}{algo_suffix} · {ratio}"
        short_label = f"{tag}{ver} ({topo_cn}/{route_part}{algo_suffix})"

        p90_vals = [p.p90_ttft for p in pts_sorted if p.p90_ttft is not None]
        tp_vals = [p.throughput for p in pts_sorted if p.throughput is not None]
        sr_vals = [p.success_rate for p in pts_sorted if p.success_rate is not None]

        series_list.append(
            PerfSeries(
                series_key=series_key,
                label=label,
                short_label=short_label,
                run_id=first.run_id,
                testcase_id=first.testcase_id,
                baseline=first.baseline,
                version=first.version,
                build_info=first.build_info,
                deploy_mode=first.deploy_mode,
                node_count=first.node_count,
                topology=first.topology,
                access_path=first.access_path,
                router_type=first.router_type,
                router_algorithm=first.router_algorithm,
                token_ratio=first.token_ratio,
                input_tokens=first.input_tokens,
                output_tokens=first.output_tokens,
                test_mode=first.test_mode,
                hw_info_id=first.hw_info_id,
                model=first.model,
                engine=first.engine,
                slo=first.slo,
                run_started_at=first.run_started_at,
                concurrencies=[p.concurrency for p in pts_sorted],
                point_count=len(pts_sorted),
                slo_pass_count=sum(1 for p in pts_sorted if p.slo_passed is True),
                min_p90_ttft=min(p90_vals) if p90_vals else None,
                max_throughput=max(tp_vals) if tp_vals else None,
                min_success_rate=min(sr_vals) if sr_vals else None,
                total_errors=sum(p.error_count for p in pts_sorted),
                points=pts_sorted,
            )
        )

    series_list.sort(
        key=lambda s: (
            not s.baseline,
            s.node_count,
            s.input_tokens if s.input_tokens is not None else 10**9,
            -(s.run_started_at.timestamp() if isinstance(s.run_started_at, datetime) else 0.0),
            s.series_key,
        )
    )
    return series_list


def _build_capacity_summary(recs: list[PerfRecord]) -> list[CapacitySummaryItem]:
    gw_recs = [r for r in recs if r.access_path == "gateway"]
    target_recs = gw_recs if gw_recs else recs

    by_ratio: dict[str, list[PerfRecord]] = defaultdict(list)
    for r in target_recs:
        by_ratio[r.token_ratio or "默认"].append(r)

    items: list[CapacitySummaryItem] = []
    for ratio in sorted(by_ratio.keys(), key=token_ratio_sort_key):
        group = by_ratio[ratio]
        passed = [r for r in group if r.slo_passed is True]
        max_pass_c = max((r.concurrency for r in passed), default=None)
        max_tested_c = max((r.concurrency for r in group), default=None)
        at_max = (
            [r for r in passed if r.concurrency == max_pass_c] if max_pass_c is not None else []
        )
        p90_at_max = min((r.p90_ttft for r in at_max if r.p90_ttft is not None), default=None)
        tp_vals = [r.throughput for r in group if r.throughput is not None]
        first = group[0]
        items.append(
            CapacitySummaryItem(
                token_ratio=ratio,
                input_tokens=first.input_tokens,
                output_tokens=first.output_tokens,
                max_pass_concurrency=max_pass_c,
                max_tested_concurrency=max_tested_c,
                p90_ttft_at_max=round(p90_at_max, 2) if p90_at_max is not None else None,
                best_throughput=round(max(tp_vals), 2) if tp_vals else None,
            )
        )
    return items


def build_run_summaries(
    run_docs: list[dict[str, Any]],
    records: list[PerfRecord],
    *,
    preserve_order: bool = False,
    total: int | None = None,
    page: int = 1,
    page_size: int | None = None,
    stats: RunListStats | None = None,
    baseline_versions: list[str] | None = None,
    available_versions: list[str] | None = None,
    available_test_modes: list[str] | None = None,
) -> RunListResponse:
    recs_by_run: dict[str, list[PerfRecord]] = defaultdict(list)
    for rec in records:
        recs_by_run[rec.run_id].append(rec)

    runs: list[RunSummary] = []
    baseline_versions_set: set[str] = set()
    all_versions_set: set[str] = set()
    all_modes_set: set[str] = set()

    for rdoc in run_docs:
        run_id = str(rdoc.get("run_id") or "")
        recs = recs_by_run.get(run_id, [])
        series_in_run = build_series_list(recs) if recs else []
        build_info = parse_build_info(rdoc.get("build_info"))
        deploy_mode = str(rdoc.get("deploy_mode") or "single")
        is_baseline = bool(rdoc.get("is_baseline", False))
        test_mode = str(rdoc.get("test_mode") or "step_steady")
        if build_info.version:
            all_versions_set.add(build_info.version)
            if is_baseline:
                baseline_versions_set.add(build_info.version)
        all_modes_set.add(test_mode)

        env = parse_run_env(rdoc.get("env"))
        slo = parse_run_slo_policy(rdoc.get("slo"))

        p90_vals = [r.p90_ttft for r in recs if r.p90_ttft is not None]
        tp_vals = [r.throughput for r in recs if r.throughput is not None]
        models = sorted({m for m in [env.software.get("model"), *(r.model for r in recs)] if m})

        started_at = rdoc.get("started_at")
        finished_at = rdoc.get("finished_at")
        duration_s: float | None = None
        if isinstance(started_at, datetime) and isinstance(finished_at, datetime):
            delta = (finished_at - started_at).total_seconds()
            if delta >= 0:
                duration_s = round(delta, 1)

        runs.append(
            RunSummary(
                run_id=run_id,
                build_info=build_info,
                primary_version=build_info.version,
                deploy_mode=deploy_mode,
                node_count=3 if deploy_mode == "cluster" else 1,
                baseline=is_baseline,
                test_mode=test_mode,
                mode_config=dict(rdoc.get("mode_config") or {}),
                env=env,
                slo=slo,
                testcase_ids=sorted({r.testcase_id for r in recs}),
                models=models,
                access_paths=sorted({r.access_path for r in recs if r.access_path}),
                router_types=sorted({r.router_type for r in recs if r.router_type}),
                router_algorithms=sorted({r.router_algorithm for r in recs if r.router_algorithm}),
                token_ratios=sorted(
                    {r.token_ratio for r in recs if r.token_ratio},
                    key=token_ratio_sort_key,
                ),
                concurrencies=sorted({r.concurrency for r in recs}),
                capacity_summary=_build_capacity_summary(recs) if recs else [],
                record_count=len(recs),
                series_count=len(series_in_run),
                slo_pass_count=sum(1 for r in recs if r.slo_passed is True),
                slo_fail_count=sum(1 for r in recs if r.slo_passed is False),
                best_p90_ttft=round(min(p90_vals), 2) if p90_vals else None,
                max_throughput=round(max(tp_vals), 2) if tp_vals else None,
                total_errors=sum(r.error_count for r in recs),
                run_started_at=started_at,
                run_finished_at=finished_at,
                duration_s=duration_s,
                series_keys=[s.series_key for s in series_in_run],
            )
        )

    if not preserve_order:
        runs.sort(
            key=lambda r: (
                -(r.run_started_at.timestamp() if isinstance(r.run_started_at, datetime) else 0.0),
                r.run_id,
            )
        )

    effective_total = len(runs) if total is None else total
    effective_page_size = (
        max(1, page_size) if page_size is not None else max(1, effective_total)
    )
    total_pages = max(1, math.ceil(effective_total / effective_page_size))
    effective_stats = stats or RunListStats(
        total_runs=len(runs),
        baseline_count=sum(1 for r in runs if r.baseline),
        single_count=sum(1 for r in runs if r.deploy_mode != "cluster"),
        cluster_count=sum(1 for r in runs if r.deploy_mode == "cluster"),
    )

    return RunListResponse(
        runs=runs,
        total=effective_total,
        page=max(1, page),
        page_size=effective_page_size,
        total_pages=total_pages,
        baseline_versions=(
            baseline_versions
            if baseline_versions is not None
            else sorted(baseline_versions_set, reverse=True)
        ),
        available_versions=(
            available_versions
            if available_versions is not None
            else sorted(all_versions_set, reverse=True)
        ),
        available_test_modes=(
            available_test_modes
            if available_test_modes is not None
            else sorted(all_modes_set)
        ),
        stats=effective_stats,
    )


def compute_summary(records: list[PerfRecord], series: list[PerfSeries]) -> RecordsSummary:
    if not records:
        return RecordsSummary()
    slo_evaluated = [r for r in records if r.slo_passed is not None]
    slo_pass_count = sum(1 for r in slo_evaluated if r.slo_passed is True)
    slo_fail_count = sum(1 for r in slo_evaluated if r.slo_passed is False)
    slo_pass_rate = (slo_pass_count / len(slo_evaluated)) if slo_evaluated else None

    p90_vals = [r.p90_ttft for r in records if r.p90_ttft is not None]
    tp_vals = [r.throughput for r in records if r.throughput is not None]
    sr_vals = [r.success_rate for r in records if r.success_rate is not None]

    return RecordsSummary(
        total_records=len(records),
        series_count=len(series),
        baseline_records=sum(1 for r in records if r.baseline),
        slo_pass_count=slo_pass_count,
        slo_fail_count=slo_fail_count,
        slo_pass_rate=round(slo_pass_rate, 4) if slo_pass_rate is not None else None,
        best_p90_ttft=round(min(p90_vals), 2) if p90_vals else None,
        avg_p90_ttft=round(sum(p90_vals) / len(p90_vals), 2) if p90_vals else None,
        max_throughput=round(max(tp_vals), 2) if tp_vals else None,
        avg_success_rate=round(sum(sr_vals) / len(sr_vals), 4) if sr_vals else None,
        total_errors=sum(r.error_count for r in records),
    )


def build_records_response(scope: DataScope, records: list[PerfRecord]) -> RecordsResponse:
    series = build_series_list(records)
    summary = compute_summary(records, series)
    return RecordsResponse(
        scope=scope,
        total=len(records),
        summary=summary,
        records=records,
        series=series,
    )


def build_facets_response(
    scope: DataScope,
    scope_counts: dict[str, int],
    records: list[PerfRecord],
) -> FilterFacetsResponse:
    concs = sorted({r.concurrency for r in records})
    dates = [r.run_started_at for r in records if isinstance(r.run_started_at, datetime)]
    return FilterFacetsResponse(
        scope=scope,
        scope_counts=scope_counts,
        versions=sorted({r.version for r in records if r.version}),
        access_paths=sorted({r.access_path for r in records if r.access_path}),
        router_types=sorted({r.router_type for r in records if r.router_type}),
        router_algorithms=sorted({r.router_algorithm for r in records if r.router_algorithm}),
        token_ratios=sorted(
            {r.token_ratio for r in records if r.token_ratio},
            key=token_ratio_sort_key,
        ),
        test_modes=sorted({r.test_mode for r in records if r.test_mode}) or ["step_steady"],
        testcase_ids=sorted({r.testcase_id for r in records}),
        hw_info_ids=sorted({r.hw_info_id for r in records if r.hw_info_id}),
        models=sorted({r.model for r in records if r.model}),
        engines=sorted({r.engine for r in records if r.engine}),
        run_ids=sorted({r.run_id for r in records}),
        concurrencies=concs,
        deploy_modes=sorted({r.deploy_mode for r in records}),
        concurrency_min=min(concs) if concs else None,
        concurrency_max=max(concs) if concs else None,
        date_min=min(dates) if dates else None,
        date_max=max(dates) if dates else None,
    )


def build_benchmark_detail_response(
    bm_doc: dict[str, Any] | None,
    *,
    benchmark_id: str,
    trace_storage_dir: str,
) -> BenchmarkDetailResponse:
    if bm_doc is None:
        return BenchmarkDetailResponse(
            benchmark_id=benchmark_id,
            run_id="",
            testcase_id="",
            concurrency=0,
            has_detail=False,
        )

    workload = bm_doc.get("workload") or {}
    time_buckets = [TimeBucketPoint.model_validate(b) for b in (bm_doc.get("time_buckets") or [])]
    by_node = [NodeBalanceStat.model_validate(n) for n in (bm_doc.get("by_node") or [])]
    trace_file = _parse_trace_file(bm_doc.get("trace_file"), trace_storage_dir)

    return BenchmarkDetailResponse(
        benchmark_id=str(bm_doc.get("benchmark_id") or benchmark_id),
        run_id=str(bm_doc.get("run_id") or ""),
        testcase_id=str(bm_doc.get("testcase_id") or ""),
        concurrency=_as_int(workload.get("concurrency")) or 0,
        has_detail=bool(time_buckets or by_node or trace_file),
        time_buckets=time_buckets,
        by_node=by_node,
        trace_file=trace_file,
    )


def build_compare_presets(series: list[PerfSeries]) -> list[ComparePreset]:
    presets: list[ComparePreset] = []
    baselines = [s for s in series if s.baseline]
    non_baselines = [s for s in series if not s.baseline]

    ver_count = 0
    for base in baselines:
        same_case_targets = [
            t
            for t in non_baselines
            if t.testcase_id == base.testcase_id and t.deploy_mode == base.deploy_mode
        ]
        if same_case_targets:
            topo_label = "单节点" if base.deploy_mode == "single" else "3节点集群"
            target_vers = "/".join(t.version or t.run_id for t in same_case_targets[:3])
            presets.append(
                ComparePreset(
                    id=f"ver-{base.series_key}",
                    title=(
                        f"{topo_label}版本迭代：{base.version} 基线 vs {target_vers}"
                        f"（{base.token_ratio or '-'}）"
                    ),
                    description=f"同用例 {base.testcase_id} 下对比新版本相对基线的延迟与吞吐变化",
                    baseline_key=base.series_key,
                    target_keys=[t.series_key for t in same_case_targets[:3]],
                )
            )
            ver_count += 1
            if ver_count >= 4:
                break

    gw_count = 0
    direct_series = [s for s in series if s.access_path == "direct"]
    for d in direct_series:
        gw_matches = [
            g
            for g in series
            if g.access_path == "gateway"
            and g.version == d.version
            and g.deploy_mode == d.deploy_mode
            and g.token_ratio == d.token_ratio
        ]
        if gw_matches:
            topo_label = "单节点" if d.deploy_mode == "single" else "3节点集群"
            presets.append(
                ComparePreset(
                    id=f"gw-overhead-{d.series_key}",
                    title=(
                        f"网关开销评估：{d.version} {topo_label} "
                        f"{d.token_ratio or '-'} 直连 vs 网关"
                    ),
                    description=(
                        "同版本同环境下，评估 ACG 不同路由及算法引入的 TTFT 额外延迟与吞吐变化"
                    ),
                    baseline_key=d.series_key,
                    target_keys=[g.series_key for g in gw_matches[:3]],
                )
            )
            gw_count += 1
            if gw_count >= 3:
                break

    if len(baselines) >= 2:
        presets.append(
            ComparePreset(
                id="cross-baseline",
                title="跨基线对比：单节点基线 vs 3节点集群基线",
                description="对比不同部署形态基线在重叠与各自并发区间上的延迟、吞吐与 SLO 表现",
                baseline_key=baselines[0].series_key,
                target_keys=[b.series_key for b in baselines[1:4]],
            )
        )

    return presets


def compute_metric_delta(
    baseline_val: float | None,
    target_val: float | None,
    *,
    lower_is_better: bool,
) -> MetricDelta:
    if baseline_val is None or target_val is None:
        return MetricDelta(baseline=baseline_val, target=target_val)

    abs_delta = round(target_val - baseline_val, 4)
    pct_delta: float | None = None
    if baseline_val != 0:
        pct_delta = round(((target_val - baseline_val) / abs(baseline_val)) * 100.0, 2)

    if abs_delta == 0:
        improved: bool | None = None
    elif lower_is_better:
        improved = abs_delta < 0
    else:
        improved = abs_delta > 0

    return MetricDelta(
        baseline=baseline_val,
        target=target_val,
        abs_delta=abs_delta,
        pct_delta=pct_delta,
        improved=improved,
    )


def _slo_transition(base_pass: bool | None, target_pass: bool | None) -> str:
    def _lbl(v: bool | None) -> str:
        if v is True:
            return "PASS"
        if v is False:
            return "FAIL"
        return "N/A"

    return f"{_lbl(base_pass)}->{_lbl(target_pass)}"


def compare_series(
    baseline: PerfSeries,
    targets: list[PerfSeries],
    *,
    profile: MetricProfile = LLM_INFERENCE_PROFILE,
) -> CompareResponse:
    base_by_conc = {p.concurrency: p for p in baseline.points}
    target_maps = {t.series_key: {p.concurrency: p for p in t.points} for t in targets}

    all_conc_set = set(base_by_conc.keys())
    for t_map in target_maps.values():
        all_conc_set.update(t_map.keys())
    all_concurrencies = sorted(all_conc_set)

    shared_concurrencies = sorted(
        c for c in base_by_conc if any(c in t_map for t_map in target_maps.values())
    )

    diff_rows: list[ConcurrencyDiffRow] = []
    for conc in all_concurrencies:
        b_pt = base_by_conc.get(conc)
        t_pts: dict[str, PerfRecord | None] = {}
        diffs: dict[str, TargetConcurrencyDiff] = {}

        for t in targets:
            t_pt = target_maps[t.series_key].get(conc)
            t_pts[t.series_key] = t_pt
            if b_pt is not None and t_pt is not None:
                diffs[t.series_key] = TargetConcurrencyDiff(
                    target_key=t.series_key,
                    target_label=t.short_label,
                    p90_ttft=compute_metric_delta(
                        b_pt.p90_ttft,
                        t_pt.p90_ttft,
                        lower_is_better=profile.is_lower_better("p90_ttft", default=True),
                    ),
                    mean_ttft=compute_metric_delta(
                        b_pt.mean_ttft,
                        t_pt.mean_ttft,
                        lower_is_better=profile.is_lower_better("mean_ttft", default=True),
                    ),
                    throughput=compute_metric_delta(
                        b_pt.throughput,
                        t_pt.throughput,
                        lower_is_better=profile.is_lower_better("throughput", default=False),
                    ),
                    mean_throughput=compute_metric_delta(
                        b_pt.mean_throughput,
                        t_pt.mean_throughput,
                        lower_is_better=profile.is_lower_better("mean_throughput", default=False),
                    ),
                    p90_e2el=compute_metric_delta(
                        b_pt.p90_e2el,
                        t_pt.p90_e2el,
                        lower_is_better=profile.is_lower_better("p90_e2el", default=True),
                    ),
                    mean_e2el=compute_metric_delta(
                        b_pt.mean_e2el,
                        t_pt.mean_e2el,
                        lower_is_better=profile.is_lower_better("mean_e2el", default=True),
                    ),
                    success_rate=compute_metric_delta(
                        b_pt.success_rate,
                        t_pt.success_rate,
                        lower_is_better=profile.is_lower_better("success_rate", default=False),
                    ),
                    cpu_avg_pct=compute_metric_delta(
                        b_pt.resource_metrics.cpu_avg_pct,
                        t_pt.resource_metrics.cpu_avg_pct,
                        lower_is_better=profile.is_lower_better("cpu_avg_pct", default=True),
                    ),
                    mem_peak_mb=compute_metric_delta(
                        b_pt.resource_metrics.mem_peak_mb,
                        t_pt.resource_metrics.mem_peak_mb,
                        lower_is_better=profile.is_lower_better("mem_peak_mb", default=True),
                    ),
                    error_count=compute_metric_delta(
                        float(b_pt.error_count),
                        float(t_pt.error_count),
                        lower_is_better=profile.is_lower_better("error_count", default=True),
                    ),
                    baseline_slo_passed=b_pt.slo_passed,
                    target_slo_passed=t_pt.slo_passed,
                    slo_transition=_slo_transition(b_pt.slo_passed, t_pt.slo_passed),
                )

        has_target = any(v is not None for v in t_pts.values())
        diff_rows.append(
            ConcurrencyDiffRow(
                concurrency=conc,
                shared_with_baseline=b_pt is not None and has_target,
                baseline_point=b_pt,
                target_points=t_pts,
                diffs=diffs,
            )
        )

    summaries: list[TargetComparisonSummary] = []
    for t in targets:
        t_diffs = [row.diffs[t.series_key] for row in diff_rows if t.series_key in row.diffs]
        t_shared = [row.concurrency for row in diff_rows if t.series_key in row.diffs]

        def _avg(vals: list[float | None]) -> float | None:
            clean = [v for v in vals if v is not None]
            return round(sum(clean) / len(clean), 2) if clean else None

        avg_p90_ttft = _avg([d.p90_ttft.pct_delta for d in t_diffs])
        avg_mean_ttft = _avg([d.mean_ttft.pct_delta for d in t_diffs])
        avg_tp = _avg([d.throughput.pct_delta for d in t_diffs])
        avg_e2el = _avg([d.p90_e2el.pct_delta for d in t_diffs])
        sr_abs = [d.success_rate.abs_delta for d in t_diffs if d.success_rate.abs_delta is not None]
        avg_sr_delta = round((sum(sr_abs) / len(sr_abs)) * 100.0, 2) if sr_abs else None

        base_slo_pass = sum(1 for d in t_diffs if d.baseline_slo_passed is True)
        target_slo_pass = sum(1 for d in t_diffs if d.target_slo_passed is True)
        recovered = sum(1 for d in t_diffs if d.slo_transition == "FAIL->PASS")
        regressed = sum(1 for d in t_diffs if d.slo_transition == "PASS->FAIL")

        verdict = "neutral"
        if t_diffs:
            ttft_better = avg_p90_ttft is not None and avg_p90_ttft < -1.0
            ttft_worse = avg_p90_ttft is not None and avg_p90_ttft > 1.0
            tp_better = avg_tp is not None and avg_tp > 1.0
            tp_worse = avg_tp is not None and avg_tp < -1.0
            if (ttft_better and not tp_worse) or (tp_better and not ttft_worse):
                verdict = "improved"
            elif (ttft_worse and not tp_better) or (tp_worse and not ttft_better):
                verdict = "regressed"
            elif ttft_better or ttft_worse or tp_better or tp_worse:
                verdict = "mixed"

        summaries.append(
            TargetComparisonSummary(
                target_key=t.series_key,
                target_label=t.short_label,
                shared_concurrencies=t_shared,
                avg_p90_ttft_pct_delta=avg_p90_ttft,
                avg_mean_ttft_pct_delta=avg_mean_ttft,
                avg_throughput_pct_delta=avg_tp,
                avg_p90_e2el_pct_delta=avg_e2el,
                avg_success_rate_delta=avg_sr_delta,
                baseline_slo_pass_count=base_slo_pass,
                target_slo_pass_count=target_slo_pass,
                slo_recovered_count=recovered,
                slo_regressed_count=regressed,
                verdict=verdict,
            )
        )

    return CompareResponse(
        baseline=baseline,
        targets=targets,
        summaries=summaries,
        all_concurrencies=all_concurrencies,
        shared_concurrencies=shared_concurrencies,
        diff_rows=diff_rows,
    )
