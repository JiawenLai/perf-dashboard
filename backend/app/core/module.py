from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter, FastAPI

LifecycleHook = Callable[[FastAPI], Awaitable[None]]
HealthProbe = Callable[[FastAPI], Awaitable[dict[str, Any]]]


@dataclass(frozen=True)
class BackendModule:
    """Contract implemented by every vertical domain module in `app/modules/`."""

    id: str
    name: str
    description: str
    version: str = "1.0.0"
    router: APIRouter | None = None
    api_prefix: str = ""
    capabilities: tuple[str, ...] = field(default_factory=tuple)
    on_startup: LifecycleHook | None = None
    on_shutdown: LifecycleHook | None = None
    health_probe: HealthProbe | None = None


class ModuleRegistry:
    """Central registry for assembling modular monolith capabilities into FastAPI."""

    def __init__(self) -> None:
        self._modules: dict[str, BackendModule] = {}

    def register(self, module: BackendModule) -> None:
        if module.id in self._modules:
            raise ValueError(f"Backend module already registered: {module.id!r}")
        self._modules[module.id] = module

    def get(self, module_id: str) -> BackendModule | None:
        return self._modules.get(module_id)

    def list_modules(self) -> list[BackendModule]:
        return list(self._modules.values())

    def mount_routers(self, app: FastAPI, *, api_prefix: str) -> None:
        for module in self._modules.values():
            if module.router is None:
                continue
            prefix = f"{api_prefix}{module.api_prefix}"
            app.include_router(module.router, prefix=prefix)

    async def startup(self, app: FastAPI) -> None:
        for module in self._modules.values():
            if module.on_startup is not None:
                await module.on_startup(app)

    async def shutdown(self, app: FastAPI) -> None:
        for module in reversed(list(self._modules.values())):
            if module.on_shutdown is not None:
                await module.on_shutdown(app)
