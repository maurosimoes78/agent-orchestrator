import asyncio

import pytest
from conftest import RecordingBus, ScriptedProvider

from orchestrator.agents.architect import ArchitectAgent
from orchestrator.agents.worker import WorkerAgent
from orchestrator.dispatch.commands import ProcessTicketCommand
from orchestrator.dispatch.dispatcher import Dispatcher
from orchestrator.domain.run import Run
from orchestrator.domain.ticket import Ticket
from orchestrator.events.notifier import RunNotifier
from orchestrator.providers.base import ProviderError

APPROVE = '{"approved": true, "feedback": "ok"}'
REJECT = '{"approved": false, "feedback": "more"}'


def command_for(
    worker: ScriptedProvider, reviewer: ScriptedProvider, notifier: RunNotifier, attempts: int = 2
) -> tuple[ProcessTicketCommand, Ticket]:
    run = Run(id="r1", task="task")
    ticket = Ticket(id="t1", title="T", description="d", max_attempts=attempts)
    run.add_ticket(ticket)
    command = ProcessTicketCommand(
        run, ticket, WorkerAgent(worker), ArchitectAgent(reviewer), notifier
    )
    return command, ticket


def statuses(bus: RecordingBus) -> list[str]:
    return [e.data["status"] for e in bus.events]


async def test_command_drives_ticket_to_done(bus: RecordingBus, notifier: RunNotifier) -> None:
    command, ticket = command_for(ScriptedProvider("result"), ScriptedProvider(APPROVE), notifier)
    await command.execute()
    assert ticket.status == "done"
    assert ticket.output == "result"
    assert statuses(bus) == ["in_progress", "review", "done"]


async def test_rejected_work_is_redone_with_feedback(
    bus: RecordingBus, notifier: RunNotifier
) -> None:
    worker = ScriptedProvider("draft", "final")
    command, ticket = command_for(worker, ScriptedProvider(REJECT, APPROVE), notifier)
    await command.execute()

    assert ticket.status == "done"
    assert ticket.attempts == 2
    assert statuses(bus) == ["in_progress", "review", "in_progress", "review", "done"]
    assert "more" in worker.calls[1][-1].content


async def test_ticket_fails_after_too_many_rejections(
    bus: RecordingBus, notifier: RunNotifier
) -> None:
    command, ticket = command_for(
        ScriptedProvider("a", "b"), ScriptedProvider(REJECT, REJECT), notifier
    )
    await command.execute()
    assert ticket.status == "failed"
    assert statuses(bus)[-1] == "failed"


@pytest.mark.parametrize(
    ("worker", "reviewer"),
    [
        (ScriptedProvider(ProviderError("offline")), ScriptedProvider()),
        (ScriptedProvider("out"), ScriptedProvider("not json at all")),
    ],
)
async def test_errors_fail_the_ticket_instead_of_escaping(
    notifier: RunNotifier, worker: ScriptedProvider, reviewer: ScriptedProvider
) -> None:
    command, ticket = command_for(worker, reviewer, notifier)
    await command.execute()
    assert ticket.status == "failed"
    assert ticket.feedback


async def test_dispatcher_respects_concurrency_limit() -> None:
    running = 0
    peak = 0

    class SlowCommand:
        async def execute(self) -> None:
            nonlocal running, peak
            running += 1
            peak = max(peak, running)
            await asyncio.sleep(0.01)
            running -= 1

    dispatcher = Dispatcher(concurrency=2)
    await dispatcher.run_all(SlowCommand() for _ in range(6))
    assert peak == 2

    peak = 0  # the limit holds across runs dispatched at the same time
    await asyncio.gather(
        dispatcher.run_all(SlowCommand() for _ in range(3)),
        dispatcher.run_all(SlowCommand() for _ in range(3)),
    )
    assert peak == 2


def test_dispatcher_rejects_zero_concurrency() -> None:
    with pytest.raises(ValueError):
        Dispatcher(concurrency=0)
