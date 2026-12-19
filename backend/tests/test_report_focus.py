import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


@pytest.mark.asyncio
async def test_team_focus_is_scoped_atomic_and_independent_of_results(mongo):
    host, port = mongo.client.address
    app = create_app(Settings(mongo_uri=f"mongodb://{host}:{port}", mongo_db=mongo.name))
    runs = [
        {"run_id": "one", "build_info": {"version": "v1"}},
        {"run_id": "two", "build_info": {"version": "v1"}},
    ]
    points = [
        {"run_id": "one", "benchmark_id": "a"},
        {"run_id": "one", "benchmark_id": "b"},
        {"run_id": "two", "benchmark_id": "c"},
    ]
    mongo.perf_runs.insert_many(runs)
    mongo.perf_benchmarks.insert_many(points)
    path = "/api/v1/focus/runs/one"
    url = path + "?version=v1"
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as teammate,
    ):
        change = {"benchmark_id": "a", "focused": True}
        assert (await client.get(path)).status_code == 422
        assert (await client.get(path + "?version=v2")).status_code == 404
        assert (await client.patch(path + "?version=v2", json=change)).status_code == 404
        foreign = {"benchmark_id": "c", "focused": True}
        assert (await client.patch(url, json=foreign)).status_code == 404
        assert (await client.patch(url, json={**change, "focused": "false"})).status_code == 422
        assert (await client.get(url)).json() == {"benchmark_ids": []}
        assert (await client.patch(url, json=change)).json() == {"benchmark_ids": ["a"]}
        first, second = await asyncio.gather(
            client.patch(url, json=change),
            teammate.patch(url, json={**change, "benchmark_id": "b"}),
        )
        assert first.status_code == second.status_code == 200
        assert sorted((await teammate.get(url)).json()["benchmark_ids"]) == ["a", "b"]
        assert (await client.get(url.replace("one", "two"))).json() == {"benchmark_ids": []}
        for _ in range(2):
            removed = await teammate.patch(url, json={**change, "focused": False})
            assert removed.json() == {"benchmark_ids": ["b"]}
        assert (await client.get(url)).json() == {"benchmark_ids": ["b"]}
    assert list(mongo.perf_runs.find()) == runs
    assert list(mongo.perf_benchmarks.find()) == points
