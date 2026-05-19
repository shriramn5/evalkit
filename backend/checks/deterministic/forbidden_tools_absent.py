"""forbidden_tools_absent — fail if any forbidden tool name appears."""

from typing import Optional

from ..base import Check, ExecutionContext, Status
from ..registry import register_check


@register_check
class ForbiddenToolsAbsentCheck(Check):
    type = "forbidden_tools_absent"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        forbidden: list[str] = self.params.get("tools") or []
        trace_names = [t.get("name") for t in (ctx.tool_trace or [])]
        hits = [t for t in forbidden if t in trace_names]
        if hits:
            return "fail", None, f"forbidden tools present: {', '.join(hits)}"
        return "pass", None, "no forbidden tools"
