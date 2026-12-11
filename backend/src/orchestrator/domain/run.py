"""A run: one task submitted by a user, decomposed into tickets."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from orchestrator.domain.ticket import Ticket


class RunStatus(StrEnum):
    PLANNING = "planning"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

    @property
    def terminal(self) -> bool:
        return self in (RunStatus.COMPLETED, RunStatus.FAILED)


@dataclass
class Run:
    id: str
    task: str
    status: RunStatus = RunStatus.PLANNING
    error: str | None = None
    tickets: dict[str, Ticket] = field(default_factory=dict)

    def add_ticket(self, ticket: Ticket) -> None:
        self.tickets[ticket.id] = ticket

    def summary(self) -> dict[str, Any]:
        """Run fields without its tickets."""
        return {"id": self.id, "task": self.task, "status": self.status.value, "error": self.error}

    def to_dict(self) -> dict[str, Any]:
        return {**self.summary(), "tickets": [t.to_dict() for t in self.tickets.values()]}
