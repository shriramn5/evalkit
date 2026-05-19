"""Spec 005 Phase H — Generate Insights endpoint + prompt_suggestions CRUD.

`POST /api/insights/generate` synthesizes two sections in one LLM call:

  1. playbook_suggestion   — a candidate Eval Playbook entry (agent rationale + confidence).
  2. prompt_suggestion     — a candidate system-prompt diff (proposed only when
                             label='bad' OR any judge pillar score <= 2).

Pillar scores are drafted by `judge_v2` itself (see `last_side_effect.pillar_scores_draft`)
so reviewers don't need a second LLM call to fill the scorecard.

The response is a *draft*. Reviewer must explicitly accept each section. The
backend NEVER auto-applies a prompt suggestion to a live agent — that's a
manual export step.

If `llm.enabled=false` the endpoint returns 503.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Literal, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..config import get_config
from ..config.models import Config
from ..llm.base import LLMError, LLMTimeout
from .auth import require_basic_auth
from .datasets import AgentType, PillarScores


log = logging.getLogger(__name__)

router = APIRouter(tags=["insights"])
get_storage: Callable[..., Any] = lambda: None  # noqa: E731


Confidence = Literal["high", "medium", "low"]
SuggestionStatus = Literal["proposed", "accepted", "rejected", "archived"]


# ---- Generate Insights (LLM-backed) -------------------------------------


class InsightsRequest(BaseModel):
    """All the row context the UI already has — passed in directly so we
    don't need to refetch from the platform here."""
    message_id: str
    agent_name: Optional[str] = None
    agent_type: Optional[AgentType] = None
    label: Optional[str] = None
    case_type: Optional[str] = None
    user_input: str = ""
    agent_output: Any = None
    tool_trace: list[dict] = Field(default_factory=list)
    expected_response: str = ""
    remarks: str = ""
    judge_overall_rationale: str = ""
    judge_side_effect: Optional[dict] = None
    current_pillar_scores: Optional[PillarScores] = None


class PlaybookSuggestion(BaseModel):
    rationale: str = ""
    confidence: Confidence = "medium"


class PromptSuggestion(BaseModel):
    rationale: str = ""
    suggested_diff: str = ""
    confidence: Confidence = "medium"
    # When skipped (label!='bad' and no negative pillar scores), `applicable`
    # is false and the rest is empty.
    applicable: bool = False


class InsightsResponse(BaseModel):
    message_id: str
    agent_name: Optional[str]
    agent_type: Optional[str]
    playbook_suggestion: PlaybookSuggestion = Field(default_factory=PlaybookSuggestion)
    prompt_suggestion: PromptSuggestion = Field(default_factory=PromptSuggestion)


_INSIGHTS_PROMPT = """You are an evaluation reviewer's assistant for an AI \
agent. Given a single turn (user input + agent output + optional tool trace + \
optional reviewer notes), produce two structured artifacts.

Return ONLY a JSON object of this exact shape (no prose, no markdown fences):

{
  "playbook_suggestion": {
    "rationale": "<1-2 sentences of durable, agent-wide wisdom — what should \
this agent always/never do, derived from this turn>",
    "confidence": "high|medium|low"
  },
  "prompt_suggestion": {
    "applicable": <true|false>,
    "rationale": "<1-2 sentences explaining why a system-prompt change would \
help; empty if not applicable>",
    "suggested_diff": "<unified-diff-style snippet OR a short bulleted list \
of concrete prompt edits; empty if not applicable>",
    "confidence": "high|medium|low"
  }
}

Guidance:
- prompt_suggestion.applicable should be true ONLY when the reviewer label is \
'bad' OR the turn shows a clear systemic failure (not a one-off content \
mistake). Otherwise return applicable=false with empty strings.
- Confidence: 'high' = obvious from this single turn, 'medium' = plausible \
but would benefit from more samples, 'low' = speculative.
"""


def _build_user_payload(req: InsightsRequest) -> str:
    body = {
        "agent_name": req.agent_name,
        "agent_type": req.agent_type,
        "label": req.label,
        "case_type": req.case_type,
        "user_input": req.user_input,
        "agent_output": req.agent_output,
        "tool_trace_summary": [
            {"name": s.get("name"), "status": s.get("status")}
            for s in (req.tool_trace or [])[:30]
        ],
        "reviewer_expected_response": req.expected_response,
        "reviewer_remarks": req.remarks,
        "judge_overall_rationale": req.judge_overall_rationale,
        "judge_side_effect_summary": _summarise_judge(req.judge_side_effect),
    }
    return json.dumps(body, ensure_ascii=False)


def _summarise_judge(side: Optional[dict]) -> Optional[dict]:
    if not side:
        return None
    out: dict[str, Any] = {}
    for key in (
        "tool_response_interpretation",
        "trajectory_efficiency",
        "robustness",
        "rag_quality",
    ):
        v = side.get(key)
        if isinstance(v, dict):
            out[key] = {"status": v.get("status"), "score": v.get("score")}
    return out or None


def _extract_json(text: str) -> Optional[dict]:
    if not text:
        return None
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].lstrip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e < 0 or e < s:
        return None
    try:
        return json.loads(text[s : e + 1])
    except json.JSONDecodeError:
        return None


