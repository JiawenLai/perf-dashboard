import re
from datetime import datetime
from typing import Any

from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.analytics.schemas import DataScope

RUNS_COLLECTION = "perf_runs"
BENCHMARKS_COLLECTION = "perf_benchmarks"

RUN_SORT_FIELD_MAP: dict[str, str] = {
    "started_at": "started_at",
    "build_time": "build_info.build_time",
    "version": "build_info.version",
}

TEST_MODE_ORDER: tuple[str, ...] = (
    "step_steady",
    "open_loop_rps",
    "soak",
    "spike",
    "mixed_workload",
)

TEST_MODE_LABELS = {
    "step_steady": "爬坡稳态",
    "open_loop_rps": "开放到达率",
    "soak": "长稳耐力",
    "spike": "突发脉冲",
    "mixed_workload": "长短混合负载",
    "chaos": "异常混沌",
    "binary_search": "二分寻优",
}

# Projection that omits time_buckets / by_node for fast list & matrix queries
SUMMARY_PROJECTION: dict[str, int] = {
    "time_buckets": 0,
    "by_node": 0,
}

SORT_FIELD_MAP: dict[str, str] = {
    "concurrency": "workload.concurrency",
    "input_tokens": "workload.input_tokens",
    "p90_ttft": "metrics.ttft_ms.p90",
    "mean_ttft": "metrics.ttft_ms.mean",
    "throughput": "metrics.throughput.total_tok_s",
    "mean_throughput": "metrics.throughput.per_req_tok_s",
    "p90_e2el": "metrics.e2el_ms.p90",
    "mean_e2el": "metrics.e2el_ms.mean",
    "success_rate": "counts.success_rate",
    "run_started_at": "window.started_at",
}


