from app.core.events import DomainEvent

BASELINE_UPDATED_EVENT = "analytics.baseline_updated"


def make_baseline_updated_event(
    *,
    run_id: str,
    baseline: bool,
    version: str | None,
    topology: str,
    updated_count: int,
    replaced_run_ids: list[str],
) -> DomainEvent:
    return DomainEvent(
        event_name=BASELINE_UPDATED_EVENT,
        payload={
            "run_id": run_id,
            "baseline": baseline,
            "version": version,
            "topology": topology,
            "updated_count": updated_count,
            "replaced_run_ids": replaced_run_ids,
        },
    )
