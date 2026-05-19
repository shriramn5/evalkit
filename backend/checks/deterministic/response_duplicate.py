"""response_duplicate — fail if agent_output matches any of the last N rows."""

import json
import re
from typing import Optional

from ..base import Check, ExecutionContext, Status
from ..registry import register_check


def _canonical(val) -> str:
    if isinstance(val, str):
        return re.sub(r"\s+", " ", val).strip().lower()
    try:
        return json.dumps(val, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(val)


def _overlap(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    ta = set(a.split())
    tb = set(b.split())
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(len(ta), len(tb))


@register_check
class ResponseDuplicateCheck(Check):
    type = "response_duplicate"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        similarity = float(self.params.get("similarity", 0.85))
        cur = _canonical(ctx.row.get("agent_output"))
        for prev in ctx.recent_rows:
            prev_out = _canonical(prev.get("agent_output"))
            if not prev_out or not cur:
                continue
            sim = _overlap(cur, prev_out)
            if sim >= similarity:
                return "fail", None, (
                    f"similar to message {prev.get('message_id')!r} "
                    f"(overlap={sim:.2f})"
                )
        return "pass", None, "no duplicate within window"
