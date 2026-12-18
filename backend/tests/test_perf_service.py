import gzip
import json
from datetime import UTC, datetime

import duckdb

from app.modules.analytics.schemas import DataScope
from app.modules.analytics.service import (
    build_compare_presets,
    build_overview,
    build_records_response,
    build_run_summaries,
    build_series_list,
    compare_series,
    compute_metric_delta,
    filter_records,
    normalize_record,
    parse_series_key,
    parse_token_ratio,
    token_ratio_sort_key,
)
from app.modules.analytics.trace_loader import load_traces_paginated, resolve_trace_file_path


def _sample_run(
    *,
    run_id: str = "run-3.1.0p",
    version: str = "3.1.0_P",
    deploy_mode: str = "single",
    is_baseline: bool = False,
) -> dict:
    return {
        "run_id": run_id,
        "build_info": {
            "product": "ACG",
            "version": version,
            "build_time": "20261211123456",
            "git_branch": f"release-acg-{version.lower()}",
            "git_commit_id": "2ffd51d279b5d98143e04dfa07f4cd4b6bc97f0a",
        },
        "deploy_mode": deploy_mode,
        "is_baseline": is_baseline,
        "test_mode": "step_steady",
        "mode_config": {"ramp_up_s": 60, "steady_s": 300, "cooldown_s": 30},
        "env": {
            "hw_info_id": "hw-hci-acg-1n-16c64g",
            "testbed_id": "tb-single-01",
            "hardware": {"cpu_type": "x86_64", "vcpu": 16, "mem_gb": 64},
            "software": {"engine": "Mock-LLM-systemd", "model": "DeepSeek-V3-Mock"},
        },
        "slo": {
            "tier": "L2",
            "default": {"p90_acg_overhead_ms": 800, "success_rate_min": 0.99},
            "by_input": {"1K:1K": {"p90_acg_overhead_ms": 100, "success_rate_min": 0.99}},
        },
        "started_at": datetime(2026, 12, 11, 10, 0, tzinfo=UTC),
        "finished_at": datetime(2026, 12, 11, 11, 0, tzinfo=UTC),
    }


def _sample_bm(
    *,
    run_id: str,
    testcase_id: str,
    concurrency: int,
    p90_ttft: float,
    throughput: float,
    total: int = 200,
    failed: int = 0,
    cancelled: int = 0,
    access_path: str = "gateway",
    router_type: str = "aggregate",
    router_algorithm: str | None = "least_conn",
    token_label: str = "70K:1K",
    input_tokens: int = 71680,
    errors: dict[str, int] | None = None,
) -> dict:
    succeeded = total - failed - cancelled
    return {
        "benchmark_id": f"bm-{run_id}-{testcase_id}-c{concurrency}",
        "run_id": run_id,
        "testcase_id": testcase_id,
        "routing": {
            "access_path": access_path,
            "router_type": router_type,
            "algorithm": router_algorithm,
            "config": {},
        },
        "workload": {
            "input_tokens": input_tokens,
            "output_tokens": 1024,
            "label": token_label,
            "concurrency": concurrency,
        },
        "window": {
            "started_at": datetime(2026, 12, 11, 10, 0, tzinfo=UTC),
            "finished_at": datetime(2026, 12, 11, 10, 6, tzinfo=UTC),
            "duration_s": 390.0,
            "steady_start_s": 60,
            "steady_end_s": 360,
        },
        "counts": {
            "total": total,
            "succeeded": succeeded,
            "failed": failed,
            "cancelled": cancelled,
            "success_rate": round(succeeded / total, 4),
        },
        "metrics": {
            "ttft_ms": {
                "mean": p90_ttft * 0.75,
                "p50": p90_ttft * 0.7,
                "p90": p90_ttft,
                "p95": p90_ttft * 1.15,
                "p99": p90_ttft * 1.4,
                "max": p90_ttft * 1.8,
            },
            "e2el_ms": {"mean": 12000.0, "p50": 11500.0, "p90": 14000.0, "p99": 18000.0},
            "tpot_ms": {"mean": 20.0, "p50": 19.0, "p90": 24.0, "p99": 32.0},
            "itl_ms": {"mean": 19.5, "p50": 18.5, "p90": 25.0, "p99": 60.0, "max": 120.0},
            "throughput": {
                "total_tok_s": throughput,
                "completion_tok_s": throughput,
                "prompt_tok_s": throughput * 2.0,
                "per_req_tok_s": throughput / concurrency,
                "rps": throughput / 1024.0,
            },
        },
        "acg_lifecycle_us": (
            None
            if access_path == "direct"
            else {
                "req_to_mock": {"mean": 180000, "p50": 170000, "p90": 240000, "p99": 420000},
                "resp_to_perf": {"mean": 45000, "p50": 40000, "p90": 68000, "p99": 120000},
            }
        ),
        "resources": {"cpu_avg_pct": 50.0, "mem_peak_mb": 24000.0},
        "errors": {"dist": errors or {}, "details": []},
    }


