"""Invoker of the Command pattern: runs commands with bounded concurrency."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable

from orchestrator.dispatch.commands import Command


class Dispatcher:
    def __init__(self, concurrency: int = 2) -> None:
        if concurrency < 1:
            raise ValueError("concurrency must be at least 1")
        self._concurrency = concurrency

    async def run_all(self, commands: Iterable[Command]) -> None:
        semaphore = asyncio.Semaphore(self._concurrency)

        async def guarded(command: Command) -> None:
            async with semaphore:
                await command.execute()

        await asyncio.gather(*(guarded(command) for command in commands))
