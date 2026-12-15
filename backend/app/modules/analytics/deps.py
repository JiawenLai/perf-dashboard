from fastapi import Request

from app.core.database import MongoManager
from app.modules.analytics.repository import PerfRepository


def get_perf_repository(request: Request) -> PerfRepository:
    mongo: MongoManager = request.app.state.mongo
    return PerfRepository(mongo.db)
