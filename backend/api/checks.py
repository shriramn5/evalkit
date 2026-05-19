"""POST /api/checks/run, /api/checks/judge + GET /api/checks/results routes."""

from typing import Any, Callable, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ..adapters.message_adapter import AdapterError, PlatformAdapter
from ..adapters.schema_mapper import map_messages
from ..adapters.tool_trace import extract_tool_trace
from ..checks.base import ExecutionContext, compute_config_hash
from ..checks.executor import run_checks
from ..checks.judge.judge_v2 import JudgeV2Check
from ..config import get_config
from ..config.models import Config
from ..llm.base import LLMError, LLMTimeout
from .auth import require_basic_auth


router = APIRouter(tags=["checks"])
get_storage: Callable[..., Any] = lambda: None  # noqa: E731


class ChecksRunRequest(BaseModel):
    message_ids: list[str]
    check_ids: Optional[list[str]] = None
    include_llm: bool = False
    force_refresh: bool = False


async def _fetch_rows_by_ids(
    cfg: Config, message_ids: list[str], max_pages: int = 10
) -> list[dict]:
    """Walk the platform messages API until we've found every requested id, or
    we hit max_pages. Attaches tool_trace to each returned row.
    """
    adapter = PlatformAdapter(cfg.platform)
    remaining = set(message_ids)
    rows: list[dict] = []
    raw_by_id: dict[str, dict] = {}
    page = 1
    try:
        while remaining and page <= max_pages:
            platform_page = await adapter.fetch_page(page=page)
            if not platform_page.raw_messages:
                break
            for raw in platform_page.raw_messages:
                rid = raw.get(cfg.platform.schema_map.message_id)
                if rid is not None and str(rid) in remaining:
                    raw_by_id[str(rid)] = raw
            mapped = map_messages(platform_page.raw_messages, cfg.platform.schema_map)
            for m in mapped.messages:
                if str(m["message_id"]) in remaining:
                    raw = raw_by_id.get(str(m["message_id"]))
                    if raw is not None:
                        m["tool_trace"] = extract_tool_trace(raw, cfg.platform.tool_calls)
                    rows.append(m)
                    remaining.discard(str(m["message_id"]))
            page += 1
    finally:
        await adapter.close()
    return rows


@router.post("/checks/run")
async def checks_run(
    body: ChecksRunRequest,
    cfg: Config = Depends(get_config),
    _: str = Depends(require_basic_auth),
) -> dict:
    if not body.message_ids:
        raise HTTPException(status_code=400, detail="message_ids must not be empty")
    storage = get_storage()
    configs = [
        c for c in cfg.platform.checks
        if body.check_ids is None or c.id in body.check_ids
    ]
    if not configs:
        return {"results": []}

    try:
        rows = await _fetch_rows_by_ids(cfg, body.message_ids)
    except AdapterError as e:
        raise HTTPException(
            status_code=502,
            detail={"error": "platform_unreachable", "config_field": e.config_field},
        )

    results = await run_checks(
        rows,
        configs,
        storage,
        include_llm=body.include_llm,
        force_refresh=body.force_refresh,
    )
    return {"results": [r.to_dict() for r in results]}


class JudgeRequest(BaseModel):
    message_ids: list[str]
    force_refresh: bool = False


@router.post("/checks/judge")
async def checks_judge(
    body: JudgeRequest,
    cfg: Config = Depends(get_config),
    _: str = Depends(require_basic_auth),
) -> dict:
    if not cfg.llm.enabled:
        raise HTTPException(
            status_code=503, detail={"error": "llm_disabled"}
        )
    if not body.message_ids:
        raise HTTPException(status_code=400, detail="message_ids must not be empty")
    storage = get_storage()

    try:
        rows = await _fetch_rows_by_ids(cfg, body.message_ids)
    except AdapterError as e:
        raise HTTPException(
            status_code=502,
            detail={"error": "platform_unreachable", "config_field": e.config_field},
        )

    check_id = "judge_v2"
    # Bump the params hash so post-refactor cache rows (which now carry
    # pillar_scores_draft) supersede pre-refactor cache rows on a different key.
    config_hash = compute_config_hash("judge_v2", {"schema_version": 3})
    results: list[dict] = []
    side_effects: list[dict] = []

    for row in rows:
        cached = (
            None if body.force_refresh
            else await storage.get_cached_check_result(
                str(row["message_id"]), check_id, config_hash
            )
        )
        if cached is not None:
            cached.pop("config_hash", None)
            cached_side = cached.pop("side_effect", None)
            results.append(cached)
            if cached_side is not None:
                side_effects.append(cached_side)
            continue

        check = JudgeV2Check(check_id, {})
        ctx = ExecutionContext(row=row, tool_trace=row.get("tool_trace") or [], recent_rows=[])
        try:
            result = await check.run(ctx)
        except LLMTimeout as e:
            raise HTTPException(
                status_code=504,
                detail={
                    "error": "llm_timeout",
                    "provider": e.provider,
                    "timeout_seconds": e.timeout_seconds,
                },
            )
        except LLMError as e:
            raise HTTPException(
                status_code=502,
                detail={"error": "judge_error", "provider": e.provider, "detail": str(e)},
            )

        await storage.upsert_check_result(
            {
                **result.to_dict(),
                "config_hash": config_hash,
                "side_effect": check.last_side_effect,
            }
        )
        results.append(result.to_dict())
        if check.last_side_effect is not None:
            side_effects.append(check.last_side_effect)

    return {"results": results, "side_effects": side_effects}


@router.get("/checks/results")
async def checks_results(
    message_ids: list[str] = Query(..., alias="message_ids"),
    check_ids: Optional[list[str]] = Query(None, alias="check_ids"),
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    rows = await storage.list_check_results(
        message_ids=message_ids,
        check_ids=check_ids,
    )
    # Strip config_hash from wire — UI doesn't need it.
    for r in rows:
        r.pop("config_hash", None)
    return {"results": rows}
