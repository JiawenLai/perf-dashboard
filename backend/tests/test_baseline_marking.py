from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.modules.analytics.deps import get_perf_repository


class FakeBaselineRepo:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self.docs = docs

    async def find_docs_by_run_id(self, run_id: str) -> list[dict[str, Any]]:
        return [d for d in self.docs if (d.get("run_id") or d.get("execution_id")) == run_id]

    async def replace_existing_baseline_for_version_topology(
        self,
        *,
        version: str,
        is_single: bool,
        exclude_run_id: str,
    ) -> tuple[list[str], int]:
        replaced_ids: set[str] = set()
        modified = 0
        for d in self.docs:
            rid = str(d.get("run_id") or d.get("execution_id"))
            same_topo = (d.get("node_count", 1) == 1) if is_single else (d.get("node_count", 1) > 1)
            if (
                d.get("baseline")
                and d.get("version") == version
                and same_topo
                and rid != exclude_run_id
            ):
                d["baseline"] = False
                replaced_ids.add(rid)
                modified += 1
        return sorted(replaced_ids), modified

    async def update_run_baseline(
        self,
        *,
        run_id: str,
        baseline: bool,
    ) -> int:
        count = 0
        for d in self.docs:
            rid = str(d.get("run_id") or d.get("execution_id"))
            if rid == run_id:
                d["baseline"] = baseline
                count += 1
        return count


@pytest.mark.asyncio
async def test_set_run_baseline_locks_version_and_replaces_same_version_topology() -> None:
    fake_docs = [
        {
            "_id": "1",
            "execution_id": "exec-old",
            "run_id": "run-v1-old",
            "testcaseID": "tc-1",
            "concurrency": 16,
            "node_count": 1,
            "baseline": True,
            "version": "v1.0.0",
        },
        {
            "_id": "2",
            "execution_id": "exec-cluster",
            "run_id": "run-v1-cluster",
            "testcaseID": "tc-2",
            "concurrency": 16,
            "node_count": 4,
            "baseline": True,
            "version": "v1.0.0",
        },
        {
            "_id": "3",
            "execution_id": "exec-new",
            "run_id": "run-v1-new",
            "testcaseID": "tc-1",
            "concurrency": 16,
            "node_count": 1,
            "baseline": False,
            "version": "v1.0.0",
        },
        {
            "_id": "4",
            "execution_id": "exec-novers",
            "run_id": "run-no-version",
            "testcaseID": "tc-1",
            "concurrency": 16,
            "node_count": 1,
            "baseline": False,
            "version": None,
        },
    ]
    fake_repo = FakeBaselineRepo(fake_docs)
    app.dependency_overrides[get_perf_repository] = lambda: fake_repo
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Promote run-v1-new (v1.0.0 single); should replace run-v1-old only
            res = await client.patch(
                "/api/v1/runs/run-v1-new/baseline",
                json={"baseline": True, "replace_existing": True},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["baseline"] is True
            assert data["version"] == "v1.0.0"
            assert data["topology"] == "single"
            assert data["updated_count"] == 1
            assert data["replaced_run_ids"] == ["run-v1-old"]
            assert fake_docs[0]["baseline"] is False
            assert fake_docs[1]["baseline"] is True
            assert fake_docs[2]["baseline"] is True
            assert fake_docs[2]["version"] == "v1.0.0"

            # Cancel baseline
            res2 = await client.patch(
                "/api/v1/runs/run-v1-new/baseline",
                json={"baseline": False},
            )
            assert res2.status_code == 200
            assert fake_docs[2]["baseline"] is False

            # Missing version -> 422
            res422 = await client.patch(
                "/api/v1/runs/run-no-version/baseline",
                json={"baseline": True},
            )
            assert res422.status_code == 422

            # Unknown run -> 404
            res404 = await client.patch(
                "/api/v1/runs/non-existent/baseline",
                json={"baseline": True},
            )
            assert res404.status_code == 404
    finally:
        app.dependency_overrides.pop(get_perf_repository, None)
