"""**Facade** used by the API: start runs in the background and look them up."""

from __future__ import annotations

import asyncio
import logging
import uuid

from orchestrator.domain.run import Run, RunStatus
from orchestrator.events.notifier import RunNotifier
from orchestrator.workflow.graph import RunPipeline
from orchestrator.workflow.registry import RunRegistry

logger = logging.getLogger(__name__)


class Orchestrator:
    def __init__(self, pipeline: RunPipeline, registry: RunRegistry, notifier: RunNotifier) -> None:
        self._pipeline = pipeline
        self._registry = registry
        self._notifier = notifier
        self._tasks: set[asyncio.Task[None]] = set()

    def start(self, task: str) -> Run:
        run = Run(id=uuid.uuid4().hex[:12], task=task)
        self._registry.add(run)
        self._notifier.run_changed(run)
        background = asyncio.create_task(self._execute(run))
        self._tasks.add(background)  # keep a reference until it finishes
        background.add_done_callback(self._tasks.discard)
        return run

    async def wait_idle(self) -> None:
        """Wait for every run started so far."""
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    async def shutdown(self) -> None:
        """Cancel the runs still in flight; a model call may take minutes."""
        for task in self._tasks:
            task.cancel()
        await self.wait_idle()

    def get(self, run_id: str) -> Run | None:
        return self._registry.get(run_id)

    def runs(self) -> list[Run]:
        return self._registry.all()

    async def _execute(self, run: Run) -> None:
        try:
            await self._pipeline.execute(run)
        except Exception as exc:
            logger.exception("run %s crashed", run.id)
            run.status = RunStatus.FAILED
            run.error = f"{type(exc).__name__}: {exc}"
            self._notifier.run_changed(run)
