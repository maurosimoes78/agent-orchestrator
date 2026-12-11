"""The provider contract shared by every model backend.

**Strategy** pattern: agents depend on ``LLMProvider`` only, so a hosted API, a
local Ollama/llama.cpp server or the deterministic fake are interchangeable.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str


class ProviderError(Exception):
    """A provider could not produce a completion."""


class LLMProvider(Protocol):
    """Strategy interface: turn a conversation into the assistant's reply."""

    @property
    def label(self) -> str:
        """Human readable ``kind:model`` shown in the UI."""
        ...

    async def complete(self, messages: Sequence[ChatMessage]) -> str: ...
