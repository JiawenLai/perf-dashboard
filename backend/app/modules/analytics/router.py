import asyncio
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.config import get_settings
from app.core.deps import get_event_bus
from app.core.events import EventBus
from app.modules.analytics.deps import get_perf_repository
from app.modules.analytics.events import make_baseline_updated_event
from app.modules.analytics.repository import PerfRepository
from app.modules.analytics.schemas import (
    BenchmarkDetailResponse,
    CompareRequest,
    CompareResponse,
    DataScope,
    FilterFacetsResponse,
    OverviewResponse,
    RecordsResponse,
    RunListResponse,
    RunListStats,
    SeriesListResponse,
    SetRunBaselineRequest,
    SetRunBaselineResponse,
    TraceListResponse,
    VersionCatalog,
    VersionCounts,
)
from app.modules.analytics.service import (
    build_benchmark_detail_response,
    build_compare_presets,
    build_facets_response,
    build_overview,
    build_records_response,
    build_run_summaries,
    build_series_list,
    compare_series,
    filter_records,
    normalize_record,
    parse_build_info,
    parse_series_key,
)
from app.modules.analytics.trace_loader import load_traces_paginated

router = APIRouter(tags=["analytics"])

RepoDep = Annotated[PerfRepository, Depends(get_perf_repository)]
EventBusDep = Annotated[EventBus, Depends(get_event_bus)]


async def resolve_version(
    repo: RepoDep,
    version: Annotated[str | None, Query(min_length=1)] = None,
) -> str:
    if version is not None:
        return version
    versions = await repo.list_versions()
    if not versions:
        raise HTTPException(status_code=404, detail="暂无带版本的压测轮次")
    return versions[0]


VersionDep = Annotated[str, Depends(resolve_version)]


@router.get("/versions", response_model=VersionCatalog)
async def get_versions(
    repo: RepoDep,
    run_id: Annotated[str | None, Query()] = None,
) -> VersionCatalog:
    run = await repo.find_run_by_id(run_id) if run_id else None
    return VersionCatalog(
        versions=await repo.list_versions(),
        run_version=parse_build_info(run.get("build_info")).version if run else None,
    )


@router.get("/versions/counts", response_model=VersionCounts)
async def get_version_counts(repo: RepoDep, version: VersionDep) -> VersionCounts:
    run_ids = await repo.version_run_ids(version)
    return VersionCounts(runs=len(run_ids), benchmarks=await repo.count_points(run_ids))


async def check_benchmark_version(repo: PerfRepository, point: dict | None, version: str) -> None:
    if point is None:
        return
    run = await repo.find_run_by_id(point["run_id"])
    if not run or parse_build_info(run.get("build_info")).version != version:
        raise HTTPException(status_code=404, detail="当前版本下找不到该压测点")


@router.get("/analytics/overview", response_model=OverviewResponse)
async def get_overview(
    version: VersionDep,
    repo: RepoDep,
    started_from: Annotated[datetime | None, Query()] = None,
    started_to: Annotated[datetime | None, Query()] = None,
) -> OverviewResponse:
    if started_from and started_to:
        left = started_from if started_from.tzinfo else started_from.replace(tzinfo=UTC)
        right = started_to if started_to.tzinfo else started_to.replace(tzinfo=UTC)
        if left > right:
            raise HTTPException(status_code=422, detail="开始时间不能晚于结束时间")
    metadata, totals, recent, performance = await asyncio.gather(
        repo.get_runs_metadata(version),
        repo.get_benchmark_totals(version),
        repo.find_overview_runs(version, limit=5),
        repo.find_overview_runs(version, started_from=started_from, started_to=started_to),
    )
    run_ids = list({run["run_id"] for run in recent + performance})
    points = await repo.find_overview_points(run_ids)
    return build_overview(metadata, totals, recent, performance, points)


