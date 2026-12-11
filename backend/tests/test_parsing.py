import pytest

from orchestrator.agents.parsing import (
    ReplyParseError,
    extract_json,
    parse_plan,
    parse_review,
)


def test_extract_json_ignores_prose_and_fences() -> None:
    text = 'Sure! Here it is:\n```json\n{"a": [1, 2]}\n```\nAnything else?'
    assert extract_json(text) == {"a": [1, 2]}


def test_extract_json_skips_braces_that_are_not_json() -> None:
    assert extract_json('use {curly} then {"ok": true}') == {"ok": True}


def test_brackets_in_prose_do_not_hide_the_real_answer() -> None:
    assert parse_review('See [1] and {"x": 1}. {"approved": true}').approved is True
    plan = parse_plan('I made [3] tickets: {"tickets": [{"title": "A"}]}', 8)
    assert [d.title for d in plan] == ["A"]


def test_extract_json_without_json_raises() -> None:
    with pytest.raises(ReplyParseError):
        extract_json("no structured data here")


def test_parse_plan_accepts_object_or_bare_list_and_caps_count() -> None:
    wrapped = '{"tickets": [{"title": "A", "description": "a"}, {"title": "B"}]}'
    bare = '[{"title": "A"}, {"title": "B"}, {"title": "C"}]'
    assert [d.title for d in parse_plan(wrapped, 8)] == ["A", "B"]
    assert [d.title for d in parse_plan(bare, 2)] == ["A", "B"]


def test_parse_plan_drops_untitled_items_and_rejects_empty_plans() -> None:
    assert [d.title for d in parse_plan('[{"title": " "}, {"title": "X"}, 3]', 8)] == ["X"]
    with pytest.raises(ReplyParseError):
        parse_plan('{"tickets": []}', 8)
    with pytest.raises(ReplyParseError):
        parse_plan('{"steps": "nope"}', 8)


@pytest.mark.parametrize(
    ("reply", "approved"),
    [
        ('{"approved": true, "feedback": "fine"}', True),
        ('{"approved": false}', False),
        ('{"approved": "yes"}', True),
        ('{"approved": "no"}', False),
    ],
)
def test_parse_review(reply: str, approved: bool) -> None:
    assert parse_review(reply).approved is approved


def test_parse_review_requires_approved_field() -> None:
    with pytest.raises(ReplyParseError):
        parse_review('{"feedback": "?"}')
