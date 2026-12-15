from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    mongodb_connected: bool
    database: str
    counts: dict[str, int] = Field(default_factory=dict)


class ModuleInfo(BaseModel):
    id: str
    name: str
    description: str
    version: str
    api_prefix: str
    capabilities: list[str] = Field(default_factory=list)


class MetricDefinitionInfo(BaseModel):
    key: str
    label: str
    unit: str
    lower_is_better: bool
    category: str


class MetricProfileInfo(BaseModel):
    id: str
    name: str
    description: str
    metrics: list[MetricDefinitionInfo] = Field(default_factory=list)


class RunnerInfo(BaseModel):
    id: str
    display_name: str
    description: str
    supported_profiles: list[str] = Field(default_factory=list)


class PlatformInfoResponse(BaseModel):
    platform_name: str
    version: str
    api_v1_prefix: str
    modules: list[ModuleInfo] = Field(default_factory=list)
    metric_profiles: list[MetricProfileInfo] = Field(default_factory=list)
    runners: list[RunnerInfo] = Field(default_factory=list)
    subscribed_events: list[str] = Field(default_factory=list)