async def _load_scoped_records(
    repo: PerfRepository,
    scope: DataScope,
    version: str,
    *,
    evolution: bool = False,
    run_ids: list[str] | None = None,
    sort_by: str = "concurrency",
    sort_order: str = "asc",
):
    runs = await repo.find_runs_for_scope(scope, version, evolution=evolution)
    run_map = {str(r["run_id"]): r for r in runs if r.get("run_id")}
    allowed_run_ids = set(run_map.keys())
    if run_ids:
        allowed_run_ids &= set(run_ids)
    if not allowed_run_ids:
        return runs, []

    bm_docs = await repo.find_benchmarks_summary(
        {"run_id": {"$in": list(allowed_run_ids)}},
        sort_by=sort_by,
        sort_order=sort_order,
    )
    settings = get_settings()
    records = [
        normalize_record(
            doc,
            run_map.get(str(doc.get("run_id") or "")),
            trace_storage_dir=settings.trace_storage_dir,
        )
        for doc in bm_docs
    ]
    return runs, records


@router.get("/filters", response_model=FilterFacetsResponse)
async def get_filter_facets(
    version: VersionDep,
    repo: RepoDep,
    scope: Annotated[DataScope, Query()] = DataScope.ALL,
) -> FilterFacetsResponse:
    scope_counts = await repo.get_scope_counts(version)
    _, records = await _load_scoped_records(repo, scope, version)
    return build_facets_response(scope, scope_counts, records)


@router.get("/baselines/evolution", response_model=RecordsResponse)
async def get_baseline_evolution(repo: RepoDep, version: VersionDep) -> RecordsResponse:
    _, records = await _load_scoped_records(repo, DataScope.ALL, version, evolution=True)
    return build_records_response(DataScope.ALL, records)


