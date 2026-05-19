"""tool_count — fail if number of tool calls is out of [min, max]."""

from typing import Optional

from ..base import Check, ExecutionContext, Status
from ..registry import register_check


@register_check
class ToolCountCheck(Check):
    type = "tool_count"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        min_val = self.params.get("min")
        max_val = self.params.get("max")
        filter_name = self.params.get("name")
        trace = ctx.tool_trace or []
        if filter_name:
            trace = [t for t in trace if t.get("name") == filter_name]
        n = len(trace)
        if min_val is not None and n < int(min_val):
            return "fail", None, f"tool_count={n} < min={min_val}"
        if max_val is not None and n > int(max_val):
            return "fail", None, f"tool_count={n} > max={max_val}"
        return "pass", None, f"tool_count={n}"
