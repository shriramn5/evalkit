"""Run a batch of checks over a batch of rows, with caching.

Callers give us:
  - the list of normalized rows (already includes declared + tool_trace),
  - the list of CheckConfig entries from the YAML,
  - a storage adapter (for cache reads + writes).

We return a list of CheckResult dicts. Cache key: (message_id, check_id,
config_hash). Any result already in the cache is returned as-is; misses are
computed, cached, and returned.
"""

from __future__ import annotations

from typing import Any

from ..config.models import CheckConfig
from .base import CheckResult, ExecutionContext, compute_config_hash
from .registry import get_check_class


async def run_checks(
    rows: list[dict],
    check_configs: list[CheckConfig],
    storage: Any,
    *,
    include_llm: bool = False,
    force_refresh: bool = False,
) -> list[CheckResult]:
    """Run each applicable check over each row, caching results.

    `include_llm=False` skips checks with cost='llm' (the default for the
    passive status strip). `force_refresh=True` ignores the cache.
    """
    results: list[CheckResult] = []
    # Group rows by session for response_duplicate context.
    recent_by_session: dict[str, list[dict]] = {}

    for row in rows:
        sess = str(row.get("session_id") or row.get("message_id"))
        recent = recent_by_session.setdefault(sess, [])
        for cfg in check_configs:
            check_cls = get_check_class(cfg.type)
            if check_cls.cost == "llm" and not include_llm:
                continue
            check = check_cls(cfg.id, cfg.params)
            if not check.applies_to(row, cfg.applies_to):
                continue
            config_hash = compute_config_hash(cfg.type, cfg.params)
            cached = None
            if not force_refresh:
                cached = await storage.get_cached_check_result(
                    str(row["message_id"]), cfg.id, config_hash
                )
            if cached is not None:
                results.append(
                    CheckResult(
                        message_id=cached["message_id"],
                        check_id=cached["check_id"],
                        status=cached["status"],
                        score=cached["score"],
                        rationale=cached["rationale"],
                        duration_ms=cached["duration_ms"],
                        produced_at=cached["produced_at"],
                    )
                )
                continue
            ctx = ExecutionContext(
                row=row,
                tool_trace=row.get("tool_trace") or [],
                recent_rows=list(recent),
            )
            result = await check.run(ctx)
            await storage.upsert_check_result(
                {**result.to_dict(), "config_hash": config_hash}
            )
            results.append(result)
        # Keep a rolling window of recent rows in this session (cap 5).
        recent.append(row)
        if len(recent) > 5:
            recent.pop(0)

    return results
