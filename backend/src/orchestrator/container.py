"""Composition root: the only place where concrete classes are wired together."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from orchestrator.agents.architect import ArchitectAgent
from orchestrator.agents.worker import WorkerAgent
from orchestrator.config import Settings
from orchestrator.dispatch.dispatcher import Dispatcher
from orchestrator.events.bus import EventBus
from orchestrator.events.notifier import RunNotifier
from orchestrator.providers.base import LLMProvider
from orchestrator.providers.factory import ProviderFactory, default_factory
from orchestrator.workflow.graph import RunPipeline
from orchestrator.workflow.orchestrator import Orchestrator
from orchestrator.workflow.registry import RunRegistry


@dataclass
class Container:
    settings: Settings
    bus: EventBus
    http_client: httpx.AsyncClient
    architect_provider: LLMProvider
    worker_provider: LLMProvider
    orchestrator: Orchestrator

    async def aclose(self) -> None:
        await self.orchestrator.wait_idle()
        await self.http_client.aclose()


def build_container(settings: Settings, factory: ProviderFactory | None = None) -> Container:
    factory = factory or default_factory()
    bus = EventBus()
    notifier = RunNotifier(bus)
    http_client = httpx.AsyncClient(timeout=settings.request_timeout_seconds)
    architect_provider = factory.create(settings.architect, http_client)
    worker_provider = factory.create(settings.worker, http_client)
    pipeline = RunPipeline(
        architect=ArchitectAgent(architect_provider, settings.max_tickets),
        worker=WorkerAgent(worker_provider),
        dispatcher=Dispatcher(settings.worker_concurrency),
        notifier=notifier,
        max_attempts=settings.max_attempts,
    )
    return Container(
        settings=settings,
        bus=bus,
        http_client=http_client,
        architect_provider=architect_provider,
        worker_provider=worker_provider,
        orchestrator=Orchestrator(pipeline, RunRegistry(), notifier),
    )
