from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class RunnerDescriptor:
    """Static metadata for a pluggable load-generator / benchmark runner."""

    id: str
    display_name: str
    description: str
    supported_profiles: tuple[str, ...] = field(default_factory=tuple)


@runtime_checkable
class RunnerAdapter(Protocol):
    """Plugin interface for future benchmark execution engines (e.g. vLLM bench, EvalScope, k6)."""

    descriptor: RunnerDescriptor

    def validate_config(self, config: dict[str, Any]) -> None: ...

    async def execute(self, task_id: str, config: dict[str, Any]) -> dict[str, Any]: ...

    async def cancel(self, task_id: str) -> bool: ...


class RunnerRegistry:
    """Registry for pluggable load-testing engine adapters."""

    def __init__(self) -> None:
        self._adapters: dict[str, RunnerAdapter] = {}

    def register(self, adapter: RunnerAdapter) -> None:
        runner_id = adapter.descriptor.id
        if runner_id in self._adapters:
            raise ValueError(f"Runner adapter already registered: {runner_id!r}")
        self._adapters[runner_id] = adapter

    def get(self, runner_id: str) -> RunnerAdapter | None:
        return self._adapters.get(runner_id)

    def list_descriptors(self) -> list[RunnerDescriptor]:
        return [adapter.descriptor for adapter in self._adapters.values()]
