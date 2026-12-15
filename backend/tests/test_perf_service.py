from datetime import UTC, datetime

from app.modules.analytics.repository import PerfRepository
from app.modules.analytics.schemas import DataScope
from app.modules.analytics.service import (
    build_compare_presets,
    build_records_response,
    build_run_summaries,
    build_series_list,
    compare_series,
    compute_metric_delta,
    normalize_record,
    parse_series_key,
)


def _sample_doc(
    *,
    execution_id: str,
    testcase_id: str,
    concurrency: int,
    p90_ttft: float,
    throughput: float,
    success_rate: float = 1.0,
    baseline: bool = False,
    version: str = "v1.0.0",
    node_count: int = 1,
    access_path: str = "gateway",
    router_type: str = "semantic",
    errors: dict[str, int] | None = None,
) -> dict:
    return {
        "_id": f"{execution_id}-{testcase_id}-{concurrency}",
        "execution_id": execution_id,
        "run_id": f"run-{version}",
        "testcaseID": testcase_id,
        "concurrency": concurrency,
        "node_count": node_count,
        "baseline": baseline,
        "version": version,
        "date_version": "20261201",
        "product_type": "ACG-Standard" if node_count == 1 else "ACG-Cluster",
        "access_path": access_path,
        "router_type": router_type,
        "token_ratio": "1024:512",
        "hw_info_id": "hw-single-h100-01",
        "mean_TTFT": p90_ttft * 0.75,
        "P90_TTFT": p90_ttft,
        "mean_throughput": throughput / concurrency,
        "throughput": throughput,
        "mean_E2EL": 12000.0,
        "P90_E2EL": 14000.0,
        "success_rate": success_rate,
        "slo": {"tier": "L1", "p90_ttft_ms": 2000, "success_rate_min": 0.99},
        "env_key_software_config": {"model": "Qwen2.5-72B-Instruct", "engine": "vLLM 0.6.4"},
        "env_key_hardware_config": {"gpu": "8x H100 80GB"},
        "run_started_at": datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        "custom": {
            "sample_count": 150,
            "duration_s": 300.0,
            "resource_metrics": {"cpu_avg_pct": 50.0, "mem_peak_mb": 24000.0},
            "errors": {"dist": errors or {}, "details": []},
        },
    }


def test_normalize_record_evaluates_slo_and_errors() -> None:
    passing = normalize_record(
        _sample_doc(
            execution_id="exec-1",
            testcase_id="tc-1",
            concurrency=16,
            p90_ttft=1320,
            throughput=552,
            success_rate=1.0,
            baseline=True,
        )
    )
    assert passing.slo_passed is True
    assert passing.error_count == 0
    assert passing.topology == "single"

    failing = normalize_record(
        _sample_doc(
            execution_id="exec-1",
            testcase_id="tc-1",
            concurrency=32,
            p90_ttft=2680,
            throughput=697.6,
            success_rate=0.98,
            errors={"504_timeout": 3},
        )
    )
    assert failing.slo_ttft_passed is False
    assert failing.slo_success_passed is False
    assert failing.slo_passed is False
    assert failing.error_count == 3


def test_compute_metric_delta_directionality() -> None:
    ttft_improved = compute_metric_delta(2000, 1500, lower_is_better=True)
    assert ttft_improved.abs_delta == -500
    assert ttft_improved.pct_delta == -25.0
    assert ttft_improved.improved is True

    tp_improved = compute_metric_delta(500, 625, lower_is_better=False)
    assert tp_improved.pct_delta == 25.0
    assert tp_improved.improved is True

    tp_regressed = compute_metric_delta(500, 400, lower_is_better=False)
    assert tp_regressed.improved is False


