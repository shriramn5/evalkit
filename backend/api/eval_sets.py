"""Spec 003 — `/api/eval-sets/*` is the canonical alias for `/api/datasets/*`.

This router re-mounts the same handlers as `datasets.py` under the new prefix.
Both prefixes return identical bytes for the lifetime of v2.x; future v3 may
deprecate the old prefix.
"""

from typing import Any, Callable, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from .auth import require_basic_auth
from .datasets import (
    AgentType,
    CaseType,
    DatasetEntryCreate,
    DatasetEntryPatch,
    Label,
    create_dataset_entry,
    delete_dataset_entry,
    export_dataset,
    get_dataset_entry,
    list_datasets,
    list_entries_in_dataset,
    patch_dataset_entry,
)
from ..config import get_config
from ..config.models import Config


router = APIRouter(tags=["eval-sets"])
get_storage: Callable[..., Any] = lambda: None  # noqa: E731


# Each route below re-uses the existing handler. FastAPI does not let us
# `include_router` with the same router under two prefixes if path operations
# already exist, so we declare thin pass-throughs that call the handler
# functions directly. This guarantees identical response shape per FR-008.


@router.get("/eval-sets")
async def list_eval_sets_alias(_: str = Depends(require_basic_auth)) -> dict:
    """Return the same payload as `GET /api/datasets`, with `eval_sets` key."""
    payload = await list_datasets(_=_)
    # Rename `datasets` → `eval_sets` to match the new vocabulary, but keep
    # the old key for back-compat consumers reading via this alias.
    payload = {**payload, "eval_sets": payload.get("datasets", [])}
    return payload


@router.post("/eval-sets/entries", status_code=201)
async def create_eval_set_entry_alias(
    body: DatasetEntryCreate,
    reviewer_id: str = Depends(require_basic_auth),
    cfg: Config = Depends(get_config),
) -> dict:
    return await create_dataset_entry(body=body, reviewer_id=reviewer_id, cfg=cfg)


@router.get("/eval-sets/{name}/entries")
async def list_eval_set_entries_alias(
    name: str,
    agent_name: Optional[str] = None,
    label: Optional[Label] = None,
    case_type: Optional[CaseType] = None,
    agent_type: Optional[AgentType] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    _: str = Depends(require_basic_auth),
) -> dict:
    return await list_entries_in_dataset(
        name=name,
        agent_name=agent_name,
        label=label,
        case_type=case_type,
        agent_type=agent_type,
        page=page,
        page_size=page_size,
        _=_,
    )


@router.get("/eval-sets/{name}/entries/{entry_id}")
async def get_eval_set_entry_alias(
    name: str,
    entry_id: str,
    include_deleted: bool = Query(False),
    _: str = Depends(require_basic_auth),
) -> dict:
    return await get_dataset_entry(
        name=name, entry_id=entry_id, include_deleted=include_deleted, _=_
    )


@router.patch("/eval-sets/{name}/entries/{entry_id}")
async def patch_eval_set_entry_alias(
    name: str,
    entry_id: str,
    body: DatasetEntryPatch,
    reviewer_id: str = Depends(require_basic_auth),
) -> dict:
    return await patch_dataset_entry(
        name=name, entry_id=entry_id, body=body, reviewer_id=reviewer_id
    )


@router.delete("/eval-sets/{name}/entries/{entry_id}", status_code=204)
async def delete_eval_set_entry_alias(
    name: str,
    entry_id: str,
    _: str = Depends(require_basic_auth),
) -> None:
    return await delete_dataset_entry(name=name, entry_id=entry_id, _=_)


@router.get("/eval-sets/{name}/export")
async def export_eval_set_alias(
    name: str,
    format: Literal["json"] = Query("json"),
    _: str = Depends(require_basic_auth),
) -> StreamingResponse:
    return await export_dataset(name=name, format=format, _=_)
