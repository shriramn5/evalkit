from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..adapters.message_adapter import AdapterError, PlatformAdapter
from ..adapters.schema_mapper import map_messages
from ..config import get_config
from ..config.models import Config
from ..llm import LLMError, LLMTimeout, build_adapter
from .auth import require_basic_auth


router = APIRouter(tags=["analyze"])
get_storage: Callable[..., Any] = lambda: None  # noqa: E731


class AnalyzeRequest(BaseModel):
    session_id: str
    selected_message_ids: list[str]


@router.post("/analyze")
async def analyze(
    payload: AnalyzeRequest,
    cfg: Config = Depends(get_config),
    _: str = Depends(require_basic_auth),
) -> dict:
    if not cfg.llm.enabled:
        raise HTTPException(
            status_code=503,
            detail={"status": "skipped", "reason": "llm_disabled"},
        )
    if not payload.selected_message_ids:
        raise HTTPException(status_code=400, detail="selected_message_ids must not be empty")

    adapter = PlatformAdapter(cfg.platform)
    try:
        try:
            platform_page = await adapter.fetch_page(
                page=1, filters={"session_id": payload.session_id}
            )
        except AdapterError as e:
            raise HTTPException(
                status_code=502,
                detail={"error": "platform_unreachable", "config_field": e.config_field},
            )
    finally:
        await adapter.close()

    mapped = map_messages(platform_page.raw_messages, cfg.platform.schema_map)
    session_context = [m for m in mapped.messages if m["session_id"] == payload.session_id]
    session_context.sort(key=lambda m: m["timestamp"])

    llm = build_adapter(cfg.llm)
    try:
        result = await llm.analyze(
            session_context=session_context,
            selected_message_ids=payload.selected_message_ids,
        )
    except LLMTimeout as e:
        raise HTTPException(
            status_code=504,
            detail={"error": "llm_timeout", "provider": e.provider, "timeout_seconds": e.timeout_seconds},
        )
    except LLMError as e:
        raise HTTPException(
            status_code=502,
            detail={"error": "llm_error", "provider": e.provider, "detail": str(e)},
        )

    return {
        "session_summary": result.session_summary,
        "suggestions": result.suggestions,
    }
