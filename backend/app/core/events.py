from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, TypeVar

EventHandler = Callable[["DomainEvent"], Awaitable[None]]
E = TypeVar("E", bound="DomainEvent")


@dataclass(frozen=True)
class DomainEvent:
    """Base class for cross-module domain events."""

    event_name: str
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    payload: dict[str, Any] = field(default_factory=dict)


class EventBus:
    """Lightweight in-process async event bus for decoupling backend modules.

    Future phases can swap or bridge this to Redis Pub/Sub or a broker without
    changing module publish/subscribe contracts.
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_name: str, handler: EventHandler) -> None:
        if handler not in self._subscribers[event_name]:
            self._subscribers[event_name].append(handler)

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        handlers = self._subscribers.get(event_name)
        if handlers and handler in handlers:
            handlers.remove(handler)

    async def publish(self, event: DomainEvent) -> int:
        handlers = list(self._subscribers.get(event.event_name, ()))
        wildcard_handlers = list(self._subscribers.get("*", ()))
        all_handlers = [*handlers, *wildcard_handlers]
        for handler in all_handlers:
            await handler(event)
        return len(all_handlers)

    def list_subscribed_events(self) -> list[str]:
        return sorted(name for name, handlers in self._subscribers.items() if handlers)
