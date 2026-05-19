from dataclasses import asdict
from typing import Any, Callable, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from ..adapters.columns import extract_declared
from ..adapters.message_adapter import AdapterError, PlatformAdapter
from ..adapters.schema_mapper import map_messages
from ..adapters.tool_trace import extract_tool_trace
from ..checks.executor import run_checks
from ..config import get_config
from ..config.models import Config


router = APIRouter(tags=["sessions"])

get_storage: Callable[..., Any] = lambda: None  # noqa: E731


def _match_declared(row: dict, col_id: str, value: str) -> bool:
    return str(row.get("declared", {}).get(col_id, "")) == value


def _apply_client_side_filters(
    rows: list[dict],
    *,
    agent_name: Optional[str],
    user_id: Optional[str],
    q: Optional[str],
    declared_filters: dict[str, str],
) -> list[dict]:
    out = rows

    if agent_name:
        out = [
            r for r in out
            if r.get("agent_name") == agent_name
            or str(r.get("declared", {}).get("agent_name", "")) == agent_name
        ]
    if user_id:
        out = [
            r for r in out
            if r.get("user_id") == user_id
            or str(r.get("declared", {}).get("user_id", "")) == user_id
        ]
    if q:
        needle = q.lower()
        out = [
            r for r in out
            if needle in (r.get("user_input") or "").lower()
            or needle in str(r.get("agent_output") or "").lower()
        ]
    for col_id, val in declared_filters.items():
        out = [r for r in out if _match_declared(r, col_id, val)]
    return out


