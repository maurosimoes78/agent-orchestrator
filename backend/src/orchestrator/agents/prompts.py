"""Prompt templates shared by the agents and understood by the fake provider."""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum

from orchestrator.providers.base import ChatMessage


class Intent(StrEnum):
    PLAN = "plan"
    WORK = "work"
    REVIEW = "review"


TICKET_PREFIX = "Ticket: "
TASK_PREFIX = "Task:\n"
FEEDBACK_HEADER = "Reviewer feedback on your previous attempt:"
SUBMISSION_HEADER = "Submitted work:"

_SYSTEM: dict[Intent, str] = {
    Intent.PLAN: (
        "You are a software architect. Break the user's task into small, independent "
        "micro-tickets that a smaller developer model can complete one at a time. "
        'Reply with JSON only: {"tickets": [{"title": "...", "description": "..."}]}.'
    ),
    Intent.WORK: (
        "You are a focused developer. Complete exactly the ticket you are given and "
        "reply with the finished result only, without preamble."
    ),
    Intent.REVIEW: (
        "You are a strict reviewer. Decide whether the submitted work fully completes "
        'the ticket. Reply with JSON only: {"approved": true|false, "feedback": "..."}.'
    ),
}


def intent_of(messages: Sequence[ChatMessage]) -> Intent | None:
    """Which of our prompts a conversation was built from, if any."""
    system = next((m.content for m in messages if m.role == "system"), None)
    return next((intent for intent, text in _SYSTEM.items() if text == system), None)


def _conversation(intent: Intent, user: str) -> list[ChatMessage]:
    return [ChatMessage("system", _SYSTEM[intent]), ChatMessage("user", user)]


def _ticket_text(title: str, description: str) -> str:
    return f"{TICKET_PREFIX}{title}\n\n{description}"


def plan_messages(task: str, max_tickets: int) -> list[ChatMessage]:
    return _conversation(
        Intent.PLAN, f"{TASK_PREFIX}{task}\n\nProduce between 1 and {max_tickets} tickets."
    )


def work_messages(
    title: str, description: str, feedback: str | None, previous_output: str | None
) -> list[ChatMessage]:
    text = _ticket_text(title, description)
    if feedback:
        text += f"\n\n{FEEDBACK_HEADER}\n{feedback}\n\nPrevious attempt:\n{previous_output or ''}"
    return _conversation(Intent.WORK, text)


def review_messages(title: str, description: str, output: str) -> list[ChatMessage]:
    return _conversation(
        Intent.REVIEW, f"{_ticket_text(title, description)}\n\n{SUBMISSION_HEADER}\n{output}"
    )
