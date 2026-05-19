"""error_present — fail if any matched JSON path contains a substring/regex."""

import json
import re
from typing import Optional

from ..base import Check, ExecutionContext, Status, _get_path
from ..registry import register_check


def _serialize(val) -> str:
    if isinstance(val, str):
        return val
    try:
        return json.dumps(val, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(val)


@register_check
class ErrorPresentCheck(Check):
    type = "error_present"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        paths: list[str] = self.params.get("paths") or ["agent_output"]
        pattern: str = self.params.get("pattern") or '"error"'
        flags = re.IGNORECASE if self.params.get("ignore_case", True) else 0
        try:
            regex = re.compile(pattern, flags)
        except re.error:
            # Literal substring fallback.
            regex = None

        hits: list[str] = []
        for path in paths:
            val = _get_path(ctx.row, path)
            haystack = _serialize(val)
            found = False
            if regex is not None:
                if regex.search(haystack):
                    found = True
            elif pattern.lower() in haystack.lower():
                found = True
            if found:
                hits.append(path)

        if hits:
            return "fail", None, f'error pattern "{pattern}" matched at {", ".join(hits)}'
        return "pass", None, f'no matches for "{pattern}"'
