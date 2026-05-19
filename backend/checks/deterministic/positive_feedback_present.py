"""positive_feedback_present — pass with info-level note when feedback is positive.

Counterpart to negative_feedback_present. Used to flag rows that are candidates
for the eval set as known-good examples.
"""

from typing import Optional

from ..base import Check, ExecutionContext, Status
from ..registry import register_check


@register_check
class PositiveFeedbackPresentCheck(Check):
    type = "positive_feedback_present"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        fb = (ctx.row or {}).get("feedback") or {}
        if fb.get("is_positive"):
            details = []
            if fb.get("rating") is not None:
                details.append(f"rating={fb['rating']}")
            if fb.get("thumbs"):
                details.append(f"thumbs={fb['thumbs']}")
            return "pass", None, f"positive feedback: {', '.join(details) or 'unspecified'}"
        return "pass", None, "no positive feedback signal"
