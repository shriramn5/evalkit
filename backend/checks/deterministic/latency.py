"""latency — fail if end - start exceeds threshold_seconds."""

from datetime import datetime
from typing import Optional

from ..base import Check, ExecutionContext, Status, _get_path
from ..registry import register_check


def _parse(ts) -> Optional[datetime]:
    if ts is None or not isinstance(ts, str):
        return None
    normalised = ts.replace("Z", "+00:00")
    # Accept "2026-05-11 22:05:48" or ISO8601
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(normalised, fmt)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(normalised)
    except ValueError:
        return None


@register_check
class LatencyCheck(Check):
    type = "latency"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        threshold = int(self.params.get("threshold_seconds", 30))
        start_path = self.params.get("start", "timestamp")
        end_path = self.params.get("end", "declared.ended_at")

        start_raw = _get_path(ctx.row, start_path)
        end_raw = _get_path(ctx.row, end_path)
        start = _parse(start_raw)
        end = _parse(end_raw)
        if start is None or end is None:
            return "warn", None, f"missing timestamps (start={start_raw!r}, end={end_raw!r})"

        elapsed = (end - start).total_seconds()
        if elapsed > threshold:
            return "fail", None, f"latency={elapsed:.1f}s exceeds threshold={threshold}s"
        return "pass", None, f"latency={elapsed:.1f}s"
