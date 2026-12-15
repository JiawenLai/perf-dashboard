from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.deps import get_event_bus
from app.core.events import EventBus
from app.modules.analytics.deps import get_perf_repository
from app.modules.analytics.events import make_baseline_updated_event
from app.modules.analytics.repository import PerfRepository
from app.modules.analytics.schemas import (
    CompareRequest,
    CompareResponse,
    DataScope,
    FilterFacetsResponse,
    RecordsResponse,
    RunListResponse,
    SeriesListResponse,
    SetRunBaselineRequest,
    SetRunBaselineResponse,
)
from app.modules.analytics.service import (
    build_compare_presets,
    build_facets_response,
    build_records_response,
    build_run_summaries,
    build_series_list,
    compare_series,
    normalize_record,
    parse_series_key,
)

router = APIRouter(tags=["analytics"])

RepoDep = Annotated[PerfRepository, Depends(get_perf_repository)]
EventBusDep = Annotated[EventBus, Depends(get_event_bus)]


@router.get("/filters", response_model=FilterFacetsResponse)
async def get_filter_facets(
    repo: RepoDep,
    scope: Annotated[DataScope, Query()] = DataScope.ALL,
) -> FilterFacetsResponse:
    scope_counts = await repo.get_scope_counts()
    raw_facet = await repo.get_filter_facets(scope)
    return build_facets_response(scope, scope_counts, raw_facet)


