"""The run workflow as a LangGraph state graph.

    START -> plan --(tickets?)--> dispatch -> finalize -> END
                  \\--(none)------------------^

Each node is a small async function; the graph only wires them, so the steps
stay testable on their own.
"""

from __future__ import annotations

import uuid
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from orchestrator.agents.architect import ArchitectAgent
from orchestrator.agents.worker import WorkerAgent
from orchestrator.dispatch.commands import ProcessTicketCommand
from orchestrator.dispatch.dispatcher import Dispatcher
from orchestrator.domain.run import Run, RunStatus
from orchestrator.domain.ticket import Ticket
from orchestrator.events.notifier import RunNotifier


class PipelineState(TypedDict, total=False):
    run: Run
    error: str


class RunPipeline:
    def __init__(
        self,
        architect: ArchitectAgent,
        worker: WorkerAgent,
        dispatcher: Dispatcher,
        notifier: RunNotifier,
        max_attempts: int = 2,
    ) -> None:
        self._architect = architect
        self._worker = worker
        self._dispatcher = dispatcher
        self._notifier = notifier
        self._max_attempts = max_attempts
        self._graph = self._build()

    async def execute(self, run: Run) -> None:
        await self._graph.ainvoke({"run": run})

    def _build(self) -> Any:
        graph = StateGraph(PipelineState)
        graph.add_node("plan", self._plan)
        graph.add_node("dispatch", self._dispatch)
        graph.add_node("finalize", self._finalize)
        graph.add_edge(START, "plan")
        graph.add_conditional_edges(
            "plan",
            lambda state: "dispatch" if state["run"].tickets else "finalize",
            ["dispatch", "finalize"],
        )
        graph.add_edge("dispatch", "finalize")
        graph.add_edge("finalize", END)
        return graph.compile()

    async def _plan(self, state: PipelineState) -> PipelineState:
        run = state["run"]
        try:
            drafts = await self._architect.plan(run.task)
        except Exception as exc:  # surfaced on the board instead of crashing the run
            return {"error": f"planning failed: {type(exc).__name__}: {exc}"}
        for draft in drafts:
            ticket = Ticket(
                id=uuid.uuid4().hex[:8],
                title=draft.title,
                description=draft.description,
                max_attempts=self._max_attempts,
            )
            run.add_ticket(ticket)
            self._notifier.ticket_changed(run, ticket)
        run.status = RunStatus.RUNNING
        self._notifier.run_changed(run)
        return {}

    async def _dispatch(self, state: PipelineState) -> PipelineState:
        run = state["run"]
        await self._dispatcher.run_all(
            ProcessTicketCommand(run, ticket, self._worker, self._architect, self._notifier)
            for ticket in list(run.tickets.values())
        )
        return {}

    async def _finalize(self, state: PipelineState) -> PipelineState:
        run = state["run"]
        failed = sum(ticket.status == "failed" for ticket in run.tickets.values())
        run.error = state.get("error") or (
            f"{failed} of {len(run.tickets)} tickets failed" if failed else None
        )
        run.status = RunStatus.FAILED if run.error else RunStatus.COMPLETED
        self._notifier.run_changed(run)
        return {}
