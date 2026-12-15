from collections import defaultdict
from datetime import datetime
from typing import Any

from app.core.metrics import LLM_INFERENCE_PROFILE, MetricProfile
from app.modules.analytics.schemas import (
    ComparePreset,
    CompareResponse,
    ConcurrencyDiffRow,
    DataScope,
    ErrorInfo,
    FilterFacetsResponse,
    MetricDelta,
    PerfRecord,
    PerfSeries,
    RecordsResponse,
    RecordsSummary,
    ResourceMetrics,
    RunListResponse,
    RunSummary,
    SloConfig,
    TargetComparisonSummary,
    TargetConcurrencyDiff,
)

SERIES_KEY_SEP = "::"


def make_series_key(execution_id: str, testcase_id: str) -> str:
    return f"{execution_id}{SERIES_KEY_SEP}{testcase_id}"


def parse_series_key(series_key: str) -> tuple[str, str]:
    if SERIES_KEY_SEP not in series_key:
        raise ValueError(f"Invalid series_key format: {series_key!r}")
    exec_id, tc_id = series_key.split(SERIES_KEY_SEP, 1)
    if not exec_id or not tc_id:
        raise ValueError(f"Invalid series_key format: {series_key!r}")
    return exec_id, tc_id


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


def normalize_record(doc: dict[str, Any]) -> PerfRecord:
    execution_id = str(doc.get("execution_id", ""))
    testcase_id = str(doc.get("testcaseID", ""))
    node_count = _as_int(doc.get("node_count")) or 1
    topology = "single" if node_count == 1 else f"cluster({node_count}N)"

    sw = doc.get("env_key_software_config") or {}
    hw = doc.get("env_key_hardware_config") or {}
    custom = doc.get("custom") or {}
    raw_res = custom.get("resource_metrics") or {}
    raw_err = custom.get("errors") or {}
    raw_err_dist = raw_err.get("dist") or {}
    err_dist = {str(k): int(v) for k, v in raw_err_dist.items() if _as_int(v) is not None}
    error_count = sum(err_dist.values())

    raw_slo = doc.get("slo")
    slo: SloConfig | None = None
    if isinstance(raw_slo, dict):
        slo = SloConfig(
            tier=raw_slo.get("tier"),
            p90_ttft_ms=_as_float(raw_slo.get("p90_ttft_ms")),
            success_rate_min=_as_float(raw_slo.get("success_rate_min")),
        )

    p90_ttft = _as_float(doc.get("P90_TTFT"))
    success_rate = _as_float(doc.get("success_rate"))

    slo_ttft_passed: bool | None = None
    slo_success_passed: bool | None = None
    if slo is not None:
        if slo.p90_ttft_ms is not None and p90_ttft is not None:
            slo_ttft_passed = p90_ttft <= slo.p90_ttft_ms
        if slo.success_rate_min is not None and success_rate is not None:
            slo_success_passed = success_rate >= slo.success_rate_min

    slo_checks = [c for c in (slo_ttft_passed, slo_success_passed) if c is not None]
    slo_passed = all(slo_checks) if slo_checks else None

    return PerfRecord(
        id=str(doc.get("_id", f"{execution_id}:{testcase_id}:{doc.get('concurrency', 0)}")),
        series_key=make_series_key(execution_id, testcase_id),
        execution_id=execution_id,
        run_id=doc.get("run_id"),
        testcase_id=testcase_id,
        concurrency=_as_int(doc.get("concurrency")) or 0,
        node_count=node_count,
        topology=topology,
        baseline=bool(doc.get("baseline", False)),
        version=doc.get("version"),
        date_version=doc.get("date_version"),
        product_type=doc.get("product_type"),
        cpu_type=doc.get("cpu_type"),
        access_path=doc.get("access_path"),
        router_type=doc.get("router_type"),
        token_ratio=doc.get("token_ratio"),
        hw_info_id=doc.get("hw_info_id"),
        model=sw.get("model"),
        engine=sw.get("engine"),
        gateway_ver=sw.get("gateway_ver"),
        mean_ttft=_as_float(doc.get("mean_TTFT")),
        p90_ttft=p90_ttft,
        mean_throughput=_as_float(doc.get("mean_throughput")),
        throughput=_as_float(doc.get("throughput")),
        mean_e2el=_as_float(doc.get("mean_E2EL")),
        p90_e2el=_as_float(doc.get("P90_E2EL")),
        success_rate=success_rate,
        slo=slo,
        slo_ttft_passed=slo_ttft_passed,
        slo_success_passed=slo_success_passed,
        slo_passed=slo_passed,
        sample_count=_as_int(custom.get("sample_count")),
        duration_s=_as_float(custom.get("duration_s")),
        resource_metrics=ResourceMetrics(
            cpu_avg_pct=_as_float(raw_res.get("cpu_avg_pct")),
            mem_peak_mb=_as_float(raw_res.get("mem_peak_mb")),
        ),
        errors=ErrorInfo(
            dist=err_dist,
            details=list(raw_err.get("details") or []),
        ),
        error_count=error_count,
        env_key_hardware_config=dict(hw),
        env_key_software_config=dict(sw),
        run_started_at=doc.get("run_started_at"),
        run_finished_at=custom.get("run_finished_at"),
    )


