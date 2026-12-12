from fastapi import Request

from app.core.database import MongoManager
from app.repositories.perf_repository import PerfRepository


def get_mongo_manager(request: Request) -> MongoManager:
    return request.app.state.mongo


def get_perf_repository(request: Request) -> PerfRepository:
    mongo: MongoManager = request.app.state.mongo
    return PerfRepository(mongo.db)
