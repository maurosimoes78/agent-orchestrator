"""HTTP-backed providers.

``HttpChatProvider`` is a **Template Method**: it owns the request/response
round trip and error handling, while subclasses only describe the wire format
(endpoint, headers, body, how to read the answer).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

import httpx

from orchestrator.providers.base import ChatMessage, ProviderError


class HttpChatProvider(ABC):
    kind: str

    def __init__(self, client: httpx.AsyncClient, base_url: str, model: str) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")
        self._model = model

    @property
    def label(self) -> str:
        return f"{self.kind}:{self._model}"

    async def complete(self, messages: Sequence[ChatMessage]) -> str:
        url = f"{self._base_url}{self._path()}"
        try:
            response = await self._client.post(
                url, headers=self._headers(), json=self._body(messages)
            )
            response.raise_for_status()
            return self._parse(response.json())
        except httpx.HTTPStatusError as exc:
            status, detail = exc.response.status_code, exc.response.text[:300]
            raise ProviderError(f"{self.label} returned {status}: {detail}") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.label} request failed: {exc}") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError(f"{self.label} sent an unexpected response: {exc}") from exc

    @abstractmethod
    def _path(self) -> str: ...

    @abstractmethod
    def _headers(self) -> dict[str, str]: ...

    @abstractmethod
    def _body(self, messages: Sequence[ChatMessage]) -> dict[str, Any]: ...

    @abstractmethod
    def _parse(self, payload: Any) -> str: ...


class OpenAICompatibleProvider(HttpChatProvider):
    """``/chat/completions`` dialect: OpenAI, Ollama, llama.cpp server, vLLM..."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        model: str,
        api_key: str | None = None,
        kind: str = "openai",
    ) -> None:
        super().__init__(client, base_url, model)
        self._api_key = api_key
        self.kind = kind

    def _path(self) -> str:
        return "/chat/completions"

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}

    def _body(self, messages: Sequence[ChatMessage]) -> dict[str, Any]:
        return {
            "model": self._model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": 0.2,
            "stream": False,
        }

    def _parse(self, payload: Any) -> str:
        return str(payload["choices"][0]["message"]["content"])


class AnthropicProvider(HttpChatProvider):
    """Anthropic Messages API: the system prompt travels outside the messages."""

    kind = "anthropic"
    API_VERSION = "2023-06-01"

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        model: str,
        api_key: str,
        max_tokens: int = 2048,
    ) -> None:
        super().__init__(client, base_url, model)
        self._api_key = api_key
        self._max_tokens = max_tokens

    def _path(self) -> str:
        return "/messages"

    def _headers(self) -> dict[str, str]:
        return {"x-api-key": self._api_key, "anthropic-version": self.API_VERSION}

    def _body(self, messages: Sequence[ChatMessage]) -> dict[str, Any]:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        body: dict[str, Any] = {
            "model": self._model,
            "max_tokens": self._max_tokens,
            "messages": [
                {"role": m.role, "content": m.content} for m in messages if m.role != "system"
            ],
        }
        if system:
            body["system"] = system
        return body

    def _parse(self, payload: Any) -> str:
        return "".join(block["text"] for block in payload["content"] if block.get("type") == "text")