def test_normalize_record_evaluates_run_slo_and_counts() -> None:
    run = _sample_run(is_baseline=True)
    passing = normalize_record(
        _sample_bm(
            run_id=run["run_id"],
            testcase_id="tc-1",
            concurrency=100,
            p90_ttft=1320,
            throughput=5520,
        ),
        run,
    )
    assert passing.slo_passed is True
    assert passing.slo_acg_passed is True
    assert passing.p90_acg_overhead_ms == 308.0
    assert passing.counts.total == 200
    assert passing.counts.succeeded == 200
    assert passing.deploy_mode == "single"
    assert passing.node_count == 1
    assert passing.acg_lifecycle_us is not None
    assert passing.acg_lifecycle_us.req_to_mock is not None

    # 1K:1K uses by_input override p90_acg_overhead_ms=100 (sample acg overhead is 308ms > 100ms)
    failing_1k = normalize_record(
        _sample_bm(
            run_id=run["run_id"],
            testcase_id="tc-1k",
            concurrency=400,
            p90_ttft=1350,
            throughput=8000,
            token_label="1K:1K",
            input_tokens=1024,
            failed=4,
            errors={"504_timeout": 4},
        ),
        run,
    )
    assert failing_1k.slo is not None and failing_1k.slo.p90_acg_overhead_ms == 100
    assert failing_1k.slo_acg_passed is False
    assert failing_1k.slo_success_passed is False
    assert failing_1k.slo_passed is False
    assert failing_1k.error_count == 4

    # Direct-to-mock skips ACG overhead check (only success_rate applies)
    direct_ok = normalize_record(
        _sample_bm(
            run_id=run["run_id"],
            testcase_id="tc-direct",
            concurrency=100,
            p90_ttft=220,
            throughput=6000,
            access_path="direct",
            router_type="direct",
            router_algorithm=None,
            token_label="1K:1K",
            input_tokens=1024,
        ),
        run,
    )
    assert direct_ok.p90_acg_overhead_ms is None
    assert direct_ok.slo_acg_passed is None
    assert direct_ok.slo_success_passed is True
    assert direct_ok.slo_passed is True


def test_compute_metric_delta_directionality() -> None:
    ttft_improved = compute_metric_delta(2000, 1500, lower_is_better=True)
    assert ttft_improved.abs_delta == -500
    assert ttft_improved.pct_delta == -25.0
    assert ttft_improved.improved is True

    tp_improved = compute_metric_delta(500, 625, lower_is_better=False)
    assert tp_improved.pct_delta == 25.0
    assert tp_improved.improved is True


def test_compare_series_aligns_concurrencies_and_tracks_slo_recovery() -> None:
    run_base = _sample_run(run_id="run-base", version="3.1.0_P", is_baseline=True)
    run_cand = _sample_run(run_id="run-cand", version="3.2.0_P", is_baseline=False)
    records = [
        normalize_record(
            _sample_bm(
                run_id="run-base",
                testcase_id="tc-gw",
                concurrency=100,
                p90_ttft=1320,
                throughput=4200,
            ),
            run_base,
        ),
        normalize_record(
            _sample_bm(
                run_id="run-base",
                testcase_id="tc-gw",
                concurrency=200,
                p90_ttft=2680,
                throughput=6100,
                failed=4,
                errors={"504_timeout": 4},
            ),
            run_base,
        ),
        normalize_record(
            _sample_bm(
                run_id="run-cand",
                testcase_id="tc-gw",
                concurrency=100,
                p90_ttft=1040,
                throughput=5100,
            ),
            run_cand,
        ),
        normalize_record(
            _sample_bm(
                run_id="run-cand",
                testcase_id="tc-gw",
                concurrency=200,
                p90_ttft=1850,
                throughput=7800,
            ),
            run_cand,
        ),
    ]
    series = build_series_list(records)
    assert len(series) == 2
    assert len(build_compare_presets(series)) >= 1

    base = next(s for s in series if s.baseline)
    target = next(s for s in series if not s.baseline)
    result = compare_series(base, [target])
    assert result.shared_concurrencies == [100, 200]
    assert result.summaries[0].verdict == "improved"
    assert result.summaries[0].slo_recovered_count == 1


