"""Detect retrieval/RAG steps in a tool trace.

The judge's `rag_quality` dimension is null unless at least one tool name
in the trace matches one of the canonical retrieval verbs. Keeping this
in a pure module makes it trivially testable.
"""

from __future__ import annotations

import re
from typing import Iterable


_RAG_TOOL_NAME_PATTERN = re.compile(
    r"^(retrieve|search|rag|vector|index|knowledge|kb|lookup|query)",
    re.IGNORECASE,
)


def has_retrieval_step(tool_trace: Iterable[dict]) -> bool:
    for step in tool_trace or []:
        name = (step or {}).get("name") or ""
        if _RAG_TOOL_NAME_PATTERN.match(name):
            return True
    return False
