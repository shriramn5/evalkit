"""Eval Playbook helpers: format entries into a prompt section under a token budget.

We avoid taking a `tiktoken` dependency here. The cl100k_base encoder gives ~4
chars/token for English text, so a `chars / 4` estimate is well within the ±5%
the spec already accepted (FR-105). The function `count_tokens` is exposed
separately so tests can swap it out.
"""

from __future__ import annotations

from typing import Iterable


def count_tokens(text: str) -> int:
    """Rough token count: 1 token ≈ 4 chars (English). Conservative-leaning."""
    if not text:
        return 0
    # Round up so we never overspend.
    return (len(text) + 3) // 4


def format_entry(entry: dict) -> str:
    """One playbook entry → one bullet line."""
    confidence = entry.get("confidence", "medium")
    rationale = (entry.get("rationale") or "").strip().replace("\n", " ")
    return f"- ({confidence}) {rationale}\n"


def build_playbook_section(
    entries: Iterable[dict],
    *,
    max_tokens: int = 1500,
) -> str:
    """Render the prompt section for an agent's playbook.

    Caller is responsible for fetching entries pre-sorted by
    `(confidence DESC, created_at DESC)` (FR-105). This function only manages
    the token budget — entries are appended in caller order until the next one
    would exceed the budget.

    Returns "" when no entries fit (or the iterable is empty), so the caller
    can splice it into the prompt unconditionally.
    """
    header = "## Past reviewer wisdom for this agent\n\n"
    used = count_tokens(header)
    body_parts: list[str] = []
    fit_any = False

    for entry in entries:
        line = format_entry(entry)
        cost = count_tokens(line)
        if used + cost > max_tokens:
            break
        body_parts.append(line)
        used += cost
        fit_any = True

    if not fit_any:
        return ""
    return header + "".join(body_parts)