def test_filter_records_and_run_summaries() -> None:
    run1 = _sample_run(run_id="run-310", version="3.1.0_P", is_baseline=True)
    run2 = _sample_run(
        run_id="run-320", version="3.2.0_P", deploy_mode="cluster", is_baseline=False
    )
    records = [
        normalize_record(
            _sample_bm(
                run_id="run-310",
                testcase_id="tc-gw",
                concurrency=100,
                p90_ttft=1200,
                throughput=4200,
            ),
            run1,
        ),
        normalize_record(
            _sample_bm(
                run_id="run-320",
                testcase_id="tc-gw",
                concurrency=400,
                p90_ttft=2600,
                throughput=9800,
                failed=6,
                errors={"504_timeout": 6},
            ),
            run2,
        ),
    ]
    failed_only = build_records_response(
        DataScope.ALL, filter_records(records, slo_status="failed", has_errors=True)
    )
    assert failed_only.total == 1
    assert failed_only.records[0].node_count == 3

    runs_res = build_run_summaries([run1, run2], records)
    assert len(runs_res.runs) == 2
    assert runs_res.baseline_versions == ["3.1.0_P"]
    assert parse_series_key("run-a::tc-b") == ("run-a", "tc-b")


def test_token_ratio_parsing_and_numeric_sorting() -> None:
    assert parse_token_ratio("1K:1K") == (1024, 1024)
    assert parse_token_ratio("70K:1K") == (71680, 1024)
    assert parse_token_ratio("300K:1K") == (307200, 1024)
    assert sorted(["300K:1K", "1K:1K", "70K:1K"], key=token_ratio_sort_key) == [
        "1K:1K",
        "70K:1K",
        "300K:1K",
    ]


def test_trace_loader_supports_parquet_jsonl_and_blocks_traversal(tmp_path) -> None:
    assert resolve_trace_file_path(str(tmp_path), "../etc/passwd") is None
    assert resolve_trace_file_path(str(tmp_path), "/etc/passwd") is None

    # 1. Test Parquet via DuckDB
    pq_file = tmp_path / "run-a" / "demo.parquet"
    pq_file.parent.mkdir(parents=True)
    con = duckdb.connect(":memory:")
    con.execute(
        """
        CREATE TABLE t (
            req_id VARCHAR, trace_id VARCHAR, offset_s DOUBLE, phase VARCHAR,
            status VARCHAR, http_status INTEGER, error_msg VARCHAR,
            node_loadgen VARCHAR, node_outer VARCHAR, node_inner VARCHAR, node_mock VARCHAR,
            ttft_us BIGINT, e2el_us BIGINT, itl_p99_us BIGINT,
            req_to_mock_us BIGINT, resp_to_perf_us BIGINT,
            O0 BIGINT, OBF BIGINT, OBL BIGINT, OLF BIGINT, OLL BIGINT, O1 BIGINT,
            I0 BIGINT, IBF BIGINT, IBL BIGINT, ILF BIGINT, ILL BIGINT, I1 BIGINT,
            I2 BIGINT, I3 BIGINT, O2 BIGINT, O3 BIGINT
        )
        """
    )
    for i in range(5):
        con.execute(
            "INSERT INTO t VALUES (" + ",".join(["?"] * 32) + ")",
            [
                f"req-{i:04d}",
                f"tr-{i:04d}",
                float(i * 10),
                "steady",
                "timeout" if i == 2 else "ok",
                504 if i == 2 else 200,
                "504 timeout" if i == 2 else None,
                "vm-lg",
                "acg-node-03",
                "acg-node-01",
                "vm-mock",
                600000 + i * 50000,
                9000000,
                42000,
                200000 + i * 10000,
                50000 + i * 5000,
                1000,
                1100,
                2000,
                3000,
                3100,
                3200,
                3300,
                3400,
                4000,
                4500,
                4600,
                4700,
                9000,
                9200,
                9300,
                9500,
            ],
        )
    con.execute(f"COPY t TO '{pq_file}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.close()

    total_err, err_items = load_traces_paginated(
        str(tmp_path), "run-a/demo.parquet", status="error", page=1, page_size=10
    )
    assert total_err == 1
    assert err_items[0].req_id == "req-0002"
    assert err_items[0].acg_us is not None and err_items[0].acg_us["O0"] == 1000

    total_all, page1 = load_traces_paginated(
        str(tmp_path), "run-a/demo.parquet", sort_by="req_to_mock", page=1, page_size=2
    )
    assert total_all == 5
    assert [x.req_id for x in page1] == ["req-0004", "req-0003"]

    # 2. Test .jsonl.gz fallback
    gz_file = tmp_path / "run-a" / "demo.jsonl.gz"
    with gzip.open(gz_file, "wt", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "req_id": "req-gz-1",
                    "trace_id": "tr-gz-1",
                    "offset_s": 12.0,
                    "phase": "steady",
                    "status": "ok",
                    "http_status": 200,
                    "nodes": {"outer": "acg-node-01"},
                    "client_us": {"ttft": 550000, "e2el": 8000000},
                    "acg_us": {"O0": 100, "I1": 400, "I2": 900, "O3": 1100},
                }
            )
            + "\n"
        )
    gz_total, gz_items = load_traces_paginated(
        str(tmp_path), "run-a/demo.jsonl.gz", file_format="jsonl.gz", page=1, page_size=5
    )
    assert gz_total == 1
    assert gz_items[0].req_to_mock_us == 300
    assert gz_items[0].resp_to_perf_us == 200