def apply_post_filters(
    records: list[PerfRecord],
    *,
    slo_status: str | None = None,
    has_errors: bool | None = None,
) -> list[PerfRecord]:
    result = records
    if slo_status == "passed":
        result = [r for r in result if r.slo_passed is True]
    elif slo_status == "failed":
        result = [r for r in result if r.slo_passed is False]

    if has_errors is True:
        result = [r for r in result if r.error_count > 0]
    elif has_errors is False:
        result = [r for r in result if r.error_count == 0]

    return result


def build_series_list(records: list[PerfRecord]) -> list[PerfSeries]:
    grouped: dict[str, list[PerfRecord]] = defaultdict(list)
    for rec in records:
        grouped[rec.series_key].append(rec)

    series_list: list[PerfSeries] = []
    for series_key, pts in grouped.items():
        pts_sorted = sorted(pts, key=lambda r: r.concurrency)
        first = pts_sorted[0]
        topo_cn = "单机" if first.node_count == 1 else f"{first.node_count}节点集群"
        tag = "[基线] " if first.baseline else ""
        ver = first.version or "unknown"
        path = f"{first.access_path or '-'}/{first.router_type or '-'}"
        ratio = first.token_ratio or "-"
        label = f"{tag}{ver} · {topo_cn} · {path} · {ratio}"
        short_label = f"{tag}{ver} ({topo_cn}/{first.access_path or '-'})"

        p90_vals = [p.p90_ttft for p in pts_sorted if p.p90_ttft is not None]
        tp_vals = [p.throughput for p in pts_sorted if p.throughput is not None]
        sr_vals = [p.success_rate for p in pts_sorted if p.success_rate is not None]

        series_list.append(
            PerfSeries(
                series_key=series_key,
                label=label,
                short_label=short_label,
                execution_id=first.execution_id,
                run_id=first.run_id,
                testcase_id=first.testcase_id,
                baseline=first.baseline,
                version=first.version,
                date_version=first.date_version,
                node_count=first.node_count,
                topology=first.topology,
                product_type=first.product_type,
                access_path=first.access_path,
                router_type=first.router_type,
                token_ratio=first.token_ratio,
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
            -(s.run_started_at.timestamp() if isinstance(s.run_started_at, datetime) else 0.0),
            s.series_key,
        )
    )
    return series_list


def build_run_summaries(records: list[PerfRecord]) -> RunListResponse:
    grouped: dict[str, list[PerfRecord]] = defaultdict(list)
    for rec in records:
        key = rec.run_id or rec.execution_id
        grouped[key].append(rec)

    runs: list[RunSummary] = []
    baseline_versions_set: set[str] = set()

    for run_id, recs in grouped.items():
        series_in_run = build_series_list(recs)
        versions = sorted({r.version for r in recs if r.version})
        date_versions = sorted({r.date_version for r in recs if r.date_version}, reverse=True)
        node_counts = sorted({r.node_count for r in recs})
        topologies = sorted({r.topology for r in recs})
        testcase_ids = sorted({r.testcase_id for r in recs})
        models = sorted({r.model for r in recs if r.model})
        access_paths = sorted({r.access_path for r in recs if r.access_path})
        router_types = sorted({r.router_type for r in recs if r.router_type})
        token_ratios = sorted({r.token_ratio for r in recs if r.token_ratio})
        concurrencies = sorted({r.concurrency for r in recs})
        is_baseline = any(r.baseline for r in recs)

        for r in recs:
            if r.baseline and r.version:
                baseline_versions_set.add(r.version)

        p90_vals = [r.p90_ttft for r in recs if r.p90_ttft is not None]
        tp_vals = [r.throughput for r in recs if r.throughput is not None]
        started_vals = [r.run_started_at for r in recs if isinstance(r.run_started_at, datetime)]

        runs.append(
            RunSummary(
                run_id=run_id,
                versions=versions,
                primary_version=versions[-1] if versions else None,
                date_versions=date_versions,
                primary_date_version=date_versions[0] if date_versions else None,
                baseline=is_baseline,
                topologies=topologies,
                node_counts=node_counts,
                testcase_ids=testcase_ids,
                models=models,
                access_paths=access_paths,
                router_types=router_types,
                token_ratios=token_ratios,
                concurrencies=concurrencies,
                record_count=len(recs),
                series_count=len(series_in_run),
                slo_pass_count=sum(1 for r in recs if r.slo_passed is True),
                slo_fail_count=sum(1 for r in recs if r.slo_passed is False),
                best_p90_ttft=round(min(p90_vals), 2) if p90_vals else None,
                max_throughput=round(max(tp_vals), 2) if tp_vals else None,
                total_errors=sum(r.error_count for r in recs),
                run_started_at=max(started_vals) if started_vals else None,
                series_keys=[s.series_key for s in series_in_run],
            )
        )

    runs.sort(
        key=lambda r: (
            -(r.run_started_at.timestamp() if isinstance(r.run_started_at, datetime) else 0.0),
            r.primary_date_version or "",
            r.run_id,
        )
    )
    baseline_versions = sorted(baseline_versions_set, reverse=True)
    return RunListResponse(runs=runs, baseline_versions=baseline_versions)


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


