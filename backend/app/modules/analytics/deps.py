from typing import Annotated

from fastapi import Depends, Request

from app.core.database import MongoManager
from app.modules.analytics.repository import PerfRepository
from app.modules.analytics.service import ReportScope


def get_perf_repository(request: Request) -> PerfRepository:
    mongo: MongoManager = request.app.state.mongo
    return PerfRepository(mongo.db)


def get_report_scope(repo: Annotated[PerfRepository, Depends(get_perf_repository)]) -> ReportScope:
    return ReportScope(repo)
