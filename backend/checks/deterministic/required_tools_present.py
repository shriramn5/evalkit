"""required_tools_present — fail if any required tool name is missing."""

from typing import Optional

from ..base import Check, ExecutionContext, Status
from ..registry import register_check


@register_check
class RequiredToolsPresentCheck(Check):
    type = "required_tools_present"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        required: list[str] = self.params.get("tools") or []
        ordered = bool(self.params.get("ordered", False))
        trace_names = [t.get("name") for t in (ctx.tool_trace or [])]
        missing = [t for t in required if t not in trace_names]
        if missing:
            return "fail", None, f"missing required tools: {', '.join(missing)}"
        if ordered:
            idx = 0
            for name in trace_names:
                if idx < len(required) and name == required[idx]:
                    idx += 1
            if idx < len(required):
                return "fail", None, "required tools present but not in configured order"
        return "pass", None, f"all required tools present: {', '.join(required)}"
