"""Internal publish/subscribe (plan step 9): everything that happens in a call is
published once; the test page's WebSocket and the plan's WS /ws both subscribe."""

from collections.abc import Awaitable, Callable
from typing import Any

Subscriber = Callable[[dict[str, Any]], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        self._subscribers: set[Subscriber] = set()

    def subscribe(self, subscriber: Subscriber) -> Callable[[], None]:
        """Returns a function that unsubscribes."""
        self._subscribers.add(subscriber)
        return lambda: self._subscribers.discard(subscriber)

    async def publish(self, message: dict[str, Any]) -> None:
        for subscriber in list(self._subscribers):
            try:
                await subscriber(message)
            except Exception:
                self._subscribers.discard(subscriber)  # e.g. a closed WebSocket
