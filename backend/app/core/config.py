from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
LOCAL_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(ROOT_ENV), str(LOCAL_ENV)],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "PerfBench Platform API"
    app_version: str = "0.2.0"
    api_v1_prefix: str = "/api/v1"
    mongo_uri: str = "mongodb://admin:change_me_123@localhost:27017/perf_db?authSource=admin"
    mongo_db: str = "perf_db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    enabled_modules: str = ""
    trace_storage_dir: str = str(Path(__file__).resolve().parents[3] / "data" / "traces")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def enabled_module_set(self) -> set[str] | None:
        items = {item.strip() for item in self.enabled_modules.split(",") if item.strip()}
        return items or None


@lru_cache
def get_settings() -> Settings:
    return Settings()
