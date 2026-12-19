from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.database import MongoManager
from app.core.deps import get_mongo_manager
from app.modules.analytics.deps import get_report_scope
from app.modules.analytics.service import ReportScope
from app.modules.focus.repository import FocusRepository
from app.modules.focus.schemas import FocusChange, RunFocus

router = APIRouter(tags=["focus"])


def get_focus_repository(
    mongo: Annotated[MongoManager, Depends(get_mongo_manager)],
) -> FocusRepository:
    return FocusRepository(mongo.db)


Scope = Annotated[ReportScope, Depends(get_report_scope)]
Repo = Annotated[FocusRepository, Depends(get_focus_repository)]
Version = Annotated[str, Query(min_length=1)]


@router.get("/runs/{run_id}")
async def get_run_focus(run_id: str, version: Version, scope: Scope, repo: Repo) -> RunFocus:
    if not await scope.contains(version, run_id):
        raise HTTPException(status_code=404, detail="当前版本下找不到该轮次")
    return RunFocus(benchmark_ids=await repo.get(version, run_id))


@router.patch("/runs/{run_id}")
async def change_run_focus(
    run_id: str, version: Version, change: FocusChange, scope: Scope, repo: Repo
) -> RunFocus:
    if not await scope.contains(version, run_id, change.benchmark_id):
        raise HTTPException(status_code=404, detail="当前版本和轮次下找不到该档位")
    ids = await repo.set_focus(version, run_id, change.benchmark_id, change.focused)
    return RunFocus(benchmark_ids=ids)
