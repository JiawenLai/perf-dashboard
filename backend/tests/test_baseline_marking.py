from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.modules.analytics.deps import get_perf_repository


class FakeBaselineRepo:
    def __init__(self, runs: list[dict[str, Any]]) -> None:
        self.runs = runs

    async def list_versions(self) -> list[str]:
        return ["3.2.0_P", "3.1.0_P"]

    async def find_run_by_id(self, run_id: str) -> dict[str, Any] | None:
        return next((r for r in self.runs if r["run_id"] == run_id), None)

    async def replace_existing_baseline_for_version_mode(
        self,
        *,
        version: str,
        deploy_mode: str,
        exclude_run_id: str,
    ) -> tuple[list[str], int]:
        replaced_ids: list[str] = []
        for r in self.runs:
            r_ver = (r.get("build_info") or {}).get("version")
            if (
                r.get("is_baseline")
                and r_ver == version
                and r.get("deploy_mode") == deploy_mode
                and r["run_id"] != exclude_run_id
            ):
                r["is_baseline"] = False
                replaced_ids.append(r["run_id"])
        return sorted(replaced_ids), len(replaced_ids)

    async def update_run_baseline(self, *, run_id: str, baseline: bool) -> int:
        for r in self.runs:
            if r["run_id"] == run_id:
                r["is_baseline"] = baseline
                return 1
        return 0


@pytest.mark.asyncio
async def test_set_run_baseline_locks_version_and_replaces_same_version_mode() -> None:
    fake_runs = [
        {
            "run_id": "run-v1-old",
            "build_info": {"product": "ACG", "version": "3.2.0_P"},
            "deploy_mode": "single",
            "is_baseline": True,
        },
        {
            "run_id": "run-v1-cluster",
            "build_info": {"product": "ACG", "version": "3.2.0_P"},
            "deploy_mode": "cluster",
            "is_baseline": True,
        },
        {
            "run_id": "run-v1-new",
            "build_info": {"product": "ACG", "version": "3.2.0_P"},
            "deploy_mode": "single",
            "is_baseline": False,
        },
        {
            "run_id": "run-no-version",
            "build_info": {"product": "ACG", "version": None},
            "deploy_mode": "single",
            "is_baseline": False,
        },
    ]
    fake_repo = FakeBaselineRepo(fake_runs)
    app.dependency_overrides[get_perf_repository] = lambda: fake_repo
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            wrong_version = await client.patch(
                "/api/v1/runs/run-v1-new/baseline?version=3.1.0_P",
                json={"baseline": True, "replace_existing": True},
            )
            assert wrong_version.status_code == 404
            assert fake_runs[0]["is_baseline"] is True
            assert fake_runs[2]["is_baseline"] is False

            res = await client.patch(
                "/api/v1/runs/run-v1-new/baseline",
                json={"baseline": True, "replace_existing": True},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["baseline"] is True
            assert data["version"] == "3.2.0_P"
            assert data["deploy_mode"] == "single"
            assert data["updated_count"] == 1
            assert data["replaced_run_ids"] == ["run-v1-old"]
            assert fake_runs[0]["is_baseline"] is False
            assert fake_runs[1]["is_baseline"] is True
            assert fake_runs[2]["is_baseline"] is True

            res2 = await client.patch(
                "/api/v1/runs/run-v1-new/baseline",
                json={"baseline": False},
            )
            assert res2.status_code == 200
            assert fake_runs[2]["is_baseline"] is False

            res422 = await client.patch(
                "/api/v1/runs/run-no-version/baseline",
                json={"baseline": True},
            )
            assert res422.status_code == 422

            res404 = await client.patch(
                "/api/v1/runs/non-existent/baseline",
                json={"baseline": True},
            )
            assert res404.status_code == 404
    finally:
        app.dependency_overrides.pop(get_perf_repository, None)
