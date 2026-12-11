"""Invoker of the Command pattern: runs commands with bounded concurrency."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable

from orchestrator.dispatch.commands import Command


class Dispatcher:
    """One dispatcher is shared by every run, so the limit is global.

    That is the point of the limit: a single local GPU serving the worker model
    must not receive more requests than it can handle, however many runs are
    active.
    """

    def __init__(self, concurrency: int = 2) -> None:
        if concurrency < 1:
            raise ValueError("concurrency must be at least 1")
        self._slots = asyncio.Semaphore(concurrency)

    async def run_all(self, commands: Iterable[Command]) -> None:
        async def guarded(command: Command) -> None:
            async with self._slots:
                await command.execute()

        await asyncio.gather(*(guarded(command) for command in commands))
