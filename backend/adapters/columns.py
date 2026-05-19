"""Declared-column extractor for 002 dynamic columns.

The extractor reads a list of ColumnConfig entries and pulls values from each
raw platform row using dotted paths (same rules as schema_mapper). Missing
paths produce None — never raise. Callers are responsible for rendering None
as `—` in the UI.
"""

from typing import Any

from ..config.models import ColumnConfig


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


def extract_declared(raw: dict, columns: list[ColumnConfig]) -> dict[str, Any]:
    """Return a dict mapping column id → extracted value (or None)."""
    if not columns:
        return {}
    out: dict[str, Any] = {}
    for col in columns:
        out[col.id] = _lookup(raw, col.path)
    return out
