"""The worker role: a smaller model that completes one ticket at a time."""

from __future__ import annotations

from orchestrator.agents import prompts
from orchestrator.domain.ticket import Ticket
from orchestrator.providers.base import LLMProvider


class WorkerAgent:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def execute(self, ticket: Ticket) -> str:
        reply = await self._provider.complete(
            prompts.work_messages(ticket.title, ticket.description, ticket.feedback, ticket.output)
        )
        return reply.strip()
