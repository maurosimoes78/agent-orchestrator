"""Lenient parsing of model replies into typed values."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


class ReplyParseError(ValueError):
    """The model's reply could not be understood."""


@dataclass(frozen=True)
class TicketDraft:
    title: str
    description: str


@dataclass(frozen=True)
class ReviewVerdict:
    approved: bool
    feedback: str


def extract_json(text: str, accept: Callable[[Any], bool] = lambda _: True) -> Any:
    """Decode the first JSON object or array in ``text`` that ``accept`` approves.

    Models often wrap JSON in prose or Markdown fences, and the prose itself may
    contain brackets ("see [1]"); anything that is not the expected value is skipped.
    """
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char in "{[":
            try:
                value, _ = decoder.raw_decode(text, index)
            except json.JSONDecodeError:
                continue
            if accept(value):
                return value
    raise ReplyParseError(f"no suitable JSON found in reply: {text[:200]!r}")


def _looks_like_plan(value: Any) -> bool:
    if isinstance(value, dict):
        return "tickets" in value
    return isinstance(value, list) and any(isinstance(item, dict) for item in value)


def _looks_like_review(value: Any) -> bool:
    return isinstance(value, dict) and "approved" in value


def parse_plan(text: str, max_tickets: int) -> list[TicketDraft]:
    value = extract_json(text, _looks_like_plan)
    items = value.get("tickets") if isinstance(value, dict) else value
    if not isinstance(items, list):
        raise ReplyParseError("plan must contain a list of tickets")
    drafts = [
        TicketDraft(str(item["title"]).strip(), str(item.get("description", "")).strip())
        for item in items
        if isinstance(item, dict) and str(item.get("title", "")).strip()
    ]
    if not drafts:
        raise ReplyParseError("plan contains no usable tickets")
    return drafts[:max_tickets]


def parse_review(text: str) -> ReviewVerdict:
    value = extract_json(text, _looks_like_review)
    approved = value["approved"]
    if isinstance(approved, str):
        approved = approved.strip().lower() in {"true", "yes", "approved"}
    return ReviewVerdict(bool(approved), str(value.get("feedback", "")).strip())