@router.get("/records", response_model=RecordsResponse)
async def query_records(
    version: VersionDep,
    repo: RepoDep,
    scope: Annotated[DataScope, Query()] = DataScope.ALL,
    baseline: Annotated[bool | None, Query()] = None,
    access_path: Annotated[list[str] | None, Query()] = None,
    router_type: Annotated[list[str] | None, Query()] = None,
    router_algorithm: Annotated[list[str] | None, Query()] = None,
    token_ratio: Annotated[list[str] | None, Query()] = None,
    test_mode: Annotated[list[str] | None, Query()] = None,
    testcase_id: Annotated[list[str] | None, Query()] = None,
    hw_info_id: Annotated[list[str] | None, Query()] = None,
    model: Annotated[list[str] | None, Query()] = None,
    engine: Annotated[list[str] | None, Query()] = None,
    run_id: Annotated[list[str] | None, Query()] = None,
    concurrency: Annotated[list[int] | None, Query()] = None,
    concurrency_min: Annotated[int | None, Query(ge=1)] = None,
    concurrency_max: Annotated[int | None, Query(ge=1)] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
    slo_status: Annotated[str | None, Query(pattern="^(passed|failed)$")] = None,
    has_errors: Annotated[bool | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    sort_by: Annotated[str, Query()] = "concurrency",
    sort_order: Annotated[str, Query(pattern="^(asc|desc)$")] = "asc",
) -> RecordsResponse:
    _, records = await _load_scoped_records(
        repo,
        scope,
        version,
        run_ids=run_id,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    filtered = filter_records(
        records,
        baseline=baseline,
        access_paths=access_path,
        router_types=router_type,
        router_algorithms=router_algorithm,
        token_ratios=token_ratio,
        test_modes=test_mode,
        testcase_ids=testcase_id,
        hw_info_ids=hw_info_id,
        models=model,
        engines=engine,
        run_ids=run_id,
        concurrencies=concurrency,
        concurrency_min=concurrency_min,
        concurrency_max=concurrency_max,
        date_from=date_from,
        date_to=date_to,
        slo_status=slo_status,
        has_errors=has_errors,
        keyword=q,
    )
    return build_records_response(scope, filtered)


@router.get("/benchmarks/detail", response_model=BenchmarkDetailResponse)
async def get_benchmark_detail(
    version: VersionDep,
    repo: RepoDep,
    benchmark_id: Annotated[str | None, Query()] = None,
    run_id: Annotated[str | None, Query()] = None,
    testcase_id: Annotated[str | None, Query()] = None,
    concurrency: Annotated[int | None, Query(ge=1)] = None,
) -> BenchmarkDetailResponse:
    if not benchmark_id and not (run_id and testcase_id and concurrency is not None):
        raise HTTPException(
            status_code=422,
            detail="Provide benchmark_id or (run_id, testcase_id, concurrency).",
        )
    bm_doc = await repo.find_benchmark_detail(
        benchmark_id=benchmark_id,
        run_id=run_id,
        testcase_id=testcase_id,
        concurrency=concurrency,
    )
    await check_benchmark_version(repo, bm_doc, version)
    settings = get_settings()
    return build_benchmark_detail_response(
        bm_doc,
        benchmark_id=benchmark_id or f"{run_id}:{testcase_id}:{concurrency}",
        trace_storage_dir=settings.trace_storage_dir,
    )


@router.get("/benchmarks/traces", response_model=TraceListResponse)
async def list_benchmark_traces(
    version: VersionDep,
    repo: RepoDep,
    benchmark_id: Annotated[str | None, Query()] = None,
    run_id: Annotated[str | None, Query()] = None,
    testcase_id: Annotated[str | None, Query()] = None,
    concurrency: Annotated[int | None, Query(ge=1)] = None,
    status: Annotated[str | None, Query()] = None,
    phase: Annotated[str | None, Query()] = None,
    node: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    min_ttft_ms: Annotated[float | None, Query(ge=0)] = None,
    sort_by: Annotated[str, Query(pattern="^(ttft|req_to_mock|resp_to_perf|e2el|offset)$")] = (
        "ttft"
    ),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 30,
) -> TraceListResponse:
    if not benchmark_id and not (run_id and testcase_id and concurrency is not None):
        raise HTTPException(
            status_code=422,
            detail="Provide benchmark_id or (run_id, testcase_id, concurrency).",
        )
    bm_doc = await repo.find_benchmark_detail(
        benchmark_id=benchmark_id,
        run_id=run_id,
        testcase_id=testcase_id,
        concurrency=concurrency,
    )
    await check_benchmark_version(repo, bm_doc, version)
    if bm_doc is None:
        raise HTTPException(status_code=404, detail="Benchmark point not found.")

    tf = bm_doc.get("trace_file") or {}
    rel_path = tf.get("path")
    fmt = str(tf.get("format") or "parquet")
    resolved_id = str(bm_doc.get("benchmark_id") or benchmark_id or "")

    if not rel_path:
        return TraceListResponse(
            benchmark_id=resolved_id,
            format=fmt,
            total=0,
            page=page,
            page_size=page_size,
            has_more=False,
            items=[],
        )

    settings = get_settings()
    try:
        total, items = await asyncio.to_thread(
            load_traces_paginated,
            settings.trace_storage_dir,
            str(rel_path),
            file_format=fmt,
            status=status,
            phase=phase,
            node=node,
            q=q,
            min_ttft_ms=min_ttft_ms,
            sort_by=sort_by,
            page=page,
            page_size=page_size,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404, detail="该压测点的持久化追踪文件尚未同步到服务器目录。"
        ) from exc

    return TraceListResponse(
        benchmark_id=resolved_id,
        format=fmt,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
        items=items,
    )


@router.get("/runs", response_model=RunListResponse)
async def list_runs(
    version: VersionDep,
    repo: RepoDep,
    baseline_only: Annotated[bool, Query()] = False,
    baseline: Annotated[bool | None, Query()] = None,
    deploy_mode: Annotated[str | None, Query()] = None,
    test_mode: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    started_from: Annotated[datetime | None, Query()] = None,
    started_to: Annotated[datetime | None, Query()] = None,
    sort_by: Annotated[
        Literal["started_at", "build_time", "version", "duration_s"], Query()
    ] = "started_at",
    sort_order: Annotated[Literal["asc", "desc"], Query()] = "desc",
    page: Annotated[int | None, Query(ge=1)] = None,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    include_stats: Annotated[bool | None, Query()] = None,
) -> RunListResponse:
    effective_baseline = True if baseline_only else baseline
    should_include_stats = include_stats if include_stats is not None else (page is None)

    run_docs, filtered_total = await repo.query_runs_paginated(
        deploy_mode=deploy_mode,
        baseline=effective_baseline,
        version=version,
        test_mode=test_mode,
        q=q,
        started_from=started_from,
        started_to=started_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    meta = await repo.get_runs_metadata(version)

    records = []
    if should_include_stats and run_docs:
        run_map = {str(r["run_id"]): r for r in run_docs if r.get("run_id")}
        bm_docs = await repo.find_benchmarks_summary({"run_id": {"$in": list(run_map.keys())}})
        settings = get_settings()
        records = [
            normalize_record(
                doc,
                run_map.get(str(doc.get("run_id") or "")),
                trace_storage_dir=settings.trace_storage_dir,
            )
            for doc in bm_docs
        ]

    return build_run_summaries(
        run_docs,
        records,
        preserve_order=True,
        total=filtered_total,
        page=page or 1,
        page_size=page_size if page is not None else max(filtered_total, 1),
        stats=RunListStats(**meta["stats"]),
        baseline_versions=meta["baseline_versions"],
        available_versions=meta["available_versions"],
        available_test_modes=meta["available_test_modes"],
    )


@router.patch("/runs/{run_id}/baseline", response_model=SetRunBaselineResponse)
async def set_run_baseline(
    run_id: str,
    payload: SetRunBaselineRequest,
    repo: RepoDep,
    event_bus: EventBusDep,
    version: VersionDep,
) -> SetRunBaselineResponse:
    run_doc = await repo.find_run_by_id(run_id)
    if run_doc is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

    deploy_mode = str(run_doc.get("deploy_mode") or "single")
    build_info = parse_build_info(run_doc.get("build_info"))
    current_version = build_info.version

    if payload.baseline and not current_version:
        raise HTTPException(
            status_code=422,
            detail="该轮次缺少 build_info.version，无法标注为版本基线。",
        )

    if current_version != version:
        raise HTTPException(status_code=404, detail="当前版本下找不到该轮次")

    replaced_run_ids: list[str] = []
    replaced_count = 0
    if payload.baseline and payload.replace_existing and current_version:
        replaced_run_ids, replaced_count = (
            await repo.replace_existing_baseline_for_version_mode(
                version=current_version,
                deploy_mode=deploy_mode,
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
            topology=deploy_mode,
            updated_count=updated_count,
            replaced_run_ids=replaced_run_ids,
        )
    )

    return SetRunBaselineResponse(
        run_id=run_id,
        baseline=payload.baseline,
        version=current_version,
        deploy_mode=deploy_mode,
        updated_count=updated_count,
        replaced_run_ids=replaced_run_ids,
        replaced_count=replaced_count,
    )


@router.get("/series", response_model=SeriesListResponse)
async def list_series(
    version: VersionDep,
    repo: RepoDep,
    baseline_only: Annotated[bool, Query()] = False,
) -> SeriesListResponse:
    _, records = await _load_scoped_records(repo, DataScope.ALL, version)
    all_series = build_series_list(records)
    presets = build_compare_presets(all_series)
    filtered = [s for s in all_series if s.baseline] if baseline_only else all_series
    return SeriesListResponse(series=filtered, presets=presets)


@router.post("/compare", response_model=CompareResponse)
async def compare_baselines(
    payload: CompareRequest,
    version: VersionDep,
    repo: RepoDep,
    base_version: Annotated[str | None, Query(min_length=1)] = None,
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

    run_map = {}
    for index, (run_id, _) in enumerate(pairs):
        expected = (base_version or version) if index == 0 else version
        run = await repo.find_run_by_id(run_id)
        if not run or parse_build_info(run.get("build_info")).version != expected:
            raise HTTPException(status_code=404, detail="对比轮次与所选版本不匹配")
        run_map[run_id] = run
    bm_docs = await repo.find_benchmarks_by_series_pairs(pairs)
    settings = get_settings()
    records = [
        normalize_record(
            doc,
            run_map.get(str(doc.get("run_id") or "")),
            trace_storage_dir=settings.trace_storage_dir,
        )
        for doc in bm_docs
    ]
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
