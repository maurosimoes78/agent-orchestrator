import json

import httpx
import pytest

from orchestrator.providers.base import ChatMessage, ProviderError
from orchestrator.providers.http import AnthropicProvider, OpenAICompatibleProvider

MESSAGES = [ChatMessage("system", "be brief"), ChatMessage("user", "hi")]


def client_returning(status: int, payload: object, seen: list[httpx.Request]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json=payload)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_openai_compatible_request_and_reply() -> None:
    seen: list[httpx.Request] = []
    payload = {"choices": [{"message": {"content": "hello"}}]}
    async with client_returning(200, payload, seen) as client:
        provider = OpenAICompatibleProvider(
            client, "http://llm.local/v1/", "small", api_key="k", kind="ollama"
        )
        assert await provider.complete(MESSAGES) == "hello"

    request = seen[0]
    body = json.loads(request.content)
    assert str(request.url) == "http://llm.local/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer k"
    assert body["model"] == "small"
    assert body["messages"][0] == {"role": "system", "content": "be brief"}
    assert provider.label == "ollama:small"


async def test_openai_compatible_without_key_sends_no_auth_header() -> None:
    seen: list[httpx.Request] = []
    payload = {"choices": [{"message": {"content": "x"}}]}
    async with client_returning(200, payload, seen) as client:
        await OpenAICompatibleProvider(client, "http://l/v1", "m").complete(MESSAGES)
    assert "authorization" not in seen[0].headers


async def test_anthropic_moves_system_prompt_out_of_messages() -> None:
    seen: list[httpx.Request] = []
    payload = {"content": [{"type": "text", "text": "hel"}, {"type": "text", "text": "lo"}]}
    async with client_returning(200, payload, seen) as client:
        provider = AnthropicProvider(client, "https://api.example/v1", "big", api_key="secret")
        assert await provider.complete(MESSAGES) == "hello"

    request = seen[0]
    body = json.loads(request.content)
    assert str(request.url) == "https://api.example/v1/messages"
    assert request.headers["x-api-key"] == "secret"
    assert request.headers["anthropic-version"] == AnthropicProvider.API_VERSION
    assert body["system"] == "be brief"
    assert body["messages"] == [{"role": "user", "content": "hi"}]


async def test_http_error_becomes_provider_error() -> None:
    async with client_returning(500, {"error": "down"}, []) as client:
        with pytest.raises(ProviderError, match="500"):
            await OpenAICompatibleProvider(client, "http://l/v1", "m").complete(MESSAGES)


async def test_malformed_reply_becomes_provider_error() -> None:
    async with client_returning(200, {"unexpected": True}, []) as client:
        with pytest.raises(ProviderError, match="unexpected response"):
            await OpenAICompatibleProvider(client, "http://l/v1", "m").complete(MESSAGES)


async def test_network_failure_becomes_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ProviderError, match="request failed"):
            await OpenAICompatibleProvider(client, "http://l/v1", "m").complete(MESSAGES)
