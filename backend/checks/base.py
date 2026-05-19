"""Check ABC + dataclasses.

A Check evaluates a single normalized row and produces a CheckResult. Checks
are configured by id (operator-chosen slug) + type (registry key). Execution
context carries the row, parsed tool trace (may be empty), and an in-memory
rolling buffer of recent rows — useful for checks like response_duplicate.
"""

from __future__ import annotations

import hashlib
import json
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any, Literal, Optional

Status = Literal["pass", "fail", "warn"]


class CheckError(RuntimeError):
    """Raised by a check implementation when its logic genuinely cannot run."""


@dataclass
class CheckResult:
    message_id: str
    check_id: str
    status: Status
    score: Optional[int]
    rationale: str
    duration_ms: int
    produced_at: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ExecutionContext:
    row: dict
    tool_trace: list[dict]
    recent_rows: list[dict]  # last N rows in this session (for duplicate detection)


def compute_config_hash(check_type: str, params: dict) -> str:
    payload = json.dumps({"type": check_type, "params": params or {}}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class Check(ABC):
    """Base class. Subclasses are registered via @register_check."""

    type: str = ""
    cost: Literal["free", "llm"] = "free"

    def __init__(self, check_id: str, params: dict) -> None:
        self.check_id = check_id
        self.params = params or {}

    def applies_to(self, row: dict, allowed: Optional[list[str]]) -> bool:
        if not allowed:
            return True
        agent = row.get("agent_name") or row.get("declared", {}).get("agent_name")
        return agent in allowed

    async def run(self, ctx: ExecutionContext) -> CheckResult:
        start = time.perf_counter()
        try:
            status, score, rationale = await self._evaluate(ctx)
        except CheckError as e:
            status, score, rationale = "warn", None, f"check_error: {e}"
        except Exception as e:  # noqa: BLE001
            status, score, rationale = "warn", None, f"uncaught: {type(e).__name__}: {e}"
        duration_ms = int((time.perf_counter() - start) * 1000)
        return CheckResult(
            message_id=str(ctx.row.get("message_id")),
            check_id=self.check_id,
            status=status,
            score=score,
            rationale=rationale,
            duration_ms=duration_ms,
            produced_at=_now_iso(),
        )

    @abstractmethod
    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        """Return (status, score, rationale). Raise CheckError if the check cannot run."""


def _now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_path(obj: Any, path: str) -> Any:
    cur = obj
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