def _coerce_confidence(v: Any) -> Confidence:
    return v if v in ("high", "medium", "low") else "medium"


@router.post("/insights/generate")
async def generate_insights(
    body: InsightsRequest,
    cfg: Config = Depends(get_config),
    _: str = Depends(require_basic_auth),
) -> InsightsResponse:
    if not cfg.llm.enabled:
        raise HTTPException(status_code=503, detail={"error": "llm_disabled"})
    if cfg.llm.provider != "azure_anthropic":
        raise HTTPException(
            status_code=503,
            detail={"error": "unsupported_provider", "provider": cfg.llm.provider},
        )
    ll = cfg.llm.azure_anthropic
    if ll is None:
        raise HTTPException(status_code=503, detail={"error": "llm_not_configured"})

    payload = {
        "model": ll.model,
        "max_tokens": 1200,
        "system": _INSIGHTS_PROMPT,
        "messages": [{"role": "user", "content": _build_user_payload(body)}],
    }
    headers = {
        "x-api-key": ll.api_key,
        "anthropic-version": ll.anthropic_version,
        "content-type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=ll.timeout_seconds) as client:
            resp = await client.post(ll.endpoint, headers=headers, json=payload)
    except httpx.TimeoutException as e:
        raise HTTPException(
            status_code=504,
            detail={"error": "llm_timeout", "timeout_seconds": ll.timeout_seconds},
        ) from e
    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=502,
            detail={"error": "llm_transport", "detail": str(e)},
        ) from e

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail={"error": "llm_http", "status": resp.status_code, "body": resp.text[:200]},
        )

    try:
        data = resp.json()
        content = data.get("content", [{}])
        text = content[0].get("text", "") if content else ""
    except (ValueError, KeyError) as e:
        raise HTTPException(
            status_code=502, detail={"error": "llm_unparsable", "detail": str(e)}
        )

    parsed = _extract_json(text) or {}
    pb = parsed.get("playbook_suggestion") or {}
    ps = parsed.get("prompt_suggestion") or {}

    # Server-side enforcement: prompt suggestion is only applicable when the
    # reviewer label is 'bad' OR any current pillar score (from judge or
    # reviewer) is <=2. The judge is the source of truth for pillar scores.
    cps = body.current_pillar_scores
    has_bad_pillar = False
    if cps is not None:
        for v in (cps.effectiveness, cps.efficiency, cps.robustness, cps.safety):
            if isinstance(v, int) and v <= 2:
                has_bad_pillar = True
                break
    label_is_bad = (body.label or "").lower() == "bad"
    applicable = bool(ps.get("applicable")) and (label_is_bad or has_bad_pillar)

    return InsightsResponse(
        message_id=body.message_id,
        agent_name=body.agent_name,
        agent_type=body.agent_type,
        playbook_suggestion=PlaybookSuggestion(
            rationale=str(pb.get("rationale") or "")[:2000],
            confidence=_coerce_confidence(pb.get("confidence")),
        ),
        prompt_suggestion=PromptSuggestion(
            applicable=applicable,
            rationale=str(ps.get("rationale") or "")[:2000] if applicable else "",
            suggested_diff=str(ps.get("suggested_diff") or "")[:8000] if applicable else "",
            confidence=_coerce_confidence(ps.get("confidence")) if applicable else "medium",
        ),
    )


# ---- Prompt suggestions CRUD --------------------------------------------


class PromptSuggestionCreate(BaseModel):
    agent_name: str = Field(min_length=1)
    source_eval_entry_id: Optional[str] = None
    rationale: str = Field(min_length=1, max_length=2000)
    suggested_diff: str = Field(min_length=1, max_length=8000)
    confidence: Confidence = "medium"


class PromptSuggestionPatch(BaseModel):
    rationale: Optional[str] = Field(default=None, max_length=2000)
    suggested_diff: Optional[str] = Field(default=None, max_length=8000)
    confidence: Optional[Confidence] = None
    status: Optional[SuggestionStatus] = None


@router.get("/prompt-suggestions")
async def list_prompt_suggestions(
    agent_name: Optional[str] = Query(None),
    status: Optional[SuggestionStatus] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    entries, total = await storage.list_prompt_suggestions(
        agent_name=agent_name, status=status, limit=limit
    )
    return {"entries": entries, "total_count": total}


@router.post("/prompt-suggestions", status_code=201)
async def create_prompt_suggestion(
    body: PromptSuggestionCreate,
    reviewer_id: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    entry = body.model_dump()
    entry["created_by"] = reviewer_id
    return await storage.create_prompt_suggestion(entry)


@router.patch("/prompt-suggestions/{entry_id}")
async def patch_prompt_suggestion(
    entry_id: str,
    body: PromptSuggestionPatch,
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    patch = body.model_dump(exclude_none=True)
    if not patch:
        existing = await storage.get_prompt_suggestion(entry_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="entry not found")
        return existing
    updated = await storage.update_prompt_suggestion(entry_id, patch)
    if updated is None:
        raise HTTPException(status_code=404, detail="entry not found")
    return updated


