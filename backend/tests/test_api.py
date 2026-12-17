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
        assert health_data["counts"]["perf_runs"] == 28
        assert health_data["counts"]["perf_benchmarks"] >= 500

        info = await client.get("/api/v1/platform/info")
        assert info.status_code == 200
        info_data = info.json()
        assert any(m["id"] == "analytics" for m in info_data["modules"])

        facets = await client.get("/api/v1/filters?scope=all")
        assert facets.status_code == 200
        facets_data = facets.json()
        assert "3.1.0_P" in facets_data["versions"]
        assert "3.2.0_P" in facets_data["versions"]
        assert "round_robin" in facets_data["router_algorithms"]
        assert "least_conn" in facets_data["router_algorithms"]
        assert facets_data["token_ratios"][:3] == ["1K:1K", "70K:1K", "300K:1K"]
        assert facets_data["scope_counts"]["single"] > 0
        assert facets_data["scope_counts"]["cluster"] > 0

        filtered = await client.get(
            "/api/v1/records",
            params={
                "scope": "cluster",
                "run_id": "run-20261216-3.2.0p-cluster",
                "version": "3.2.0_P",
                "router_type": "aggregate",
                "router_algorithm": "least_conn",
            },
        )
        assert filtered.status_code == 200
        filtered_data = filtered.json()
        assert filtered_data["total"] == 12
        first_rec = filtered_data["records"][0]
        assert first_rec["router_algorithm"] == "least_conn"
        assert first_rec["counts"]["total"] > 0
        assert first_rec["acg_lifecycle_us"]["req_to_mock"]["p90"] > 0
        assert first_rec["acg_lifecycle_us"]["resp_to_perf"]["p90"] > 0
        assert first_rec["p90_acg_overhead_ms"] > 0
        assert first_rec["slo"]["p90_acg_overhead_ms"] > 0

        # On-demand benchmark detail & Parquet trace query
        bm_id = first_rec["benchmark_id"]
        detail_res = await client.get("/api/v1/benchmarks/detail", params={"benchmark_id": bm_id})
        assert detail_res.status_code == 200
        detail_data = detail_res.json()
        assert detail_data["has_detail"] is True
        assert len(detail_data["time_buckets"]) > 0
        assert len(detail_data["by_node"]) == 3

        traces_res = await client.get(
            "/api/v1/benchmarks/traces",
            params={"benchmark_id": bm_id, "sort_by": "req_to_mock", "page_size": 10},
        )
        assert traces_res.status_code == 200
        traces_data = traces_res.json()
        assert traces_data["format"] == "parquet"
        assert traces_data["total"] == 400
        assert len(traces_data["items"]) == 10

        runs_res = await client.get("/api/v1/runs")
        assert runs_res.status_code == 200
        runs_data = runs_res.json()
        assert len(runs_data["runs"]) == 28
        assert runs_data["total"] == 28
        assert runs_data["stats"]["total_runs"] == 28
        assert runs_data["stats"]["baseline_count"] == 6
        assert "3.1.0_P" in runs_data["baseline_versions"]
        c320 = next(
            r for r in runs_data["runs"] if r["run_id"] == "run-20261216-3.2.0p-cluster"
        )
        assert c320["deploy_mode"] == "cluster"
        assert c320["node_count"] == 3
        assert c320["duration_s"] == 20700.0
        assert c320["build_info"]["git_branch"] == "release-acg-3.2.0-p"
        assert len(c320["capacity_summary"]) == 3

        # Single-table paginated runs list (zero join to perf_benchmarks)
        paged_res = await client.get(
            "/api/v1/runs",
            params={"page": 1, "page_size": 10, "sort_by": "duration_s", "sort_order": "desc"},
        )
        assert paged_res.status_code == 200
        paged = paged_res.json()
        assert len(paged["runs"]) == 10
        assert paged["total"] == 28
        assert paged["page"] == 1
        assert paged["page_size"] == 10
        assert paged["total_pages"] == 3
        assert all(r["record_count"] == 0 for r in paged["runs"])
        durations = [r["duration_s"] for r in paged["runs"]]
        assert all(d is not None and d > 0 for d in durations)
        assert durations == sorted(durations, reverse=True)

        filtered_runs_res = await client.get(
            "/api/v1/runs",
            params={"page": 1, "page_size": 10, "deploy_mode": "cluster", "test_mode": "soak"},
        )
        assert filtered_runs_res.status_code == 200
        filtered_runs = filtered_runs_res.json()
        assert filtered_runs["total"] >= 2
        assert all(
            r["deploy_mode"] == "cluster" and r["test_mode"] == "soak"
            for r in filtered_runs["runs"]
        )

        # Single-table time range filter (Grafana-style started_from / started_to)
        time_filtered_res = await client.get(
            "/api/v1/runs",
            params={
                "page": 1,
                "page_size": 20,
                "started_from": "2026-12-16T00:00:00Z",
                "started_to": "2026-12-17T23:59:59Z",
            },
        )
        assert time_filtered_res.status_code == 200
        time_filtered = time_filtered_res.json()
        assert 1 <= time_filtered["total"] < 28
        assert all(
            r["run_started_at"] is not None and r["run_started_at"] >= "2026-12-16T00:00:00"
            for r in time_filtered["runs"]
        )

        series_res = await client.get("/api/v1/series")
        assert series_res.status_code == 200
        series_data = series_res.json()
        assert len(series_data["presets"]) >= 3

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
        assert len(cmp_data["diff_rows"]) >= 3
