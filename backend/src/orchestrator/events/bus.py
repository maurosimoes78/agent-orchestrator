"""Observer pattern: a minimal synchronous publish/subscribe bus."""

from __future__ import annotations

import logging
from collections.abc import Callable

from orchestrator.domain.events import Event

logger = logging.getLogger(__name__)

Subscriber = Callable[[Event], None]
Unsubscribe = Callable[[], None]


class EventBus:
    """Subject of the Observer pattern; publishers never know their observers."""

    def __init__(self) -> None:
        self._subscribers: list[Subscriber] = []

    def subscribe(self, subscriber: Subscriber) -> Unsubscribe:
        self._subscribers.append(subscriber)

        def unsubscribe() -> None:
            if subscriber in self._subscribers:
                self._subscribers.remove(subscriber)

        return unsubscribe

    def publish(self, event: Event) -> None:
        for subscriber in list(self._subscribers):
            try:
                subscriber(event)
            except Exception:  # one broken observer must not starve the others
                logger.exception("event subscriber failed")
