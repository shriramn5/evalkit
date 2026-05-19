"""Extract an ordered tool-call trace from a raw platform row.

Driven entirely by ToolCallConfig. The result is a list of
``{order, name, input, output, status, started_at, ended_at}`` dicts,
ordered chronologically (by index in the source array) or explicitly via
the configured order_field.
"""

from typing import Any, Optional

from ..config.models import ToolCallConfig


def _lookup(raw: Any, path: str) -> Any:
    cur = raw
    for part in path.split("."):
        if isinstance(cur, list):
            try:
                idx = int(part)
            except ValueError:
                return None
            if 0 <= idx < len(cur):
                cur = cur[idx]
            else:
                return None
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def extract_tool_trace(raw: dict, cfg: Optional[ToolCallConfig]) -> list[dict]:
    if cfg is None:
        return []
    arr = _lookup(raw, cfg.path)
    if not isinstance(arr, list):
        return []

    items: list[dict] = []
    for item in arr:
        if not isinstance(item, dict):
            continue
        if cfg.filter_by is not None:
            if item.get(cfg.filter_by.field) != cfg.filter_by.equals:
                continue
        items.append(item)

    out: list[dict] = []
    for i, item in enumerate(items):
        out.append(
            {
                "order": item.get(cfg.order_field) if cfg.order == "explicit" else i + 1,
                "name": item.get(cfg.name_field),
                "input": item.get(cfg.input_field) if cfg.input_field else None,
                "output": item.get(cfg.output_field) if cfg.output_field else None,
                "status": item.get(cfg.status_field) if cfg.status_field else None,
                "started_at": item.get(cfg.started_at_field) if cfg.started_at_field else None,
                "ended_at": item.get(cfg.ended_at_field) if cfg.ended_at_field else None,
            }
        )
    if cfg.order == "explicit":
        out.sort(key=lambda d: (d.get("order") is None, d.get("order")))
    return out
