"""**Factory** that turns a ``ProviderConfig`` into a concrete ``LLMProvider``.

Builders are registered by kind: the factory itself never changes when a backend
is added, only the registration list in ``default_factory`` grows (Open/Closed).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import httpx

from orchestrator.providers.base import LLMProvider
from orchestrator.providers.fake import FakeProvider
from orchestrator.providers.http import AnthropicProvider, OpenAICompatibleProvider


@dataclass(frozen=True)
class ProviderConfig:
    kind: str = "fake"
    model: str = ""
    base_url: str | None = None
    api_key: str | None = None
    fake_delay_seconds: float = 0.0

    @classmethod
    def from_env(cls, prefix: str, env: Mapping[str, str]) -> ProviderConfig:
        """Read ``<PREFIX>_PROVIDER``, ``_MODEL``, ``_BASE_URL`` and ``_API_KEY``."""
        return cls(
            kind=env.get(f"{prefix}_PROVIDER", "fake").strip().lower(),
            model=env.get(f"{prefix}_MODEL", "").strip(),
            base_url=env.get(f"{prefix}_BASE_URL") or None,
            api_key=env.get(f"{prefix}_API_KEY") or None,
            fake_delay_seconds=float(env.get("FAKE_DELAY_SECONDS", "0") or 0),
        )


Builder = Callable[[ProviderConfig, httpx.AsyncClient], LLMProvider]


class UnknownProviderError(ValueError):
    pass


class ProviderFactory:
    def __init__(self) -> None:
        self._builders: dict[str, Builder] = {}

    def register(self, kind: str, builder: Builder) -> None:
        self._builders[kind] = builder

    @property
    def kinds(self) -> list[str]:
        return sorted(self._builders)

    def create(self, config: ProviderConfig, client: httpx.AsyncClient) -> LLMProvider:
        try:
            builder = self._builders[config.kind]
        except KeyError:
            raise UnknownProviderError(
                f"unknown provider '{config.kind}', expected one of {self.kinds}"
            ) from None
        return builder(config, client)


def _require(value: str | None, what: str, config: ProviderConfig) -> str:
    if not value:
        raise ValueError(f"provider '{config.kind}' needs {what}")
    return value


def _openai_like(kind: str, default_url: str | None, default_model: str | None) -> Builder:
    def build(config: ProviderConfig, client: httpx.AsyncClient) -> LLMProvider:
        return OpenAICompatibleProvider(
            client,
            base_url=_require(config.base_url or default_url, "a base URL", config),
            model=_require(config.model or default_model, "a model", config),
            api_key=config.api_key,
            kind=kind,
        )

    return build


def _anthropic(config: ProviderConfig, client: httpx.AsyncClient) -> LLMProvider:
    return AnthropicProvider(
        client,
        base_url=config.base_url or "https://api.anthropic.com/v1",
        model=_require(config.model, "a model", config),
        api_key=_require(config.api_key, "an API key", config),
    )


def default_factory() -> ProviderFactory:
    factory = ProviderFactory()
    factory.register("fake", lambda config, _: FakeProvider(config.fake_delay_seconds))
    factory.register("openai", _openai_like("openai", "https://api.openai.com/v1", None))
    factory.register("ollama", _openai_like("ollama", "http://localhost:11434/v1", None))
    factory.register("llamacpp", _openai_like("llamacpp", "http://localhost:8080/v1", "local"))
    factory.register("anthropic", _anthropic)
    return factory
