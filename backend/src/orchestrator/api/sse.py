"""Server-Sent Events for one run.

``QueueSubscriber`` is an **Adapter** (and an Observer of the bus): it turns
synchronous bus callbacks into an ``asyncio.Queue`` an async generator can await.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable

from orchestrator.domain.events import Event, EventType
from orchestrator.domain.run import Run, RunStatus
from orchestrator.events.bus import EventBus

KEEPALIVE = ": keepalive\n\n"


class QueueSubscriber:
    def __init__(self, run_id: str) -> None:
        self._run_id = run_id
        self.queue: asyncio.Queue[Event] = asyncio.Queue()

    def __call__(self, event: Event) -> None:
        if event.run_id == self._run_id:
            self.queue.put_nowait(event)


def format_sse(event: Event) -> str:
    return f"data: {json.dumps(event.to_dict())}\n\n"


def _is_terminal(event: Event) -> bool:
    return event.type is not EventType.TICKET_UPDATED and RunStatus(event.data["status"]).terminal


async def run_event_stream(
    bus: EventBus,
    run: Run,
    is_disconnected: Callable[[], object],
    keepalive_seconds: float = 15.0,
) -> AsyncIterator[str]:
    """Yield a snapshot, then every change, and stop once the run has finished.

    Subscribing *before* taking the snapshot means no change can fall between
    the two; a change seen twice is harmless because clients upsert by id.
    """
    subscriber = QueueSubscriber(run.id)
    unsubscribe = bus.subscribe(subscriber)
    try:
        snapshot = Event(EventType.RUN_SNAPSHOT, run.id, run.to_dict())
        yield format_sse(snapshot)
        if run.status.terminal:
            return
        while True:
            try:
                event = await asyncio.wait_for(subscriber.queue.get(), keepalive_seconds)
            except TimeoutError:
                if await _awaitable(is_disconnected()):
                    return
                yield KEEPALIVE
                continue
            yield format_sse(event)
            if _is_terminal(event):
                return
    finally:
        unsubscribe()


async def _awaitable(value: object) -> bool:
    if asyncio.iscoroutine(value):
        return bool(await value)
    return bool(value)
