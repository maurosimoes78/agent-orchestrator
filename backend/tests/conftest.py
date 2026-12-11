from __future__ import annotations

from collections.abc import AsyncIterator, Sequence

import httpx
import pytest

from orchestrator.api.app import create_app
from orchestrator.config import Settings
from orchestrator.container import Container, build_container
from orchestrator.domain.events import Event
from orchestrator.events.bus import EventBus
from orchestrator.events.notifier import RunNotifier
from orchestrator.providers.base import ChatMessage


class ScriptedProvider:
    """Test double that replays canned replies and records every conversation."""

    def __init__(self, *replies: str | Exception) -> None:
        self._replies = list(replies)
        self.calls: list[Sequence[ChatMessage]] = []

    @property
    def label(self) -> str:
        return "scripted:test"

    async def complete(self, messages: Sequence[ChatMessage]) -> str:
        self.calls.append(messages)
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class RecordingBus(EventBus):
    def __init__(self) -> None:
        super().__init__()
        self.events: list[Event] = []
        self.subscribe(self.events.append)


@pytest.fixture
def bus() -> RecordingBus:
    return RecordingBus()


@pytest.fixture
def notifier(bus: RecordingBus) -> RunNotifier:
    return RunNotifier(bus)


@pytest.fixture
async def container() -> AsyncIterator[Container]:
    built = build_container(Settings())
    yield built
    await built.aclose()


@pytest.fixture
async def client(container: Container) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=create_app(container))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http
