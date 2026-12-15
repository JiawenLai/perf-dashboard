import re
from datetime import datetime
from typing import Any

from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.analytics.schemas import DataScope

SCOPE_TO_COLLECTION: dict[DataScope, str] = {
    DataScope.ALL: "perf_latency",
    DataScope.SINGLE: "table_acg_single_instance_latency",
    DataScope.CLUSTER: "table_acg_cluster_instance_latency",
    DataScope.SINGLE_BASELINE: "table_acg_single_instance_latency_baseline",
    DataScope.CLUSTER_BASELINE: "table_acg_cluster_instance_latency_baseline",
}

SORT_FIELD_MAP: dict[str, str] = {
    "concurrency": "concurrency",
    "p90_ttft": "P90_TTFT",
    "mean_ttft": "mean_TTFT",
    "throughput": "throughput",
    "mean_throughput": "mean_throughput",
    "p90_e2el": "P90_E2EL",
    "mean_e2el": "mean_E2EL",
    "success_rate": "success_rate",
    "run_started_at": "run_started_at",
    "version": "version",
}


class PerfRepository:
    def __init__(self, db: AsyncDatabase) -> None:
        self._db = db

    def _collection(self, scope: DataScope):
        return self._db[SCOPE_TO_COLLECTION[scope]]

    async def get_scope_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for scope, coll_name in SCOPE_TO_COLLECTION.items():
            counts[scope.value] = await self._db[coll_name].count_documents({})
        return counts

    async def get_collection_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for coll_name in SCOPE_TO_COLLECTION.values():
            counts[coll_name] = await self._db[coll_name].count_documents({})
        return counts

    async def get_filter_facets(self, scope: DataScope) -> dict[str, Any]:
        coll = self._collection(scope)
        pipeline = [
            {
                "$facet": {
                    "versions": [{"$group": {"_id": "$version"}}],
                    "date_versions": [{"$group": {"_id": "$date_version"}}],
                    "access_paths": [{"$group": {"_id": "$access_path"}}],
                    "router_types": [{"$group": {"_id": "$router_type"}}],
                    "token_ratios": [{"$group": {"_id": "$token_ratio"}}],
                    "product_types": [{"$group": {"_id": "$product_type"}}],
                    "testcase_ids": [{"$group": {"_id": "$testcaseID"}}],
                    "hw_info_ids": [{"$group": {"_id": "$hw_info_id"}}],
                    "models": [{"$group": {"_id": "$env_key_software_config.model"}}],
                    "engines": [{"$group": {"_id": "$env_key_software_config.engine"}}],
                    "run_ids": [{"$group": {"_id": "$run_id"}}],
                    "concurrencies": [{"$group": {"_id": "$concurrency"}}],
                    "node_counts": [{"$group": {"_id": "$node_count"}}],
                    "bounds": [
                        {
                            "$group": {
                                "_id": None,
                                "concurrency_min": {"$min": "$concurrency"},
                                "concurrency_max": {"$max": "$concurrency"},
                                "date_min": {"$min": "$run_started_at"},
                                "date_max": {"$max": "$run_started_at"},
                            }
                        }
                    ],
                }
            }
        ]
        cursor = await coll.aggregate(pipeline)
        rows = await cursor.to_list(length=1)
        return rows[0] if rows else {}

    @staticmethod
    def build_mongo_filter(
        *,
        baseline: bool | None = None,
        versions: list[str] | None = None,
        date_versions: list[str] | None = None,
        access_paths: list[str] | None = None,
        router_types: list[str] | None = None,
        token_ratios: list[str] | None = None,
        product_types: list[str] | None = None,
        testcase_ids: list[str] | None = None,
        hw_info_ids: list[str] | None = None,
        models: list[str] | None = None,
        engines: list[str] | None = None,
        run_ids: list[str] | None = None,
        execution_ids: list[str] | None = None,
        concurrencies: list[int] | None = None,
        concurrency_min: int | None = None,
        concurrency_max: int | None = None,
        node_count_min: int | None = None,
        node_count_max: int | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        keyword: str | None = None,
    ) -> dict[str, Any]:
        clauses: list[dict[str, Any]] = []

        if baseline is not None:
            clauses.append({"baseline": baseline})

        multi_field_filters: list[tuple[str, list[str] | None]] = [
            ("version", versions),
            ("date_version", date_versions),
            ("access_path", access_paths),
            ("router_type", router_types),
            ("token_ratio", token_ratios),
            ("product_type", product_types),
            ("testcaseID", testcase_ids),
            ("hw_info_id", hw_info_ids),
            ("env_key_software_config.model", models),
            ("env_key_software_config.engine", engines),
            ("run_id", run_ids),
            ("execution_id", execution_ids),
        ]
        for field_name, values in multi_field_filters:
            cleaned = [v for v in (values or []) if v]
            if cleaned:
                clauses.append({field_name: {"$in": cleaned}})

        if concurrencies:
            clauses.append({"concurrency": {"$in": concurrencies}})

        conc_range: dict[str, Any] = {}
        if concurrency_min is not None:
            conc_range["$gte"] = concurrency_min
        if concurrency_max is not None:
            conc_range["$lte"] = concurrency_max
        if conc_range:
            clauses.append({"concurrency": conc_range})

        node_range: dict[str, Any] = {}
        if node_count_min is not None:
            node_range["$gte"] = node_count_min
        if node_count_max is not None:
            node_range["$lte"] = node_count_max
        if node_range:
            clauses.append({"node_count": node_range})

        date_range: dict[str, Any] = {}
        if date_from is not None:
            date_range["$gte"] = date_from
        if date_to is not None:
            date_range["$lte"] = date_to
        if date_range:
            clauses.append({"run_started_at": date_range})

        if keyword and keyword.strip():
            escaped = re.escape(keyword.strip())
            regex = {"$regex": escaped, "$options": "i"}
            clauses.append(
                {
                    "$or": [
                        {"testcaseID": regex},
                        {"version": regex},
                        {"run_id": regex},
                        {"execution_id": regex},
                        {"hw_info_id": regex},
                        {"product_type": regex},
                        {"env_key_software_config.model": regex},
                    ]
                }
            )

        if not clauses:
            return {}
        if len(clauses) == 1:
            return clauses[0]
        return {"$and": clauses}

    async def find_records(
        self,
        scope: DataScope,
        mongo_filter: dict[str, Any],
        *,
        sort_by: str = "concurrency",
        sort_order: str = "asc",
    ) -> list[dict[str, Any]]:
        coll = self._collection(scope)
        mongo_sort_field = SORT_FIELD_MAP.get(sort_by, "concurrency")
        direction = DESCENDING if sort_order.lower() == "desc" else ASCENDING
        sort_spec = [
            (mongo_sort_field, direction),
            ("run_started_at", DESCENDING),
            ("concurrency", ASCENDING),
        ]
        cursor = coll.find(mongo_filter).sort(sort_spec)
        return await cursor.to_list(length=5000)

    async def find_all_docs(self) -> list[dict[str, Any]]:
        cursor = self._db["perf_latency"].find({}).sort(
            [("baseline", DESCENDING), ("run_started_at", DESCENDING), ("concurrency", ASCENDING)]
        )
        return await cursor.to_list(length=5000)

    async def find_docs_by_series_pairs(
        self, pairs: list[tuple[str, str]]
    ) -> list[dict[str, Any]]:
        if not pairs:
            return []
        or_clauses = [{"execution_id": exec_id, "testcaseID": tc_id} for exec_id, tc_id in pairs]
        cursor = self._db["perf_latency"].find({"$or": or_clauses}).sort("concurrency", ASCENDING)
        return await cursor.to_list(length=2000)

    @staticmethod
    def _run_match_filter(run_id: str) -> dict[str, Any]:
        return {
            "$or": [
                {"run_id": run_id},
                {"run_id": None, "execution_id": run_id},
                {"run_id": {"$exists": False}, "execution_id": run_id},
            ]
        }

    async def find_docs_by_run_id(self, run_id: str) -> list[dict[str, Any]]:
        cursor = self._db["perf_latency"].find(self._run_match_filter(run_id))
        return await cursor.to_list(length=2000)

    async def replace_existing_baseline_for_version_topology(
        self,
        *,
        version: str,
        is_single: bool,
        exclude_run_id: str,
    ) -> tuple[list[str], int]:
        node_clause: dict[str, Any] = {"node_count": 1} if is_single else {"node_count": {"$gt": 1}}
        flt: dict[str, Any] = {
            "$and": [
                {"baseline": True},
                {"version": version},
                node_clause,
                {"$nor": [self._run_match_filter(exclude_run_id)]},
            ]
        }
        coll = self._db["perf_latency"]
        existing_docs = await coll.find(flt, {"run_id": 1, "execution_id": 1}).to_list(length=2000)
        replaced_run_ids = sorted(
            {str(d.get("run_id") or d.get("execution_id") or "") for d in existing_docs} - {""}
        )
        if not existing_docs:
            return [], 0
        res = await coll.update_many(flt, {"$set": {"baseline": False}})
        return replaced_run_ids, int(res.modified_count)

    async def update_run_baseline(
        self,
        *,
        run_id: str,
        baseline: bool,
    ) -> int:
        res = await self._db["perf_latency"].update_many(
            self._run_match_filter(run_id),
            {"$set": {"baseline": baseline}},
        )
        return int(res.matched_count)
