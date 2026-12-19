from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase


class FocusRepository:
    def __init__(self, db: AsyncDatabase) -> None:
        self._collection = db["report_focus"]

    async def get(self, version: str, run_id: str) -> list[str]:
        doc = await self._collection.find_one({"_id": {"version": version, "run_id": run_id}})
        return doc["benchmark_ids"] if doc else []

    async def set_focus(
        self, version: str, run_id: str, benchmark_id: str, focused: bool
    ) -> list[str]:
        # Atomic membership changes preserve concurrent edits to other rows.
        operator = "$addToSet" if focused else "$pull"
        doc = await self._collection.find_one_and_update(
            {"_id": {"version": version, "run_id": run_id}},
            {operator: {"benchmark_ids": benchmark_id}},
            upsert=focused,
            return_document=ReturnDocument.AFTER,
        )
        return doc["benchmark_ids"] if doc else []
