"""empty_reply — fail if the agent's response is effectively empty."""

from typing import Optional

from ..base import Check, ExecutionContext, Status
from ..registry import register_check


def _has_meaningful_text(val) -> bool:
    if val is None:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, list):
        for item in val:
            if _has_meaningful_text(item):
                return True
        return False
    if isinstance(val, dict):
        # Look into common fields used by agent-event shapes.
        for k in ("text", "message", "content"):
            if _has_meaningful_text(val.get(k)):
                return True
        # Also consider any nested dicts/lists.
        for v in val.values():
            if isinstance(v, (dict, list)) and _has_meaningful_text(v):
                return True
        return False
    return bool(str(val).strip())


@register_check
class EmptyReplyCheck(Check):
    type = "empty_reply"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        out = ctx.row.get("agent_output")
        if _has_meaningful_text(out):
            return "pass", None, "agent response is non-empty"
        return "fail", None, "agent response is empty or contained only progress events"