def build_records_response(
    scope: DataScope,
    raw_docs: list[dict[str, Any]],
    *,
    slo_status: str | None = None,
    has_errors: bool | None = None,
) -> RecordsResponse:
    records = [normalize_record(d) for d in raw_docs]
    records = apply_post_filters(records, slo_status=slo_status, has_errors=has_errors)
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
    raw_facet: dict[str, Any],
) -> FilterFacetsResponse:
    def _str_list(key: str) -> list[str]:
        vals = [item["_id"] for item in raw_facet.get(key, []) if item.get("_id") is not None]
        return sorted({str(v) for v in vals})

    def _int_list(key: str) -> list[int]:
        vals = [
            int(item["_id"])
            for item in raw_facet.get(key, [])
            if item.get("_id") is not None and _as_int(item["_id"]) is not None
        ]
        return sorted(set(vals))

    bounds_list = raw_facet.get("bounds") or []
    bounds = bounds_list[0] if bounds_list else {}

    return FilterFacetsResponse(
        scope=scope,
        scope_counts=scope_counts,
        versions=_str_list("versions"),
        date_versions=_str_list("date_versions"),
        access_paths=_str_list("access_paths"),
        router_types=_str_list("router_types"),
        token_ratios=_str_list("token_ratios"),
        product_types=_str_list("product_types"),
        testcase_ids=_str_list("testcase_ids"),
        hw_info_ids=_str_list("hw_info_ids"),
        models=_str_list("models"),
        engines=_str_list("engines"),
        run_ids=_str_list("run_ids"),
        concurrencies=_int_list("concurrencies"),
        node_counts=_int_list("node_counts"),
        concurrency_min=_as_int(bounds.get("concurrency_min")),
        concurrency_max=_as_int(bounds.get("concurrency_max")),
        date_min=bounds.get("date_min"),
        date_max=bounds.get("date_max"),
    )


def build_compare_presets(series: list[PerfSeries]) -> list[ComparePreset]:
    presets: list[ComparePreset] = []
    baselines = [s for s in series if s.baseline]
    non_baselines = [s for s in series if not s.baseline]

    # 1. Baseline vs non-baseline with same testcase_id and topology
    for base in baselines:
        same_case_targets = [
            t
            for t in non_baselines
            if t.testcase_id == base.testcase_id and t.node_count == base.node_count
        ]
        if same_case_targets:
            topo_label = "单机" if base.node_count == 1 else f"{base.node_count}节点集群"
            target_vers = "/".join(t.version or t.execution_id for t in same_case_targets[:3])
            presets.append(
                ComparePreset(
                    id=f"ver-{base.execution_id}",
                    title=f"{topo_label}版本迭代：{base.version} 基线 vs {target_vers}",
                    description=f"同用例 {base.testcase_id} 下对比新版本相对基线的延迟与吞吐变化",
                    baseline_key=base.series_key,
                    target_keys=[t.series_key for t in same_case_targets[:3]],
                )
            )

    # 2. Gateway vs Direct on same version & node_count
    direct_series = [s for s in series if s.access_path == "direct"]
    for d in direct_series:
        gw_matches = [
            g
            for g in series
            if g.access_path == "gateway"
            and g.version == d.version
            and g.node_count == d.node_count
            and g.token_ratio == d.token_ratio
        ]
        if gw_matches:
            presets.append(
                ComparePreset(
                    id=f"gw-overhead-{d.execution_id}",
                    title=f"网关开销评估：{d.version} Direct 直连 vs Gateway",
                    description="同版本同硬件下，评估 Gateway 路由层引入的 TTFT 额外延迟与吞吐损耗",
                    baseline_key=d.series_key,
                    target_keys=[g.series_key for g in gw_matches[:2]],
                )
            )

    # 3. Baseline vs Baseline (cross-baseline comparison)
    if len(baselines) >= 2:
        presets.append(
            ComparePreset(
                id="cross-baseline",
                title="跨基线对比：单机基线 vs 集群基线",
                description="对比不同拓扑基线在重叠与各自并发区间上的延迟、吞吐与 SLO 表现",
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
