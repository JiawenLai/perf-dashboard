from fastapi import Request

from app.core.database import MongoManager
from app.core.events import EventBus
from app.core.metrics import MetricRegistry
from app.core.module import ModuleRegistry
from app.core.runner import RunnerRegistry


def get_mongo_manager(request: Request) -> MongoManager:
    return request.app.state.mongo


def get_event_bus(request: Request) -> EventBus:
    return request.app.state.event_bus


def get_module_registry(request: Request) -> ModuleRegistry:
    return request.app.state.module_registry


def get_metric_registry(request: Request) -> MetricRegistry:
    return request.app.state.metric_registry


def get_runner_registry(request: Request) -> RunnerRegistry:
    return request.app.state.runner_registry
