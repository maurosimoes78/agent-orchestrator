"""**Command** pattern: one object per unit of dispatchable work.

A ``ProcessTicketCommand`` carries everything needed to drive one ticket from
the backlog to a terminal state, so the dispatcher (the invoker) can queue,
throttle and run commands without knowing what they do.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Protocol

from orchestrator.agents.architect import ArchitectAgent
from orchestrator.agents.worker import WorkerAgent
from orchestrator.domain.run import Run
from orchestrator.domain.ticket import Ticket
from orchestrator.events.notifier import RunNotifier

logger = logging.getLogger(__name__)


class Command(Protocol):
    async def execute(self) -> None: ...


class ProcessTicketCommand:
    def __init__(
        self,
        run: Run,
        ticket: Ticket,
        worker: WorkerAgent,
        architect: ArchitectAgent,
        notifier: RunNotifier,
    ) -> None:
        self._run = run
        self._ticket = ticket
        self._worker = worker
        self._architect = architect
        self._notifier = notifier

    async def execute(self) -> None:
        ticket = self._ticket
        try:
            self._apply(ticket.start)
            while not ticket.is_terminal:
                output = await self._worker.execute(ticket)
                self._apply(ticket.submit, output)
                verdict = await self._architect.review(ticket)
                if verdict.approved:
                    self._apply(ticket.approve, verdict.feedback)
                else:
                    self._apply(ticket.reject, verdict.feedback or "Rejected.")
        except Exception as exc:  # a misbehaving model must never leave a card stuck
            logger.warning("ticket %s failed: %s", ticket.id, exc)
            self._apply(ticket.fail, f"{type(exc).__name__}: {exc}")

    def _apply(self, transition: Callable[..., None], *args: str) -> None:
        transition(*args)
        self._notifier.ticket_changed(self._run, self._ticket)
