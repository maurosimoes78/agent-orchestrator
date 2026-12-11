"""Events published on the bus and streamed to the browser."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class EventType(StrEnum):
    RUN_SNAPSHOT = "run.snapshot"
    RUN_UPDATED = "run.updated"
    TICKET_UPDATED = "ticket.updated"


@dataclass(frozen=True)
class Event:
    type: EventType
    run_id: str
    data: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type.value, "run_id": self.run_id, "data": self.data}
