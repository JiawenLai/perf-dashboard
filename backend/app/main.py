from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.database import MongoManager
from app.core.events import EventBus
from app.core.metrics import create_default_metric_registry
from app.core.platform_router import router as platform_router
from app.core.runner import RunnerRegistry
from app.modules.registry import build_module_registry


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    module_registry = build_module_registry(cfg.enabled_module_set)
    event_bus = EventBus()
    metric_registry = create_default_metric_registry()
    runner_registry = RunnerRegistry()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        mongo = MongoManager(cfg)
        await mongo.connect()
        app.state.mongo = mongo
        await module_registry.startup(app)
        try:
            yield
        finally:
            await module_registry.shutdown(app)
            await mongo.close()

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.event_bus = event_bus
    app.state.module_registry = module_registry
    app.state.metric_registry = metric_registry
    app.state.runner_registry = runner_registry

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(platform_router, prefix=cfg.api_v1_prefix)
    module_registry.mount_routers(app, api_prefix=cfg.api_v1_prefix)
    return app


app = create_app()
