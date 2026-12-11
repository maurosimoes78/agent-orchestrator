"""Turns domain changes into bus events, so callers never build events by hand."""

from __future__ import annotations

from orchestrator.domain.events import Event, EventType
from orchestrator.domain.run import Run
from orchestrator.domain.ticket import Ticket
from orchestrator.events.bus import EventBus


class RunNotifier:
    def __init__(self, bus: EventBus) -> None:
        self._bus = bus

    def run_changed(self, run: Run) -> None:
        self._bus.publish(Event(EventType.RUN_UPDATED, run.id, run.summary()))

    def ticket_changed(self, run: Run, ticket: Ticket) -> None:
        self._bus.publish(Event(EventType.TICKET_UPDATED, run.id, ticket.to_dict()))
