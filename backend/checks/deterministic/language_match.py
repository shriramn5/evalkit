"""language_match — heuristic: compare dominant Unicode script of user vs agent."""

import re
from typing import Optional

from ..base import Check, ExecutionContext, Status
from ..registry import register_check


_LATIN = re.compile(r"[A-Za-z]")
_CYRILLIC = re.compile(r"[Ѐ-ӿ]")
_CJK = re.compile(r"[　-鿿가-힯]")
_ARABIC = re.compile(r"[؀-ۿ]")


def _dominant_script(text: str) -> Optional[str]:
    if not text or not isinstance(text, str):
        return None
    counts = {
        "latin": len(_LATIN.findall(text)),
        "cyrillic": len(_CYRILLIC.findall(text)),
        "cjk": len(_CJK.findall(text)),
        "arabic": len(_ARABIC.findall(text)),
    }
    total = sum(counts.values())
    if total < 10:
        return None  # too little signal
    dominant = max(counts, key=counts.get)
    return dominant if counts[dominant] / total > 0.6 else None


def _agent_text(val) -> str:
    if isinstance(val, str):
        return val
    if isinstance(val, list):
        return " ".join(_agent_text(i) for i in val)
    if isinstance(val, dict):
        for k in ("text", "message", "content"):
            if k in val:
                return _agent_text(val[k])
        return " ".join(_agent_text(v) for v in val.values())
    return ""


@register_check
class LanguageMatchCheck(Check):
    type = "language_match"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        user = ctx.row.get("user_input") or ""
        agent_text = _agent_text(ctx.row.get("agent_output"))
        u = _dominant_script(user)
        a = _dominant_script(agent_text)
        if u is None or a is None:
            return "warn", None, f"inconclusive (user={u}, agent={a})"
        if u == a:
            return "pass", None, f"both {u}"
        return "fail", None, f"user={u} agent={a}"
