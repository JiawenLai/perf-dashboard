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
        assert health_data["counts"]["perf_latency"] >= 16

        info = await client.get("/api/v1/platform/info")
        assert info.status_code == 200
        info_data = info.json()
        assert any(m["id"] == "analytics" for m in info_data["modules"])
        assert any(p["id"] == "llm_inference" for p in info_data["metric_profiles"])

        facets = await client.get("/api/v1/filters?scope=all")
        assert facets.status_code == 200
        facets_data = facets.json()
        assert "v1.0.0" in facets_data["versions"]
        assert "v1.1.0" in facets_data["versions"]
        assert facets_data["scope_counts"]["single"] == 10
        assert facets_data["scope_counts"]["cluster"] == 6

        filtered = await client.get(
            "/api/v1/records",
            params={"scope": "single", "version": "v1.1.0", "access_path": "gateway"},
        )
        assert filtered.status_code == 200
        filtered_data = filtered.json()
        assert filtered_data["total"] == 4
        assert filtered_data["summary"]["slo_pass_count"] == 4

        series_res = await client.get("/api/v1/series")
        assert series_res.status_code == 200
        series_data = series_res.json()
        assert len(series_data["series"]) == 5
        assert len(series_data["presets"]) >= 3

        runs_res = await client.get("/api/v1/runs")
        assert runs_res.status_code == 200
        runs_data = runs_res.json()
        assert len(runs_data["runs"]) == 4
        assert "v1.0.0" in runs_data["baseline_versions"]
        single_v11 = next(r for r in runs_data["runs"] if r["run_id"] == "run-20261210-v1.1")
        assert single_v11["series_count"] == 2
        assert single_v11["record_count"] == 6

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
        assert cmp_data["summaries"][0]["verdict"] == "improved"
