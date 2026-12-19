import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_live_api_endpoints() -> None:
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        health = await client.get("/api/v1/health")
        assert health.status_code == 200
        health_data = health.json()
        assert health_data["mongodb_connected"] is True
        # deploy/mongo-seed.js exercises isolation across versions. The imported
        # fast-run dataset below covers the production single-version layout.
        if health_data["counts"]["perf_runs"] == 28:
            assert health_data["counts"]["perf_benchmarks"] == 523
            await _check_seed_versions(client)
            return
        assert health_data["counts"]["perf_runs"] == 5
        assert health_data["counts"]["perf_benchmarks"] == 270

        info = await client.get("/api/v1/platform/info")
        assert info.status_code == 200
        info_data = info.json()
        assert any(m["id"] == "analytics" for m in info_data["modules"])

        overview = await client.get("/api/v1/analytics/overview")
        assert overview.status_code == 200
        summary = overview.json()
        assert summary["stats"]["total_runs"] == health_data["counts"]["perf_runs"]
        assert summary["benchmarks"] == health_data["counts"]["perf_benchmarks"]
        assert summary["requests"] > 0
        assert len(summary["recent"]) == 5
        assert summary["recent"][0]["benchmarks"] > 0
        assert summary["performance"]["benchmarks"] == summary["benchmarks"]
        assert summary["trend"]

        outside_range = await client.get(
            "/api/v1/analytics/overview", params={"started_to": "2000-01-01T00:00:00Z"}
        )
        assert outside_range.status_code == 200
        assert outside_range.json()["performance"]["benchmarks"] == 0
        assert outside_range.json()["recent"] == summary["recent"]

        facets = await client.get("/api/v1/filters?scope=all")
        assert facets.status_code == 200
        facets_data = facets.json()
        assert facets_data["versions"] == ["3.2.0_P"]
        assert facets_data["router_algorithms"] == ["cost_first", "round_robin"]
        assert facets_data["router_types"] == ["aggregate", "direct", "semantic"]
        assert facets_data["access_paths"] == ["direct", "gateway"]
        assert facets_data["test_modes"] == ["step_steady"]
        assert facets_data["token_ratios"][:3] == ["1K:1K", "70K:1K", "300K:1K"]
        assert facets_data["scope_counts"]["single"] == 150
        assert facets_data["scope_counts"]["cluster"] == 120
        assert facets_data["scope_counts"]["single_baseline"] == 0
        assert facets_data["scope_counts"]["cluster_baseline"] == 0

        filtered = await client.get(
            "/api/v1/records",
            params={
                "scope": "cluster",
                "run_id": "run-20261214-cluster-r1",
                "version": "3.2.0_P",
                "router_type": "aggregate",
                "router_algorithm": "round_robin",
            },
        )
        assert filtered.status_code == 200
        filtered_data = filtered.json()
        assert filtered_data["total"] == 30
        first_rec = filtered_data["records"][0]
        assert first_rec["router_algorithm"] == "round_robin"
        assert first_rec["counts"]["total"] > 0
        assert first_rec["acg_lifecycle_us"]["req_to_mock"]["p90"] > 0
        assert first_rec["acg_lifecycle_us"]["resp_to_perf"]["p90"] > 0
        assert first_rec["p90_acg_overhead_ms"] > 0
        assert first_rec["slo"]["p90_acg_overhead_ms"] == 1000.0
        assert first_rec["slo"]["success_rate_min"] == 1.0

        # On-demand benchmark detail & Parquet trace query
        bm_id = first_rec["benchmark_id"]
        detail_res = await client.get("/api/v1/benchmarks/detail", params={"benchmark_id": bm_id})
        assert detail_res.status_code == 200
        detail_data = detail_res.json()
        assert detail_data["has_detail"] is True
        assert len(detail_data["time_buckets"]) == 6
        assert detail_data["by_node"] == []

        traces_res = await client.get(
            "/api/v1/benchmarks/traces",
            params={"benchmark_id": bm_id, "sort_by": "req_to_mock", "page_size": 10},
        )
        assert traces_res.status_code == 200
        traces_data = traces_res.json()
        assert traces_data["format"] == "parquet"
        assert traces_data["total"] == first_rec["counts"]["total"]
        assert len(traces_data["items"]) == 10
        assert all(item["phase"] == "steady" for item in traces_data["items"])

        runs_res = await client.get("/api/v1/runs")
        assert runs_res.status_code == 200
        runs_data = runs_res.json()
        assert len(runs_data["runs"]) == 5
        assert runs_data["total"] == 5
        assert runs_data["stats"]["total_runs"] == 5
        assert runs_data["stats"]["baseline_count"] == 0
        assert runs_data["baseline_versions"] == []
        c3r1 = next(
            r for r in runs_data["runs"] if r["run_id"] == "run-20261214-cluster-r1"
        )
        assert c3r1["deploy_mode"] == "cluster"
        assert c3r1["node_count"] == 3
        assert c3r1["duration_s"] > 0
        assert c3r1["build_info"]["version"] == "3.2.0_P"
        assert c3r1["build_info"]["git_branch"] == "release-acg-3.2.0-p"
        assert len(c3r1["capacity_summary"]) == 3

        # Single-table paginated runs list (zero join to perf_benchmarks)
        paged_res = await client.get(
            "/api/v1/runs",
            params={"page": 1, "page_size": 10, "sort_by": "duration_s", "sort_order": "desc"},
        )
        assert paged_res.status_code == 200
        paged = paged_res.json()
        assert len(paged["runs"]) == 5
        assert paged["total"] == 5
        assert paged["page"] == 1
        assert paged["page_size"] == 10
        assert paged["total_pages"] == 1
        assert all(r["record_count"] == 0 for r in paged["runs"])
        durations = [r["duration_s"] for r in paged["runs"]]
        assert all(d is not None and d > 0 for d in durations)
        assert durations == sorted(durations, reverse=True)

        filtered_runs_res = await client.get(
            "/api/v1/runs",
            params={
                "page": 1,
                "page_size": 10,
                "deploy_mode": "cluster",
                "test_mode": "step_steady",
            },
        )
        assert filtered_runs_res.status_code == 200
        filtered_runs = filtered_runs_res.json()
        assert filtered_runs["total"] == 2
        assert all(
            r["deploy_mode"] == "cluster" and r["test_mode"] == "step_steady"
            for r in filtered_runs["runs"]
        )

        # Single-table time range filter (Grafana-style started_from / started_to)
        time_filtered_res = await client.get(
            "/api/v1/runs",
            params={
                "page": 1,
                "page_size": 20,
                "started_from": "2026-12-14T00:00:00Z",
                "started_to": "2026-12-14T23:59:59Z",
            },
        )
        assert time_filtered_res.status_code == 200
        time_filtered = time_filtered_res.json()
        assert time_filtered["total"] == 2
        assert all(
            r["run_started_at"] is not None and r["run_started_at"] >= "2026-12-14T00:00:00"
            for r in time_filtered["runs"]
        )

        series_res = await client.get("/api/v1/series")
        assert series_res.status_code == 200
        series_data = series_res.json()
        assert len(series_data["series"]) == 27
        assert len(series_data["presets"]) == 3

        preset = series_data["presets"][0]
        cmp_res = await client.post(
            "/api/v1/compare",
            json={
                "baseline_key": preset["baseline_key"],
                "target_keys": preset["target_keys"],
            },
        )
        assert cmp_res.status_code == 200
        cmp_data = cmp_res.json()
        assert cmp_data["baseline"]["series_key"] == preset["baseline_key"]
        assert len(cmp_data["diff_rows"]) == 10


