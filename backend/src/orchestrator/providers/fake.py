"""Deterministic provider for the demo and the tests: no key, no GPU, no network.

It plays every role by recognising which prompt it was given. To make the
review loop visible, the first attempt at roughly one ticket in three comes back
as a draft that the fake reviewer rejects; the reworked attempt is approved.
"""

from __future__ import annotations

import asyncio
import json
import re
import zlib
from collections.abc import Sequence

from orchestrator.agents import prompts
from orchestrator.agents.prompts import Intent
from orchestrator.providers.base import ChatMessage, ProviderError

_DRAFT_MARK = "DRAFT"
_TEMPLATE_STEPS = (
    ("Clarify requirements", "List the goals, constraints and acceptance criteria"),
    ("Design the solution", "Sketch the components and how they interact"),
    ("Implement the core", "Write the main code path"),
    ("Write tests", "Cover the behaviour with automated tests"),
)


class FakeProvider:
    def __init__(self, delay_seconds: float = 0.0) -> None:
        self._delay = delay_seconds

    @property
    def label(self) -> str:
        return "fake:deterministic"

    async def complete(self, messages: Sequence[ChatMessage]) -> str:
        if self._delay:
            await asyncio.sleep(self._delay)
        user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        match prompts.intent_of(messages):
            case Intent.PLAN:
                return self._plan(user)
            case Intent.WORK:
                return self._work(user)
            case Intent.REVIEW:
                return self._review(user)
            case _:
                raise ProviderError("fake provider only understands the orchestrator prompts")

    @staticmethod
    def needs_rework(title: str) -> bool:
        """Whether the first attempt at ``title`` is deliberately a draft."""
        return zlib.crc32(title.encode()) % 3 == 0

    def _plan(self, user: str) -> str:
        task = user.removeprefix(prompts.TASK_PREFIX).split("\n\n", 1)[0].strip()
        sentences = [s.strip() for s in re.split(r"[.;\n]+", task) if s.strip()]
        if len(sentences) > 1:
            tickets = [{"title": s[:80], "description": s} for s in sentences]
        else:
            tickets = [
                {"title": title, "description": f"{detail} for: {task}"}
                for title, detail in _TEMPLATE_STEPS
            ]
        return json.dumps({"tickets": tickets})

    def _work(self, user: str) -> str:
        title = _ticket_title(user)
        if prompts.FEEDBACK_HEADER not in user and self.needs_rework(title):
            return f"{_DRAFT_MARK}: rough outline for '{title}'."
        return f"Completed '{title}' with a working implementation and notes."

    def _review(self, user: str) -> str:
        submission = user.split(prompts.SUBMISSION_HEADER, 1)[-1].strip()
        if submission.startswith(_DRAFT_MARK):
            verdict = {"approved": False, "feedback": "This is only an outline; finish it."}
        else:
            verdict = {"approved": True, "feedback": "Looks good."}
        return json.dumps(verdict)


def _ticket_title(user: str) -> str:
    first_line = user.split("\n", 1)[0]
    return first_line.removeprefix(prompts.TICKET_PREFIX).strip()