def test_build_run_summaries_single_table_preserves_order_and_duration() -> None:
    short_run = _sample_run(run_id="run-short", version="3.2.0_P", deploy_mode="single")
    short_run["started_at"] = datetime(2026, 12, 16, 10, 0, tzinfo=UTC)
    short_run["finished_at"] = datetime(2026, 12, 16, 10, 30, tzinfo=UTC)

    long_run = _sample_run(
        run_id="run-long", version="3.1.0_P", deploy_mode="cluster", is_baseline=True
    )
    long_run["started_at"] = datetime(2026, 12, 10, 10, 0, tzinfo=UTC)
    long_run["finished_at"] = datetime(2026, 12, 10, 14, 15, tzinfo=UTC)

    res = build_run_summaries(
        [long_run, short_run],
        [],
        preserve_order=True,
        total=28,
        page=2,
        page_size=10,
    )
    assert [r.run_id for r in res.runs] == ["run-long", "run-short"]
    assert res.runs[0].duration_s == 15300.0
    assert res.runs[1].duration_s == 1800.0
    assert res.runs[0].record_count == 0
    assert res.total == 28
    assert res.page == 2
    assert res.page_size == 10
    assert res.total_pages == 3
    assert res.baseline_versions == ["3.1.0_P"]


def test_overview_aggregates_selected_window_and_preserves_recent_runs() -> None:
    meta = {"stats": {}, "baseline_versions": [], "available_test_modes": []}
    empty = build_overview(meta, {}, [], [], [])
    assert empty.requests == empty.traces == empty.benchmarks == 0
    assert empty.recent == empty.trend == []
    assert empty.performance.success_rate is None

    run = _sample_run()
    run["started_at"] = datetime(2026, 12, 11, 10, 30, tzinfo=UTC)
    outside = _sample_run(run_id="outside")
    first = _sample_bm(
        run_id=run["run_id"], testcase_id="a", concurrency=100, p90_ttft=1000, throughput=5120,
    )
    second = _sample_bm(
        run_id=run["run_id"], testcase_id="b", concurrency=200, p90_ttft=2000, throughput=10240,
        total=100, failed=50, access_path="direct",
    )
    other = _sample_bm(
        run_id=outside["run_id"], testcase_id="a", concurrency=100, p90_ttft=5000, throughput=30000,
    )
    overview = build_overview(
        meta, {"benchmarks": 3}, [outside, run], [run], [first, second, other],
    )
    perf = overview.performance
    assert overview.benchmarks == 3
    assert perf.benchmarks == 2
    assert overview.recent[0].benchmarks == 1
    assert (perf.slo_passed, perf.slo_failed) == (1, 1)
    assert perf.success_rate == 250 / 300
    assert perf.mean_ttft_ms == 900
    assert perf.mean_gateway_ms == 225
    assert perf.mean_rps == 7.5
    assert overview.peak is not None
    assert overview.peak.benchmark_id == second["benchmark_id"]
    assert overview.peak.rps == 10
    assert overview.trend[0].started_at == run["started_at"].replace(minute=0)
    assert overview.trend[0].slo_rate == 0.5