class PerfRepository:
    def __init__(self, db: AsyncDatabase) -> None:
        self._db = db

    async def get_collection_counts(self) -> dict[str, int]:
        return {
            RUNS_COLLECTION: await self._db[RUNS_COLLECTION].count_documents({}),
            BENCHMARKS_COLLECTION: await self._db[BENCHMARKS_COLLECTION].count_documents({}),
        }

    async def list_versions(self) -> list[str]:
        pipeline = [
            {"$match": {"build_info.version": {"$type": "string", "$regex": r"\S"}}},
            {"$group": {"_id": "$build_info.version", "last_run": {"$max": "$started_at"}}},
            {"$sort": {"last_run": DESCENDING, "_id": ASCENDING}},
        ]
        cursor = await self._db[RUNS_COLLECTION].aggregate(pipeline)
        return [row["_id"] async for row in cursor]

    async def version_run_ids(self, version: str) -> list[str]:
        return await self._db[RUNS_COLLECTION].distinct("run_id", {"build_info.version": version})

    async def count_points(self, run_ids: list[str]) -> int:
        return await self._db[BENCHMARKS_COLLECTION].count_documents({"run_id": {"$in": run_ids}})

    async def query_runs_paginated(
        self,
        *,
        deploy_mode: str | None = None,
        baseline: bool | None = None,
        version: str | None = None,
        test_mode: str | None = None,
        q: str | None = None,
        started_from: datetime | None = None,
        started_to: datetime | None = None,
        sort_by: str = "started_at",
        sort_order: str = "desc",
        page: int | None = None,
        page_size: int = 10,
    ) -> tuple[list[dict[str, Any]], int]:
        """Single-table query on perf_runs with filtering, sorting and pagination."""
        flt: dict[str, Any] = {}
        if deploy_mode in {"single", "cluster"}:
            flt["deploy_mode"] = deploy_mode
        if baseline is not None:
            flt["is_baseline"] = baseline
        if version:
            flt["build_info.version"] = version
        if test_mode:
            flt["test_mode"] = test_mode
        if started_from is not None or started_to is not None:
            started_flt: dict[str, Any] = {}
            if started_from is not None:
                started_flt["$gte"] = started_from
            if started_to is not None:
                started_flt["$lte"] = started_to
            flt["started_at"] = started_flt
        if q and q.strip():
            fields = (
                "run_id", "build_info.version", "build_info.build_time",
                "build_info.git_branch", "build_info.git_commit_id", "env.hw_info_id",
                "slo.tier", "test_mode", "deploy_mode",
            )
            terms = []
            for word in q.split():
                regex = {"$regex": re.escape(word), "$options": "i"}
                matches: list[dict[str, Any]] = [{field: regex} for field in fields]
                modes = [key for key, label in TEST_MODE_LABELS.items() if word in label]
                if modes:
                    matches.append({"test_mode": {"$in": modes}})
                for key, label in (("single", "单节点 单机"), ("cluster", "3节点集群 三节点集群")):
                    if word in label:
                        matches.append({"deploy_mode": key})
                if word in "官方基线" or word in "候选轮次":
                    matches.append({"is_baseline": word in "官方基线"})
                terms.append({"$or": matches})
            flt["$and"] = terms

        coll = self._db[RUNS_COLLECTION]
        total = int(await coll.count_documents(flt))
        direction = ASCENDING if sort_order.lower() == "asc" else DESCENDING

        if sort_by == "duration_s":
            pipeline: list[dict[str, Any]] = [
                {"$match": flt},
                {
                    "$addFields": {
                        "_duration_ms": {
                            "$cond": [
                                {
                                    "$and": [
                                        {"$ne": ["$started_at", None]},
                                        {"$ne": ["$finished_at", None]},
                                    ]
                                },
                                {"$subtract": ["$finished_at", "$started_at"]},
                                -1,
                            ]
                        }
                    }
                },
                {
                    "$sort": {
                        "_duration_ms": direction,
                        "started_at": DESCENDING,
                        "run_id": ASCENDING,
                    }
                },
            ]
            if page is not None:
                pipeline.append({"$skip": (page - 1) * page_size})
                pipeline.append({"$limit": page_size})
            pipeline.append({"$project": {"_duration_ms": 0}})
            cursor = await coll.aggregate(pipeline)
            docs = await cursor.to_list(length=page_size if page is not None else 1000)
            return docs, total

        mongo_sort_field = RUN_SORT_FIELD_MAP.get(sort_by, "started_at")
        sort_spec: list[tuple[str, int]] = [(mongo_sort_field, direction)]
        if mongo_sort_field != "started_at":
            sort_spec.append(("started_at", DESCENDING))
        sort_spec.append(("run_id", ASCENDING))

        cursor = coll.find(flt).sort(sort_spec)
        if page is not None:
            cursor = cursor.skip((page - 1) * page_size).limit(page_size)
            return await cursor.to_list(length=page_size), total
        return await cursor.to_list(length=1000), total

    async def get_runs_metadata(self, version: str) -> dict[str, Any]:
        """Single-table metadata scan on perf_runs for KPI counts and filter dropdowns."""
        cursor = self._db[RUNS_COLLECTION].find(
            {"build_info.version": version},
            {
                "_id": 0,
                "deploy_mode": 1,
                "is_baseline": 1,
                "build_info.version": 1,
                "test_mode": 1,
            },
        )
        total_runs = 0
        baseline_count = 0
        single_count = 0
        cluster_count = 0
        baseline_versions: set[str] = set()
        available_versions: set[str] = set()
        available_test_modes: set[str] = set()

        async for doc in cursor:
            total_runs += 1
            mode = str(doc.get("deploy_mode") or "single")
            if mode == "cluster":
                cluster_count += 1
            else:
                single_count += 1

            is_base = bool(doc.get("is_baseline", False))
            ver = (doc.get("build_info") or {}).get("version")
            if ver:
                ver_str = str(ver)
                available_versions.add(ver_str)
                if is_base:
                    baseline_versions.add(ver_str)
            if is_base:
                baseline_count += 1

            tm = doc.get("test_mode")
            if tm:
                available_test_modes.add(str(tm))

        ordered_modes = sorted(
            available_test_modes,
            key=lambda m: (
                TEST_MODE_ORDER.index(m) if m in TEST_MODE_ORDER else len(TEST_MODE_ORDER),
                m,
            ),
        )
        return {
            "stats": {
                "total_runs": total_runs,
                "baseline_count": baseline_count,
                "single_count": single_count,
                "cluster_count": cluster_count,
            },
            "baseline_versions": sorted(baseline_versions, reverse=True),
            "available_versions": sorted(available_versions, reverse=True),
            "available_test_modes": ordered_modes,
        }

    async def get_benchmark_totals(self, version: str) -> dict[str, int]:
        group = {
            "_id": None,
            "benchmarks": {"$sum": 1},
            "requests": {"$sum": "$counts.total"},
            "traces": {"$sum": "$trace_file.total_count"},
        }
        run_ids = await self.version_run_ids(version)
        cursor = await self._db[BENCHMARKS_COLLECTION].aggregate(
            [{"$match": {"run_id": {"$in": run_ids}}}, {"$group": group}]
        )
        rows = await cursor.to_list(length=1)
        return rows[0] if rows else {}

    async def find_overview_runs(
        self,
        version: str,
        *,
        started_from: datetime | None = None,
        started_to: datetime | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        window: dict[str, Any] = {}
        if started_from is not None:
            window["$gte"] = started_from
        if started_to is not None:
            window["$lte"] = started_to
        cursor = self._db[RUNS_COLLECTION].find(
            {"build_info.version": version, **({"started_at": window} if window else {})},
            {
                "run_id": 1, "started_at": 1, "build_info": 1,
                "deploy_mode": 1, "test_mode": 1, "slo": 1,
            },
        ).sort([("started_at", DESCENDING), ("run_id", ASCENDING)])
        if limit is not None:
            cursor = cursor.limit(limit)
        return await cursor.to_list()

    async def find_overview_points(self, run_ids: list[str]) -> list[dict[str, Any]]:
        if not run_ids:
            return []
        projection = {
            "benchmark_id": 1, "run_id": 1, "testcase_id": 1,
            "routing": 1, "workload": 1, "counts": 1, "acg_lifecycle_us": 1,
            "metrics.ttft_ms.mean": 1, "metrics.e2el_ms.mean": 1, "metrics.throughput.rps": 1,
        }
        cursor = self._db[BENCHMARKS_COLLECTION].find({"run_id": {"$in": run_ids}}, projection)
        return await cursor.to_list()

    async def has_benchmark(self, run_id: str, benchmark_id: str) -> bool:
        doc = await self._db[BENCHMARKS_COLLECTION].find_one(
            {"run_id": run_id, "benchmark_id": benchmark_id}, {"_id": 1}
        )
        return doc is not None

    async def find_run_by_id(self, run_id: str) -> dict[str, Any] | None:
        return await self._db[RUNS_COLLECTION].find_one({"run_id": run_id})

    async def find_runs_for_scope(
        self, scope: DataScope, version: str, *, evolution: bool = False,
    ) -> list[dict[str, Any]]:
        flt: dict[str, Any] = {}
        if scope == DataScope.SINGLE:
            flt = {"deploy_mode": "single"}
        elif scope == DataScope.CLUSTER:
            flt = {"deploy_mode": "cluster"}
        elif scope == DataScope.SINGLE_BASELINE:
            flt = {"deploy_mode": "single", "is_baseline": True}
        elif scope == DataScope.CLUSTER_BASELINE:
            flt = {"deploy_mode": "cluster", "is_baseline": True}
        if evolution:
            flt["is_baseline"] = True
            flt["build_info.version"] = {"$type": "string", "$regex": r"\S"}
        else:
            flt["build_info.version"] = version
        cursor = self._db[RUNS_COLLECTION].find(flt).sort("started_at", DESCENDING)
        return await cursor.to_list()

    async def get_scope_counts(self, version: str) -> dict[str, int]:
        runs = await self.find_runs_for_scope(DataScope.ALL, version)
        run_meta = {
            r["run_id"]: (str(r.get("deploy_mode") or "single"), bool(r.get("is_baseline", False)))
            for r in runs
        }
        pipeline = [
            {"$match": {"run_id": {"$in": list(run_meta)}}},
            {"$group": {"_id": "$run_id", "cnt": {"$sum": 1}}},
        ]
        cursor = await self._db[BENCHMARKS_COLLECTION].aggregate(pipeline)
        per_run = {row["_id"]: int(row["cnt"]) for row in await cursor.to_list()}

        counts = {s.value: 0 for s in DataScope}
        for rid, cnt in per_run.items():
            mode, is_base = run_meta.get(rid, ("single", False))
            counts[DataScope.ALL.value] += cnt
            if mode == "cluster":
                counts[DataScope.CLUSTER.value] += cnt
                if is_base:
                    counts[DataScope.CLUSTER_BASELINE.value] += cnt
            else:
                counts[DataScope.SINGLE.value] += cnt
                if is_base:
                    counts[DataScope.SINGLE_BASELINE.value] += cnt
        return counts

    async def find_benchmarks_summary(
        self,
        mongo_filter: dict[str, Any] | None = None,
        *,
        sort_by: str = "concurrency",
        sort_order: str = "asc",
    ) -> list[dict[str, Any]]:
        mongo_sort_field = SORT_FIELD_MAP.get(sort_by, "workload.concurrency")
        direction = DESCENDING if sort_order.lower() == "desc" else ASCENDING
        sort_spec = [
            (mongo_sort_field, direction),
            ("workload.input_tokens", ASCENDING),
            ("workload.concurrency", ASCENDING),
        ]
        cursor = (
            self._db[BENCHMARKS_COLLECTION]
            .find(mongo_filter or {}, SUMMARY_PROJECTION)
            .sort(sort_spec)
        )
        return await cursor.to_list()

    async def find_benchmarks_by_series_pairs(
        self, pairs: list[tuple[str, str]]
    ) -> list[dict[str, Any]]:
        if not pairs:
            return []
        or_clauses = [{"run_id": run_id, "testcase_id": tc_id} for run_id, tc_id in pairs]
        cursor = (
            self._db[BENCHMARKS_COLLECTION]
            .find({"$or": or_clauses}, SUMMARY_PROJECTION)
            .sort("workload.concurrency", ASCENDING)
        )
        return await cursor.to_list(length=2000)

    async def find_benchmark_detail(
        self,
        *,
        benchmark_id: str | None = None,
        run_id: str | None = None,
        testcase_id: str | None = None,
        concurrency: int | None = None,
    ) -> dict[str, Any] | None:
        if benchmark_id:
            return await self._db[BENCHMARKS_COLLECTION].find_one({"benchmark_id": benchmark_id})
        if run_id and testcase_id and concurrency is not None:
            return await self._db[BENCHMARKS_COLLECTION].find_one(
                {
                    "run_id": run_id,
                    "testcase_id": testcase_id,
                    "workload.concurrency": concurrency,
                }
            )
        return None

    async def replace_existing_baseline_for_version_mode(
        self,
        *,
        version: str,
        deploy_mode: str,
        exclude_run_id: str,
    ) -> tuple[list[str], int]:
        flt: dict[str, Any] = {
            "is_baseline": True,
            "build_info.version": version,
            "deploy_mode": deploy_mode,
            "run_id": {"$ne": exclude_run_id},
        }
        coll = self._db[RUNS_COLLECTION]
        existing = await coll.find(flt, {"run_id": 1}).to_list(length=200)
        replaced_run_ids = sorted(str(d["run_id"]) for d in existing if d.get("run_id"))
        if not replaced_run_ids:
            return [], 0
        res = await coll.update_many(flt, {"$set": {"is_baseline": False}})
        return replaced_run_ids, int(res.modified_count)

    async def update_run_baseline(
        self,
        *,
        run_id: str,
        baseline: bool,
    ) -> int:
        res = await self._db[RUNS_COLLECTION].update_one(
            {"run_id": run_id},
            {"$set": {"is_baseline": baseline}},
        )
        return int(res.matched_count)
