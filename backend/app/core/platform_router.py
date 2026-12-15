from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.config import Settings, get_settings
from app.core.database import MongoManager
from app.core.deps import (
    get_event_bus,
    get_metric_registry,
    get_module_registry,
    get_mongo_manager,
    get_runner_registry,
)
from app.core.events import EventBus
from app.core.metrics import MetricRegistry
from app.core.module import ModuleRegistry
from app.core.platform_schemas import (
    HealthResponse,
    MetricDefinitionInfo,
    MetricProfileInfo,
    ModuleInfo,
    PlatformInfoResponse,
    RunnerInfo,
)
from app.core.runner import RunnerRegistry

router = APIRouter(tags=["platform"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    request: Request,
    mongo: Annotated[MongoManager, Depends(get_mongo_manager)],
    module_registry: Annotated[ModuleRegistry, Depends(get_module_registry)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    connected = False
    counts: dict[str, int] = {}
    try:
        connected = await mongo.ping()
        if connected:
            for module in module_registry.list_modules():
                if module.health_probe is not None:
                    probe_data = await module.health_probe(request.app)
                    module_counts = probe_data.get("counts")
                    if isinstance(module_counts, dict):
                        counts.update(module_counts)
    except Exception:
        connected = False

    return HealthResponse(
        status="ok" if connected else "degraded",
        mongodb_connected=connected,
        database=settings.mongo_db,
        counts=counts,
    )


@router.get("/platform/info", response_model=PlatformInfoResponse)
async def platform_info(
    settings: Annotated[Settings, Depends(get_settings)],
    module_registry: Annotated[ModuleRegistry, Depends(get_module_registry)],
    metric_registry: Annotated[MetricRegistry, Depends(get_metric_registry)],
    runner_registry: Annotated[RunnerRegistry, Depends(get_runner_registry)],
    event_bus: Annotated[EventBus, Depends(get_event_bus)],
) -> PlatformInfoResponse:
    modules = [
        ModuleInfo(
            id=m.id,
            name=m.name,
            description=m.description,
            version=m.version,
            api_prefix=m.api_prefix,
            capabilities=list(m.capabilities),
        )
        for m in module_registry.list_modules()
    ]
    metric_profiles = [
        MetricProfileInfo(
            id=p.id,
            name=p.name,
            description=p.description,
            metrics=[
                MetricDefinitionInfo(
                    key=metric.key,
                    label=metric.label,
                    unit=metric.unit,
                    lower_is_better=metric.lower_is_better,
                    category=metric.category,
                )
                for metric in p.metrics
            ],
        )
        for p in metric_registry.list_profiles()
    ]
    runners = [
        RunnerInfo(
            id=r.id,
            display_name=r.display_name,
            description=r.description,
            supported_profiles=list(r.supported_profiles),
        )
        for r in runner_registry.list_descriptors()
    ]
    return PlatformInfoResponse(
        platform_name=settings.app_name,
        version=settings.app_version,
        api_v1_prefix=settings.api_v1_prefix,
        modules=modules,
        metric_profiles=metric_profiles,
        runners=runners,
        subscribed_events=event_bus.list_subscribed_events(),
    )
