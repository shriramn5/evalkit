"""negative_feedback_present — warn if user feedback resolves to negative.

Reads `row["feedback"]` which is populated by sessions.py when
`platform.feedback_mapping` is configured. When feedback_mapping is absent,
the row's feedback is None and this check returns `pass` (skipped).

Status conventions:
  pass = no negative feedback (good or absent)
  warn = negative feedback present (this row deserves attention)
"""

from typing import Optional

from ..base import Check, ExecutionContext, Status
from ..registry import register_check


@register_check
class NegativeFeedbackPresentCheck(Check):
    type = "negative_feedback_present"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        fb = (ctx.row or {}).get("feedback") or {}
        if fb.get("is_negative"):
            details = []
            if fb.get("rating") is not None:
                details.append(f"rating={fb['rating']}")
            if fb.get("thumbs"):
                details.append(f"thumbs={fb['thumbs']}")
            if fb.get("comment"):
                snippet = (fb["comment"] or "")[:80]
                details.append(f"comment={snippet!r}")
            return "warn", None, f"negative feedback: {', '.join(details) or 'unspecified'}"
        return "pass", None, "no negative feedback"
