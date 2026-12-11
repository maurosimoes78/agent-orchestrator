"""Ticket aggregate and its lifecycle.

The lifecycle is implemented with the **State** pattern: every stage is a
``TicketState`` object that decides which transitions are legal and which state
comes next. ``Ticket`` only delegates, so adding a stage never touches it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, ClassVar


class Column(StrEnum):
    """Kanban column a ticket is displayed in."""

    BACKLOG = "backlog"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    DONE = "done"


class InvalidTransitionError(Exception):
    """Raised when an action is not allowed in the ticket's current state."""


class TicketState:
    """State pattern: base state that refuses every transition."""

    name: ClassVar[str]
    column: ClassVar[Column]
    terminal: ClassVar[bool] = False

    def start(self, ticket: Ticket) -> TicketState:
        raise self._refuse("start")

    def submit(self, ticket: Ticket) -> TicketState:
        raise self._refuse("submit")

    def approve(self, ticket: Ticket) -> TicketState:
        raise self._refuse("approve")

    def reject(self, ticket: Ticket) -> TicketState:
        raise self._refuse("reject")

    def fail(self, ticket: Ticket) -> TicketState:
        raise self._refuse("fail")

    def _refuse(self, action: str) -> InvalidTransitionError:
        return InvalidTransitionError(f"cannot {action} a ticket in state '{self.name}'")


class _ActiveState(TicketState):
    """Any non-terminal state may fail (provider error, unparseable answer...)."""

    def fail(self, ticket: Ticket) -> TicketState:
        return FailedState()


class BacklogState(_ActiveState):
    name = "backlog"
    column = Column.BACKLOG

    def start(self, ticket: Ticket) -> TicketState:
        ticket.attempts += 1
        return InProgressState()


class InProgressState(_ActiveState):
    name = "in_progress"
    column = Column.IN_PROGRESS

    def submit(self, ticket: Ticket) -> TicketState:
        return ReviewState()


class ReviewState(_ActiveState):
    name = "review"
    column = Column.REVIEW

    def approve(self, ticket: Ticket) -> TicketState:
        return DoneState()

    def reject(self, ticket: Ticket) -> TicketState:
        if ticket.attempts >= ticket.max_attempts:
            return FailedState()
        ticket.attempts += 1
        return InProgressState()


class DoneState(TicketState):
    name = "done"
    column = Column.DONE
    terminal = True


class FailedState(TicketState):
    """Gave up: shown in the Done column, flagged as failed."""

    name = "failed"
    column = Column.DONE
    terminal = True


@dataclass
class Ticket:
    """A micro-task produced by the architect and executed by a worker."""

    id: str
    title: str
    description: str
    max_attempts: int = 2
    attempts: int = 0
    output: str | None = None
    feedback: str | None = None
    _state: TicketState = field(default_factory=BacklogState, repr=False)

    @property
    def status(self) -> str:
        return self._state.name

    @property
    def column(self) -> Column:
        return self._state.column

    @property
    def is_terminal(self) -> bool:
        return self._state.terminal

    def start(self) -> None:
        self._state = self._state.start(self)

    def submit(self, output: str) -> None:
        self._state = self._state.submit(self)
        self.output = output

    def approve(self, feedback: str = "") -> None:
        self._state = self._state.approve(self)
        self.feedback = feedback or None

    def reject(self, feedback: str) -> None:
        self._state = self._state.reject(self)
        self.feedback = feedback

    def fail(self, reason: str) -> None:
        self._state = self._state.fail(self)
        self.feedback = reason

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "column": self.column.value,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "output": self.output,
            "feedback": self.feedback,
        }
