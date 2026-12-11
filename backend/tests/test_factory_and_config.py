from pathlib import Path

import httpx
import pytest

from orchestrator.config import Settings
from orchestrator.providers.factory import (
    ProviderConfig,
    UnknownProviderError,
    default_factory,
)
from orchestrator.providers.fake import FakeProvider
from orchestrator.providers.http import AnthropicProvider, OpenAICompatibleProvider


@pytest.fixture
async def http() -> httpx.AsyncClient:
    async with httpx.AsyncClient() as client:
        yield client


def test_default_factory_knows_every_backend() -> None:
    assert default_factory().kinds == ["anthropic", "fake", "llamacpp", "ollama", "openai"]


async def test_factory_builds_each_kind(http: httpx.AsyncClient) -> None:
    factory = default_factory()
    assert isinstance(factory.create(ProviderConfig("fake"), http), FakeProvider)
    ollama = factory.create(ProviderConfig("ollama", model="qwen2.5:3b"), http)
    assert isinstance(ollama, OpenAICompatibleProvider)
    assert ollama.label == "ollama:qwen2.5:3b"
    assert factory.create(ProviderConfig("llamacpp"), http).label == "llamacpp:local"
    anthropic = factory.create(ProviderConfig("anthropic", model="m", api_key="k"), http)
    assert isinstance(anthropic, AnthropicProvider)


async def test_factory_reports_missing_settings(http: httpx.AsyncClient) -> None:
    factory = default_factory()
    with pytest.raises(UnknownProviderError, match="expected one of"):
        factory.create(ProviderConfig("gpt-at-home"), http)
    with pytest.raises(ValueError, match="model"):
        factory.create(ProviderConfig("openai"), http)
    with pytest.raises(ValueError, match="API key"):
        factory.create(ProviderConfig("anthropic", model="m"), http)


def test_settings_from_env_reads_both_roles() -> None:
    env = {
        "ARCHITECT_PROVIDER": "Anthropic",
        "ARCHITECT_MODEL": "big",
        "ARCHITECT_API_KEY": "k",
        "WORKER_PROVIDER": "ollama",
        "WORKER_MODEL": "small",
        "WORKER_BASE_URL": "http://gpu-box:11434/v1",
        "WORKER_CONCURRENCY": "4",
        "FAKE_DELAY_SECONDS": "0.5",
        "FRONTEND_DIST": "web",
        "CORS_ORIGINS": "http://a, http://b",
    }
    settings = Settings.from_env(env)
    assert settings.architect == ProviderConfig("anthropic", "big", None, "k", 0.5)
    assert settings.worker.base_url == "http://gpu-box:11434/v1"
    assert settings.worker_concurrency == 4
    assert settings.frontend_dist == Path("web")
    assert settings.cors_origins == ("http://a", "http://b")


def test_settings_default_to_the_fake_provider() -> None:
    settings = Settings.from_env({})
    assert settings.architect.kind == settings.worker.kind == "fake"