async def _check_seed_versions(client: AsyncClient) -> None:
    async def get(path: str, **params: str) -> dict:
        response = await client.get(f"/api/v1/{path}", params=params)
        assert response.status_code == 200, path
        return response.json()

    expected = {
        "3.3.0_DEV": (3, 51),
        "3.2.0_P": (6, 130),
        "3.2.1_RC1": (4, 66),
        "3.1.0_P": (6, 119),
        "3.0.0_P": (5, 91),
        "2.9.0_P": (4, 66),
    }
    versions = (await get("versions"))["versions"]
    assert versions == list(expected)
    latest, older = versions[:2]
    assert (await get("versions/counts")) == {"runs": 3, "benchmarks": 51}
    assert (await get("analytics/overview"))["benchmarks"] == 51
    filtered = await get(
        "runs", version=older, q="集群 爬坡稳态", include_stats="true", page="1"
    )
    assert filtered["total"] == 1
    cluster = filtered["runs"][0]
    assert cluster["test_mode"] == "step_steady" and cluster["deploy_mode"] == "cluster"
    assert cluster["slo"]["by_input"] == {}
    assert (cluster["slo_pass_count"], cluster["slo_fail_count"]) == (35, 13)
    marked = set()
    series = {}
    for version, (run_count, points) in expected.items():
        counts = await get("versions/counts", version=version)
        assert counts == {"runs": run_count, "benchmarks": points}
        runs = await get("runs", version=version, page="1", page_size="10")
        assert runs["total"] == runs["stats"]["total_runs"] == len(runs["runs"]) == run_count
        assert all(r["build_info"]["version"] == version for r in runs["runs"])
        summary = await get("analytics/overview", version=version)
        assert summary["stats"]["total_runs"] == run_count
        assert summary["benchmarks"] == summary["performance"]["benchmarks"] == points
        assert len(summary["recent"]) == min(run_count, 5)
        assert all(r["version"] == version for r in summary["recent"])
        facets = await get("filters", version=version)
        assert facets["versions"] == [version]
        assert facets["scope_counts"]["all"] == points
        records = await get("records", version=version)
        assert records["total"] == points
        assert {r["version"] for r in records["records"]} == {version}
        marked.update(r["benchmark_id"] for r in records["records"] if r["baseline"])
        curves = (await get("series", version=version))["series"]
        assert {s["version"] for s in curves} == {version}
        series[version] = {s["testcase_id"]: s["series_key"] for s in curves}

    evolution = await get("baselines/evolution")
    assert marked == {r["benchmark_id"] for r in evolution["records"]}
    assert (await get("records", version="unknown"))["total"] == 0
    run = "run-20261217-3.3.0dev-cluster-mix"
    assert (await get("versions", run_id=run))["run_version"] == latest
    assert (await get("records", version=older, run_id=run))["total"] == 0
    point = "bm-330cm-acg_gw_aggregate_least_conn_1k_1k-c600"
    for endpoint in ("benchmarks/detail", "benchmarks/traces"):
        denied = await client.get(
            f"/api/v1/{endpoint}", params={"benchmark_id": point, "version": older}
        )
        assert denied.status_code == 404
        result = await get(endpoint, version=latest, benchmark_id=point)
        assert result["benchmark_id"] == point
        if endpoint.endswith("traces"):
            assert result["items"]

    common = sorted(series[older].keys() & series[latest].keys())[0]
    payload = {"baseline_key": series[older][common], "target_keys": [series[latest][common]]}
    compare = "/api/v1/compare"
    assert (await client.post(compare, json=payload)).status_code == 404
    allowed = await client.post(
        compare, params={"base_version": older, "version": latest}, json=payload
    )
    assert allowed.status_code == 200
    assert allowed.json()["baseline"]["version"] == older
