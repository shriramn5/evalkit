"""Spec 004 Phase F — Eval Playbook routes.

CRUD on per-agent playbook entries, plus a `preview` endpoint for inspecting
the prompt-injection logic.
"""

from typing import Any, Callable, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..playbook import build_playbook_section, count_tokens
from .auth import require_basic_auth


router = APIRouter(tags=["eval-playbook"])
get_storage: Callable[..., Any] = lambda: None  # noqa: E731


Confidence = Literal["high", "medium", "low"]


class PlaybookEntryCreate(BaseModel):
    agent_name: str = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=2000)
    source_eval_entry_id: Optional[str] = None
    confidence: Confidence = "medium"
    model_version_observed: Optional[str] = None


class PlaybookEntryPatch(BaseModel):
    rationale: Optional[str] = Field(default=None, max_length=2000)
    confidence: Optional[Confidence] = None
    model_version_observed: Optional[str] = None


@router.get("/agents")
async def list_agents_summary(_: str = Depends(require_basic_auth)) -> dict:
    """Return one row per agent that has any playbook entry OR any prompt
    suggestion. Powers the agent-chip pickers on the Playbook + Agents pages."""
    storage = get_storage()
    return {"agents": await storage.summarize_agents()}


@router.get("/eval-playbook/entries")
async def list_playbook_entries(
    agent_name: str = Query(..., min_length=1),
    include_archived: bool = Query(False),
    limit: int = Query(100, ge=1, le=500),
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    entries, total = await storage.list_playbook_entries(
        agent_name=agent_name,
        include_archived=include_archived,
        limit=limit,
    )
    return {"agent_name": agent_name, "entries": entries, "total_count": total}


@router.post("/eval-playbook/entries", status_code=201)
async def create_playbook_entry(
    body: PlaybookEntryCreate,
    reviewer_id: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    entry = body.model_dump()
    entry["created_by"] = reviewer_id
    return await storage.create_playbook_entry(entry)


@router.patch("/eval-playbook/entries/{entry_id}")
async def patch_playbook_entry(
    entry_id: str,
    body: PlaybookEntryPatch,
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    patch = body.model_dump(exclude_none=True)
    if not patch:
        existing = await storage.get_playbook_entry(entry_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="entry not found")
        return existing
    updated = await storage.update_playbook_entry(entry_id, patch)
    if updated is None:
        raise HTTPException(status_code=404, detail="entry not found")
    return updated


@router.delete("/eval-playbook/entries/{entry_id}", status_code=204)
async def archive_playbook_entry(
    entry_id: str,
    _: str = Depends(require_basic_auth),
) -> None:
    storage = get_storage()
    ok = await storage.archive_playbook_entry(entry_id)
    if not ok:
        raise HTTPException(status_code=404, detail="entry not found")


@router.get("/eval-playbook/preview")
async def preview_playbook_section(
    agent_name: str = Query(..., min_length=1),
    max_tokens: int = Query(1500, ge=100, le=8000),
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    entries, total = await storage.list_playbook_entries(
        agent_name=agent_name, include_archived=False, limit=500
    )
    section = build_playbook_section(entries, max_tokens=max_tokens)
    used = count_tokens(section)
    # Count how many entries fit by walking again (cheap; bounded at 500).
    included = 0
    if section:
        # Each line starts with "- (" — count those.
        included = section.count("\n- (")
        if section.startswith("- ("):
            included += 1
    return {
        "agent_name": agent_name,
        "section_text": section,
        "tokens_used": used,
        "tokens_budget": max_tokens,
        "entries_included": included,
        "entries_skipped": max(0, total - included),
    }