@router.get("/records", response_model=RecordsResponse)
async def query_records(
    repo: RepoDep,
    scope: Annotated[DataScope, Query()] = DataScope.ALL,
    baseline: Annotated[bool | None, Query()] = None,
    version: Annotated[list[str] | None, Query()] = None,
    date_version: Annotated[list[str] | None, Query()] = None,
    access_path: Annotated[list[str] | None, Query()] = None,
    router_type: Annotated[list[str] | None, Query()] = None,
    token_ratio: Annotated[list[str] | None, Query()] = None,
    product_type: Annotated[list[str] | None, Query()] = None,
    testcase_id: Annotated[list[str] | None, Query()] = None,
    hw_info_id: Annotated[list[str] | None, Query()] = None,
    model: Annotated[list[str] | None, Query()] = None,
    engine: Annotated[list[str] | None, Query()] = None,
    run_id: Annotated[list[str] | None, Query()] = None,
    execution_id: Annotated[list[str] | None, Query()] = None,
    concurrency: Annotated[list[int] | None, Query()] = None,
    concurrency_min: Annotated[int | None, Query(ge=1)] = None,
    concurrency_max: Annotated[int | None, Query(ge=1)] = None,
    node_count_min: Annotated[int | None, Query(ge=1)] = None,
    node_count_max: Annotated[int | None, Query(ge=1)] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
    slo_status: Annotated[str | None, Query(pattern="^(passed|failed)$")] = None,
    has_errors: Annotated[bool | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    sort_by: Annotated[str, Query()] = "concurrency",
    sort_order: Annotated[str, Query(pattern="^(asc|desc)$")] = "asc",
) -> RecordsResponse:
    mongo_filter = repo.build_mongo_filter(
        baseline=baseline,
        versions=version,
        date_versions=date_version,
        access_paths=access_path,
        router_types=router_type,
        token_ratios=token_ratio,
        product_types=product_type,
        testcase_ids=testcase_id,
        hw_info_ids=hw_info_id,
        models=model,
        engines=engine,
        run_ids=run_id,
        execution_ids=execution_id,
        concurrencies=concurrency,
        concurrency_min=concurrency_min,
        concurrency_max=concurrency_max,
        node_count_min=node_count_min,
        node_count_max=node_count_max,
        date_from=date_from,
        date_to=date_to,
        keyword=q,
    )
    raw_docs = await repo.find_records(
        scope,
        mongo_filter,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return build_records_response(
        scope,
        raw_docs,
        slo_status=slo_status,
        has_errors=has_errors,
    )


@router.get("/runs", response_model=RunListResponse)
async def list_runs(
    repo: RepoDep,
    baseline_only: Annotated[bool, Query()] = False,
) -> RunListResponse:
    raw_docs = await repo.find_all_docs()
    records = [normalize_record(d) for d in raw_docs]
    if baseline_only:
        records = [r for r in records if r.baseline]
    return build_run_summaries(records)


@router.patch("/runs/{run_id}/baseline", response_model=SetRunBaselineResponse)
async def set_run_baseline(
    run_id: str,
    payload: SetRunBaselineRequest,
    repo: RepoDep,
    event_bus: EventBusDep,
) -> SetRunBaselineResponse:
    raw_docs = await repo.find_docs_by_run_id(run_id)
    if not raw_docs:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

    records = [normalize_record(d) for d in raw_docs]
    is_single = all(r.node_count == 1 for r in records)
    topology = "single" if is_single else "cluster"

    existing_versions = sorted({r.version for r in records if r.version})
    current_version = existing_versions[-1] if existing_versions else None

    if payload.baseline and not current_version:
        raise HTTPException(
            status_code=422,
            detail="该轮次缺少 version 字段，无法标注为版本基线。",
        )

    replaced_run_ids: list[str] = []
    replaced_count = 0
    if payload.baseline and payload.replace_existing and current_version:
        replaced_run_ids, replaced_count = (
            await repo.replace_existing_baseline_for_version_topology(
                version=current_version,
                is_single=is_single,
                exclude_run_id=run_id,
            )
        )

    updated_count = await repo.update_run_baseline(
        run_id=run_id,
        baseline=payload.baseline,
    )

    await event_bus.publish(
        make_baseline_updated_event(
            run_id=run_id,
            baseline=payload.baseline,
            version=current_version,
            topology=topology,
            updated_count=updated_count,
            replaced_run_ids=replaced_run_ids,
        )
    )

    return SetRunBaselineResponse(
        run_id=run_id,
        baseline=payload.baseline,
        version=current_version,
        topology=topology,
        updated_count=updated_count,
        replaced_run_ids=replaced_run_ids,
        replaced_count=replaced_count,
    )


@router.get("/series", response_model=SeriesListResponse)
async def list_series(
    repo: RepoDep,
    baseline_only: Annotated[bool, Query()] = False,
) -> SeriesListResponse:
    raw_docs = await repo.find_all_docs()
    records = [normalize_record(d) for d in raw_docs]
    all_series = build_series_list(records)
    presets = build_compare_presets(all_series)
    filtered = [s for s in all_series if s.baseline] if baseline_only else all_series
    return SeriesListResponse(series=filtered, presets=presets)


@router.post("/compare", response_model=CompareResponse)
async def compare_baselines(
    payload: CompareRequest,
    repo: RepoDep,
) -> CompareResponse:
    requested_keys = [payload.baseline_key, *payload.target_keys]
    dedup_keys: list[str] = []
    for k in requested_keys:
        if k not in dedup_keys:
            dedup_keys.append(k)

    try:
        pairs = [parse_series_key(k) for k in dedup_keys]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    raw_docs = await repo.find_docs_by_series_pairs(pairs)
    records = [normalize_record(d) for d in raw_docs]
    series_map = {s.series_key: s for s in build_series_list(records)}

    baseline = series_map.get(payload.baseline_key)
    if baseline is None:
        raise HTTPException(
            status_code=404,
            detail=f"Baseline series not found: {payload.baseline_key}",
        )

    targets = []
    for key in payload.target_keys:
        if key == payload.baseline_key:
            continue
        target = series_map.get(key)
        if target is None:
            raise HTTPException(status_code=404, detail=f"Target series not found: {key}")
        if target.series_key not in {t.series_key for t in targets}:
            targets.append(target)

    if not targets:
        raise HTTPException(
            status_code=422,
            detail="Select at least one target series different from the baseline.",
        )

    return compare_series(baseline, targets)
