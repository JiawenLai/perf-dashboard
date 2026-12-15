from typing import Any

import pytest
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient

from app.core.events import DomainEvent, EventBus
from app.core.metrics import (
    LLM_INFERENCE_PROFILE,
    MetricDefinition,
    MetricProfile,
    create_default_metric_registry,
)
from app.core.module import BackendModule, ModuleRegistry
from app.core.runner import RunnerDescriptor, RunnerRegistry
from app.main import app
from app.modules.analytics.deps import get_perf_repository
from app.modules.analytics.events import BASELINE_UPDATED_EVENT


class DummyRunner:
    descriptor = RunnerDescriptor(
        id="dummy-http",
        display_name="Dummy HTTP Runner",
        description="Test runner plugin",
        supported_profiles=("http_api",),
    )

    def validate_config(self, config: dict[str, Any]) -> None:
        if "target_url" not in config:
            raise ValueError("target_url is required")

    async def execute(self, task_id: str, config: dict[str, Any]) -> dict[str, Any]:
        return {"task_id": task_id, "status": "completed"}

    async def cancel(self, task_id: str) -> bool:
        return True


@pytest.mark.asyncio
async def test_platform_info_endpoint_reports_modules_and_profiles() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/v1/platform/info")
        assert res.status_code == 200
        data = res.json()
        assert data["api_v1_prefix"] == "/api/v1"
        assert [m["id"] for m in data["modules"]] == ["analytics"]
        assert any(p["id"] == "llm_inference" for p in data["metric_profiles"])
        assert data["runners"] == []


@pytest.mark.asyncio
async def test_event_bus_publish_subscribe_and_wildcard() -> None:
    bus = EventBus()
    received: list[str] = []

    async def on_specific(event: DomainEvent) -> None:
        received.append(f"specific:{event.event_name}:{event.payload['id']}")

    async def on_any(event: DomainEvent) -> None:
        received.append(f"any:{event.event_name}")

    bus.subscribe("task.finished", on_specific)
    bus.subscribe("*", on_any)

    count = await bus.publish(DomainEvent(event_name="task.finished", payload={"id": "t-1"}))
    assert count == 2
    assert received == ["specific:task.finished:t-1", "any:task.finished"]
    assert bus.list_subscribed_events() == ["*", "task.finished"]

    bus.unsubscribe("task.finished", on_specific)
    count2 = await bus.publish(DomainEvent(event_name="task.finished", payload={"id": "t-2"}))
    assert count2 == 1


def test_module_metric_and_runner_registries() -> None:
    mod_registry = ModuleRegistry()
    sample_mod = BackendModule(
        id="sample",
        name="Sample",
        description="Sample module",
        router=APIRouter(),
        api_prefix="/sample",
    )
    mod_registry.register(sample_mod)
    assert mod_registry.get("sample") is sample_mod
    with pytest.raises(ValueError, match="already registered"):
        mod_registry.register(sample_mod)

    metric_registry = create_default_metric_registry()
    assert metric_registry.get("llm_inference") == LLM_INFERENCE_PROFILE
    http_profile = MetricProfile(
        id="http_api",
        name="HTTP API",
        description="HTTP latency & QPS",
        metrics=(MetricDefinition("p99_ms", "P99", "ms", lower_is_better=True),),
    )
    metric_registry.register(http_profile)
    assert http_profile.is_lower_better("p99_ms") is True
    assert metric_registry.get("http_api") is http_profile

    runner_registry = RunnerRegistry()
    runner = DummyRunner()
    runner_registry.register(runner)
    assert runner_registry.get("dummy-http") is runner
    assert len(runner_registry.list_descriptors()) == 1


@pytest.mark.asyncio
async def test_baseline_update_publishes_domain_event() -> None:
    docs = [
        {
            "_id": "1",
            "execution_id": "exec-1",
            "run_id": "run-event-test",
            "testcaseID": "tc-1",
            "concurrency": 16,
            "node_count": 1,
            "baseline": False,
            "version": "v1.2.0",
        }
    ]

    class _MiniRepo:
        async def find_docs_by_run_id(self, run_id: str) -> list[dict[str, Any]]:
            return [d for d in docs if d["run_id"] == run_id]

        async def replace_existing_baseline_for_version_topology(
            self, **_: Any
        ) -> tuple[list[str], int]:
            return [], 0

        async def update_run_baseline(self, *, run_id: str, baseline: bool) -> int:
            for d in docs:
                if d["run_id"] == run_id:
                    d["baseline"] = baseline
            return 1

    captured: list[DomainEvent] = []

    async def listener(event: DomainEvent) -> None:
        captured.append(event)

    app.state.event_bus.subscribe(BASELINE_UPDATED_EVENT, listener)
    app.dependency_overrides[get_perf_repository] = lambda: _MiniRepo()
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.patch(
                "/api/v1/runs/run-event-test/baseline",
                json={"baseline": True, "replace_existing": True},
            )
            assert res.status_code == 200
            assert len(captured) == 1
            assert captured[0].event_name == BASELINE_UPDATED_EVENT
            assert captured[0].payload["run_id"] == "run-event-test"
            assert captured[0].payload["baseline"] is True
    finally:
        app.state.event_bus.unsubscribe(BASELINE_UPDATED_EVENT, listener)
        app.dependency_overrides.pop(get_perf_repository, None)
