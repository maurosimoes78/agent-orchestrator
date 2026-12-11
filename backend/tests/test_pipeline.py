from conftest import RecordingBus, ScriptedProvider

from orchestrator.agents.architect import ArchitectAgent
from orchestrator.agents.worker import WorkerAgent
from orchestrator.dispatch.dispatcher import Dispatcher
from orchestrator.domain.events import EventType
from orchestrator.domain.run import Run, RunStatus
from orchestrator.events.notifier import RunNotifier
from orchestrator.providers.base import LLMProvider, ProviderError
from orchestrator.providers.fake import FakeProvider
from orchestrator.workflow.graph import RunPipeline


def pipeline(provider: LLMProvider, notifier: RunNotifier) -> RunPipeline:
    return RunPipeline(
        architect=ArchitectAgent(provider),
        worker=WorkerAgent(provider),
        dispatcher=Dispatcher(2),
        notifier=notifier,
    )


async def test_fake_run_completes_every_ticket(bus: RecordingBus, notifier: RunNotifier) -> None:
    run = Run(id="r1", task="Build a todo app")
    await pipeline(FakeProvider(), notifier).execute(run)

    assert run.status is RunStatus.COMPLETED
    assert len(run.tickets) == 4
    assert {t.status for t in run.tickets.values()} == {"done"}
    reworked = [t for t in run.tickets.values() if FakeProvider.needs_rework(t.title)]
    assert all(t.attempts == 2 for t in reworked)

    run_statuses = [e.data["status"] for e in bus.events if e.type is EventType.RUN_UPDATED]
    assert run_statuses == ["running", "completed"]


async def test_fake_run_is_deterministic(notifier: RunNotifier) -> None:
    first, second = Run(id="a", task="One. Two. Three"), Run(id="b", task="One. Two. Three")
    await pipeline(FakeProvider(), notifier).execute(first)
    await pipeline(FakeProvider(), notifier).execute(second)

    def shape(run: Run) -> list[tuple[str, str, int]]:
        return [(t.title, t.status, t.attempts) for t in run.tickets.values()]

    assert shape(first) == shape(second)


async def test_failed_tickets_fail_the_run(notifier: RunNotifier) -> None:
    plan = '{"tickets": [{"title": "A"}]}'
    provider = ScriptedProvider(plan, ProviderError("worker offline"))
    run = Run(id="r1", task="anything")
    await pipeline(provider, notifier).execute(run)

    assert run.status is RunStatus.FAILED
    assert run.error == "1 of 1 tickets failed"


async def test_planning_failure_fails_the_run(bus: RecordingBus, notifier: RunNotifier) -> None:
    run = Run(id="r1", task="anything")
    await pipeline(ScriptedProvider("I cannot do JSON"), notifier).execute(run)

    assert run.status is RunStatus.FAILED
    assert run.error and "planning failed" in run.error
    assert run.tickets == {}
    assert bus.events[-1].data["status"] == "failed"
