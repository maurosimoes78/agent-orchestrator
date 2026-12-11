"""The controller role: plans the task and reviews the workers' output."""

from __future__ import annotations

from orchestrator.agents import prompts
from orchestrator.agents.parsing import ReviewVerdict, TicketDraft, parse_plan, parse_review
from orchestrator.domain.ticket import Ticket
from orchestrator.providers.base import LLMProvider


class ArchitectAgent:
    def __init__(self, provider: LLMProvider, max_tickets: int = 8) -> None:
        self._provider = provider
        self._max_tickets = max_tickets

    async def plan(self, task: str) -> list[TicketDraft]:
        reply = await self._provider.complete(prompts.plan_messages(task, self._max_tickets))
        return parse_plan(reply, self._max_tickets)

    async def review(self, ticket: Ticket) -> ReviewVerdict:
        reply = await self._provider.complete(
            prompts.review_messages(ticket.title, ticket.description, ticket.output or "")
        )
        return parse_review(reply)