@router.get("/sessions")
async def list_sessions(
    request_page: int = Query(1, alias="page", ge=1),
    page_size: int = Query(25, ge=1, le=100),
    agent_name: Optional[str] = None,
    user_id: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    q: Optional[str] = None,
    cfg: Config = Depends(get_config),
) -> dict:
    adapter = PlatformAdapter(cfg.platform)
    try:
        try:
            platform_page = await adapter.fetch_page(page=request_page, page_size=page_size)
        except AdapterError as e:
            raise HTTPException(
                status_code=502,
                detail={
                    "error": "platform_unreachable",
                    "config_field": e.config_field,
                    "detail": str(e),
                },
            )
        if cfg.platform.enrichment:
            await adapter.enrich(platform_page.raw_messages, cfg.platform.enrichment)
    finally:
        await adapter.close()

    mapped = map_messages(platform_page.raw_messages, cfg.platform.schema_map)

    # Merge declared columns + tool trace per row.
    declared_by_id: dict[str, dict] = {}
    tool_trace_by_id: dict[str, list[dict]] = {}
    for raw in platform_page.raw_messages:
        mid = _simple_extract(raw, cfg.platform.schema_map.message_id)
        if mid is None:
            continue
        declared_by_id[str(mid)] = extract_declared(raw, cfg.platform.columns)
        tool_trace_by_id[str(mid)] = extract_tool_trace(raw, cfg.platform.tool_calls)

    rows: list[dict] = []
    for m in mapped.messages:
        mid = str(m["message_id"])
        m["declared"] = declared_by_id.get(mid, {})
        m["tool_trace"] = tool_trace_by_id.get(mid, [])
        rows.append(m)

    # 004: resolve feedback per row when feedback_mapping is configured.
    fm = cfg.platform.feedback_mapping
    if fm is not None:
        from ..adapters.feedback import resolve_feedback
        for r in rows:
            fb = resolve_feedback(r, fm)
            r["feedback"] = fb.to_dict() if fb is not None else None
    else:
        for r in rows:
            r["feedback"] = None

    # Auto-run deterministic checks for this page (LLM checks deferred).
    check_results_by_msg: dict[str, list[dict]] = {}
    if cfg.platform.checks:
        try:
            results = await run_checks(
                rows, cfg.platform.checks, get_storage(), include_llm=False
            )
            for r in results:
                check_results_by_msg.setdefault(r.message_id, []).append(
                    {
                        "check_id": r.check_id,
                        "status": r.status,
                        "score": r.score,
                        "rationale": r.rationale,
                    }
                )
        except Exception as e:  # noqa: BLE001
            from ..adapters.schema_mapper import MappingWarning
            mapped.warnings.append(MappingWarning("check_error", f"checks failed: {e}"))
    for r in rows:
        r["check_results"] = check_results_by_msg.get(str(r["message_id"]), [])

    filtered = _apply_client_side_filters(
        rows,
        agent_name=agent_name,
        user_id=user_id,
        q=q,
        declared_filters={},
    )
    if date_from:
        filtered = [
            r for r in filtered
            if (r.get("timestamp") or r.get("declared", {}).get("started_at") or "") >= date_from
        ]
    if date_to:
        filtered = [
            r for r in filtered
            if (r.get("timestamp") or r.get("declared", {}).get("started_at") or "") <= date_to
        ]

    total = platform_page.total_count if platform_page.total_count is not None else len(filtered)
    effective_page_size = platform_page.page_size or page_size
    total_pages = max(1, -(-total // effective_page_size)) if total else 1

    return {
        "messages": filtered,
        "columns": [
            {"id": c.id, "label": c.label, "type": c.type, "filter": c.filter}
            for c in cfg.platform.columns
        ],
        "pagination": {
            "page": request_page,
            "page_size": effective_page_size,
            "total_count": total,
            "total_pages": total_pages,
        },
        "warnings": [asdict(w) for w in mapped.warnings],
    }


def _simple_extract(raw: Any, path: Optional[str]) -> Any:
    if not path or not isinstance(raw, dict):
        return None
    cur: Any = raw
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


@router.get("/sessions/{session_id}")
async def get_session(session_id: str, cfg: Config = Depends(get_config)) -> dict:
    adapter = PlatformAdapter(cfg.platform)
    all_raw: list[dict] = []
    page = 1
    max_pages = 50
    collected_for_session: list[dict] = []
    try:
        try:
            while page <= max_pages:
                platform_page = await adapter.fetch_page(page=page)
                if not platform_page.raw_messages:
                    break
                all_raw.extend(platform_page.raw_messages)
                page_mapped = map_messages(platform_page.raw_messages, cfg.platform.schema_map)
                hits = [
                    m for m in page_mapped.messages
                    if str(m.get("session_id", "")) == session_id
                ]
                if hits:
                    collected_for_session.extend(hits)
                elif collected_for_session:
                    break
                page += 1
        except AdapterError as e:
            raise HTTPException(
                status_code=502,
                detail={
                    "error": "platform_unreachable",
                    "config_field": e.config_field,
                    "detail": str(e),
                },
            )
    finally:
        await adapter.close()

    mapped = map_messages(all_raw, cfg.platform.schema_map)
    messages = [m for m in mapped.messages if str(m.get("session_id", "")) == session_id]
    messages.sort(key=lambda m: m.get("timestamp") or "")

    declared_by_id: dict[str, dict] = {}
    tool_trace_by_id: dict[str, list[dict]] = {}
    for raw in all_raw:
        mid = _simple_extract(raw, cfg.platform.schema_map.message_id)
        if mid is None:
            continue
        declared_by_id[str(mid)] = extract_declared(raw, cfg.platform.columns)
        tool_trace_by_id[str(mid)] = extract_tool_trace(raw, cfg.platform.tool_calls)
    for m in messages:
        mid = str(m["message_id"])
        m["declared"] = declared_by_id.get(mid, {})
        m["tool_trace"] = tool_trace_by_id.get(mid, [])

    # 004: feedback resolution per row (mirrors list_sessions).
    fm = cfg.platform.feedback_mapping
    if fm is not None:
        from ..adapters.feedback import resolve_feedback
        for m in messages:
            fb = resolve_feedback(m, fm)
            m["feedback"] = fb.to_dict() if fb is not None else None
    else:
        for m in messages:
            m["feedback"] = None

    return {
        "session_id": session_id,
        "messages": messages,
        "warnings": [asdict(w) for w in mapped.warnings],
    }


@router.get("/attachments")
async def proxy_attachment(url: str, cfg: Config = Depends(get_config)) -> StreamingResponse:
    allow = cfg.platform.endpoints.attachments_allowlist
    if not any(url.startswith(prefix) for prefix in allow):
        raise HTTPException(status_code=403, detail="Attachment URL not in allow-list")
    adapter = PlatformAdapter(cfg.platform)
    try:
        resp = await adapter._client.get(url)
    except httpx.HTTPError as e:
        await adapter.close()
        raise HTTPException(status_code=502, detail=f"Attachment fetch failed: {e}")
    if resp.status_code >= 400:
        await adapter.close()
        raise HTTPException(status_code=resp.status_code, detail="Attachment fetch failed")

    async def stream():
        try:
            yield resp.content
        finally:
            await adapter.close()

    return StreamingResponse(
        stream(),
        media_type=resp.headers.get("content-type", "application/octet-stream"),
    )