def test_compare_series_aligns_concurrencies_and_tracks_slo_recovery() -> None:
    docs = [
        _sample_doc(
            execution_id="exec-base",
            testcase_id="tc-gw",
            concurrency=16,
            p90_ttft=1320,
            throughput=552,
            success_rate=1.0,
            baseline=True,
            version="v1.0.0",
        ),
        _sample_doc(
            execution_id="exec-base",
            testcase_id="tc-gw",
            concurrency=32,
            p90_ttft=2680,
            throughput=697.6,
            success_rate=0.98,
            baseline=True,
            version="v1.0.0",
            errors={"504_timeout": 3},
        ),
        _sample_doc(
            execution_id="exec-v11",
            testcase_id="tc-gw",
            concurrency=16,
            p90_ttft=1040,
            throughput=627.2,
            success_rate=1.0,
            baseline=False,
            version="v1.1.0",
        ),
        _sample_doc(
            execution_id="exec-v11",
            testcase_id="tc-gw",
            concurrency=32,
            p90_ttft=1920,
            throughput=848.0,
            success_rate=0.995,
            baseline=False,
            version="v1.1.0",
            errors={"504_timeout": 1},
        ),
    ]
    series = build_series_list([normalize_record(d) for d in docs])
    assert len(series) == 2

    presets = build_compare_presets(series)
    assert len(presets) >= 1

    base = next(s for s in series if s.baseline)
    target = next(s for s in series if not s.baseline)
    result = compare_series(base, [target])

    assert result.shared_concurrencies == [16, 32]
    assert len(result.summaries) == 1
    summary = result.summaries[0]
    assert summary.verdict == "improved"
    assert summary.slo_recovered_count == 1
    assert summary.avg_p90_ttft_pct_delta is not None and summary.avg_p90_ttft_pct_delta < 0
    assert summary.avg_throughput_pct_delta is not None and summary.avg_throughput_pct_delta > 0


def test_build_records_response_post_filters() -> None:
    docs = [
        _sample_doc(
            execution_id="exec-1",
            testcase_id="tc-1",
            concurrency=8,
            p90_ttft=500,
            throughput=350,
            success_rate=1.0,
        ),
        _sample_doc(
            execution_id="exec-1",
            testcase_id="tc-1",
            concurrency=32,
            p90_ttft=2600,
            throughput=700,
            success_rate=0.97,
            errors={"504_timeout": 2},
        ),
    ]
    failed_only = build_records_response(DataScope.ALL, docs, slo_status="failed")
    assert failed_only.total == 1
    assert failed_only.records[0].concurrency == 32

    with_errors = build_records_response(DataScope.ALL, docs, has_errors=True)
    assert with_errors.total == 1
    assert with_errors.summary.total_errors == 2


def test_build_mongo_filter_and_series_key_parsing() -> None:
    flt = PerfRepository.build_mongo_filter(
        baseline=True,
        versions=["v1.0.0"],
        concurrency_min=8,
        concurrency_max=64,
        keyword="v1.0.0",
    )
    assert "$and" in flt
    assert parse_series_key("exec-a::tc-b") == ("exec-a", "tc-b")


def test_build_run_summaries_groups_by_run_id() -> None:
    docs = [
        _sample_doc(
            execution_id="exec-base",
            testcase_id="tc-gw",
            concurrency=16,
            p90_ttft=1200,
            throughput=520,
            baseline=True,
            version="v1.0.0",
        ),
        _sample_doc(
            execution_id="exec-v11",
            testcase_id="tc-gw",
            concurrency=16,
            p90_ttft=980,
            throughput=640,
            baseline=False,
            version="v1.1.0",
        ),
        _sample_doc(
            execution_id="exec-v11",
            testcase_id="tc-direct",
            concurrency=16,
            p90_ttft=820,
            throughput=700,
            baseline=False,
            version="v1.1.0",
            access_path="direct",
            router_type="direct",
        ),
    ]
    summary = build_run_summaries([normalize_record(d) for d in docs])
    assert len(summary.runs) == 2
    assert summary.baseline_versions == ["v1.0.0"]
    v11_run = next(r for r in summary.runs if r.run_id == "run-v1.1.0")
    assert v11_run.record_count == 2
    assert v11_run.series_count == 2
    assert sorted(v11_run.testcase_ids) == ["tc-direct", "tc-gw"]
    assert v11_run.best_p90_ttft == 820.0
    assert v11_run.max_throughput == 700.0
