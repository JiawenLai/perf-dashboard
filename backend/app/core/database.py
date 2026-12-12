from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings


class MongoManager:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: AsyncMongoClient | None = None

    async def connect(self) -> None:
        self._client = AsyncMongoClient(
            self._settings.mongo_uri,
            serverSelectionTimeoutMS=5000,
        )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None

    @property
    def db(self) -> AsyncDatabase:
        if self._client is None:
            raise RuntimeError("MongoManager is not connected")
        return self._client[self._settings.mongo_db]

    async def ping(self) -> bool:
        result = await self.db.command("ping")
        return bool(result.get("ok"))
