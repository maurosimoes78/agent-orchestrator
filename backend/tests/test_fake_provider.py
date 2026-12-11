import json

import pytest

from orchestrator.agents import prompts
from orchestrator.providers.base import ChatMessage, ProviderError
from orchestrator.providers.fake import FakeProvider


async def test_plan_splits_multi_sentence_tasks() -> None:
    reply = await FakeProvider().complete(
        prompts.plan_messages("Add login. Add logout; Write docs", 8)
    )
    titles = [t["title"] for t in json.loads(reply)["tickets"]]
    assert titles == ["Add login", "Add logout", "Write docs"]


async def test_plan_uses_template_for_single_sentence() -> None:
    reply = await FakeProvider().complete(prompts.plan_messages("Build a todo app", 8))
    tickets = json.loads(reply)["tickets"]
    assert len(tickets) == 4
    assert all("Build a todo app" in t["description"] for t in tickets)


async def test_work_and_review_are_deterministic_with_one_rework() -> None:
    provider = FakeProvider()
    title = next(t for t in ("a", "b", "c", "d", "e", "f") if FakeProvider.needs_rework(t))

    first = await provider.complete(prompts.work_messages(title, "d", None, None))
    verdict = json.loads(await provider.complete(prompts.review_messages(title, "d", first)))
    assert verdict["approved"] is False

    second = await provider.complete(prompts.work_messages(title, "d", verdict["feedback"], first))
    verdict = json.loads(await provider.complete(prompts.review_messages(title, "d", second)))
    assert verdict["approved"] is True
    assert second == await provider.complete(prompts.work_messages(title, "d", "again", first))


async def test_unknown_prompt_is_an_error() -> None:
    with pytest.raises(ProviderError):
        await FakeProvider().complete([ChatMessage("user", "hello")])
