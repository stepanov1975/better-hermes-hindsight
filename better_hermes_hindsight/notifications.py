"""Conservative matching of trusted Hermes notification rows."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import datetime

from .plan_mailbox import MAX_NOTIFICATION_QUERY_CHARS

_NOTIFICATION_KINDS = (
    "internal_notification",
    "delegation_closeout",
    "process_complete",
    "async_delegation_complete",
)
_DISPLAY_TIMESTAMP_MAX_CHARS = 64
_MAX_TAIL_ROWS = 128
_DISPLAY_TIMESTAMP = re.compile(
    r"\[(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) "
    r"(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}) "
    r"(?P<time>[0-9]{2}:[0-9]{2}:[0-9]{2})"
    r"(?: [A-Za-z0-9_+/:\-]{1,32})?\] "
)


def notification_kind(row: Mapping[str, object]) -> str | None:
    """Read only host-owned metadata, never prompt text or API sidecars."""
    if "_compressed_summary" in row or "_compressed_summary_has_user_turn" in row:
        return None
    kind = row.get("display_kind")
    return kind if isinstance(kind, str) and kind in _NOTIFICATION_KINDS else None


def match_notification_row(current: str, messages: Sequence[object], index: int) -> str | None:
    if len(current) > MAX_NOTIFICATION_QUERY_CHARS:
        return None
    row = messages[index]
    if not isinstance(row, Mapping) or row.get("role") != "user":
        return None
    kind = notification_kind(row)
    if kind is None:
        return None
    # A notification within a tool loop or next to a human input may be mixed.
    first_index = max(0, len(messages) - _MAX_TAIL_ROWS)
    for previous_index in range(index - 1, first_index - 1, -1):
        previous = messages[previous_index]
        if not isinstance(previous, Mapping):
            return None
        role = previous.get("role")
        if role == "tool" or (role == "assistant" and previous.get("tool_calls")):
            return None
        if role != "user":
            break
        if notification_kind(previous) is None:
            return None
    else:
        # An adjacent user run that exceeds the inspection budget is ambiguous.
        if first_index:
            return None
    content = row.get("content")
    if not isinstance(content, str):
        return None
    if content == current:
        return kind
    # A single presentation wrapper can differ from the persistence override.
    # Neither the wrapper nor the body ever establishes provenance.
    extra = len(content) - len(current)
    if not 0 < extra <= _DISPLAY_TIMESTAMP_MAX_CHARS:
        return None
    match = _DISPLAY_TIMESTAMP.fullmatch(content[:extra])
    if match is None:
        return None
    try:
        datetime.fromisoformat(match["date"] + "T" + match["time"])
    except ValueError:
        return None
    return kind if content[extra:] == current else None


def completed_notification_kind(user: str, assistant: str, messages: object) -> str | None:
    """Inspect only a bounded suffix of Hermes's finalized transcript, without keeping it."""
    if not isinstance(messages, (list, tuple)) or len(messages) < 2:
        return None
    final = messages[-1]
    if (
        not isinstance(final, Mapping)
        or final.get("role") != "assistant"
        or final.get("tool_calls")
        or len(assistant) > MAX_NOTIFICATION_QUERY_CHARS
        or final.get("content") != assistant
    ):
        return None
    # Hermes passes the full message list, including any current-turn tool loop.
    # The first user row found must prove identity; never inherit an older kind.
    first_index = max(0, len(messages) - _MAX_TAIL_ROWS)
    for index in range(len(messages) - 2, first_index - 1, -1):
        row = messages[index]
        if not isinstance(row, Mapping):
            return None
        role = row.get("role")
        if role == "user":
            return match_notification_row(user, messages, index)
        # Do not cross a completed assistant reply to find an older notification.
        if role != "tool" and not (role == "assistant" and row.get("tool_calls")):
            return None
    return None
