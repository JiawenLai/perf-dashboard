from dataclasses import dataclass, field


@dataclass(frozen=True)
class MetricDefinition:
    """Metadata describing a single performance metric."""

    key: str
    label: str
    unit: str
    lower_is_better: bool
    category: str = "performance"


@dataclass(frozen=True)
class MetricProfile:
    """A named set of metrics for a specific benchmark domain (e.g. LLM, HTTP)."""

    id: str
    name: str
    description: str
    metrics: tuple[MetricDefinition, ...] = field(default_factory=tuple)

    def get_metric(self, key: str) -> MetricDefinition | None:
        for metric in self.metrics:
            if metric.key == key:
                return metric
        return None

    def is_lower_better(self, key: str, *, default: bool = True) -> bool:
        metric = self.get_metric(key)
        return metric.lower_is_better if metric is not None else default


class MetricRegistry:
    """Registry of benchmark metric profiles for generic analysis and comparison."""

    def __init__(self) -> None:
        self._profiles: dict[str, MetricProfile] = {}

    def register(self, profile: MetricProfile) -> None:
        self._profiles[profile.id] = profile

    def get(self, profile_id: str) -> MetricProfile | None:
        return self._profiles.get(profile_id)

    def list_profiles(self) -> list[MetricProfile]:
        return list(self._profiles.values())


LLM_INFERENCE_PROFILE = MetricProfile(
    id="llm_inference",
    name="LLM / ACG 推理延迟与吞吐",
    description="面向大语言模型与推理网关的 TTFT、E2EL、吞吐量、成功率及资源指标体系",
    metrics=(
        MetricDefinition("p90_ttft", "P90 TTFT", "ms", lower_is_better=True, category="latency"),
        MetricDefinition("mean_ttft", "Mean TTFT", "ms", lower_is_better=True, category="latency"),
        MetricDefinition("p90_e2el", "P90 E2EL", "ms", lower_is_better=True, category="latency"),
        MetricDefinition("mean_e2el", "Mean E2EL", "ms", lower_is_better=True, category="latency"),
        MetricDefinition(
            "throughput", "系统总吞吐", "tok/s", lower_is_better=False, category="throughput"
        ),
        MetricDefinition(
            "mean_throughput",
            "单请求吞吐",
            "tok/s",
            lower_is_better=False,
            category="throughput",
        ),
        MetricDefinition(
            "success_rate", "请求成功率", "%", lower_is_better=False, category="reliability"
        ),
        MetricDefinition(
            "error_count", "错误数", "次", lower_is_better=True, category="reliability"
        ),
        MetricDefinition(
            "cpu_avg_pct", "CPU 平均占用", "%", lower_is_better=True, category="resource"
        ),
        MetricDefinition(
            "mem_peak_mb", "峰值内存", "MB", lower_is_better=True, category="resource"
        ),
    ),
)


def create_default_metric_registry() -> MetricRegistry:
    registry = MetricRegistry()
    registry.register(LLM_INFERENCE_PROFILE)
    return registry
