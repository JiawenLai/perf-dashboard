from typing import Any

from fastapi import FastAPI

from app.core.database import MongoManager
from app.core.module import BackendModule
from app.modules.analytics.repository import PerfRepository
from app.modules.analytics.router import router


async def _analytics_health_probe(app: FastAPI) -> dict[str, Any]:
    mongo: MongoManager = app.state.mongo
    repo = PerfRepository(mongo.db)
    return {"counts": await repo.get_collection_counts()}


analytics_module = BackendModule(
    id="analytics",
    name="性能看板与基线分析",
    description="压测轮次聚合下钻、版本基线归档管理与多组曲线对比 Verdict 分析",
    version="1.0.0",
    router=router,
    # 保持根前缀 "" 以 100% 兼容现有 /api/v1/runs|records|compare|filters|series 契约
    api_prefix="",
    capabilities=(
        "runs_overview",
        "run_drilldown",
        "baseline_archive",
        "series_compare",
    ),
    health_probe=_analytics_health_probe,
)
