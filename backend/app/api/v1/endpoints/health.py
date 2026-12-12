from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_mongo_manager, get_perf_repository
from app.core.config import Settings, get_settings
from app.core.database import MongoManager
from app.repositories.perf_repository import PerfRepository
from app.schemas.perf import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    mongo: Annotated[MongoManager, Depends(get_mongo_manager)],
    repo: Annotated[PerfRepository, Depends(get_perf_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    connected = False
    counts: dict[str, int] = {}
    try:
        connected = await mongo.ping()
        if connected:
            counts = await repo.get_collection_counts()
    except Exception:
        connected = False

    return HealthResponse(
        status="ok" if connected else "degraded",
        mongodb_connected=connected,
        database=settings.mongo_db,
        counts=counts,
    )
