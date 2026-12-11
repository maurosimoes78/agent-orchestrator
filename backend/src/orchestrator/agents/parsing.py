"""Lenient parsing of model replies into typed values."""

from __future__ import annotations

import json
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


def extract_json(text: str) -> Any:
    """Decode the first JSON object or array found in ``text``.

    Models often wrap JSON in prose or Markdown fences; everything around the
    first decodable value is ignored.
    """
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char in "{[":
            try:
                value, _ = decoder.raw_decode(text, index)
                return value
            except json.JSONDecodeError:
                continue
    raise ReplyParseError(f"no JSON found in reply: {text[:200]!r}")


def parse_plan(text: str, max_tickets: int) -> list[TicketDraft]:
    value = extract_json(text)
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
    value = extract_json(text)
    if not isinstance(value, dict) or "approved" not in value:
        raise ReplyParseError("review must be an object with an 'approved' field")
    approved = value["approved"]
    if isinstance(approved, str):
        approved = approved.strip().lower() in {"true", "yes", "approved"}
    return ReviewVerdict(bool(approved), str(value.get("feedback", "")).strip())
