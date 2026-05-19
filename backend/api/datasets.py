"""002 datasets — local SQLite-backed dataset entries with JSON export.

SQLite is the source of truth. When `dataset_export.enabled` is true (default)
each new entry is also appended to `<directory>/<dataset_name>.jsonl` so
reviewers have a portable artifact they can commit, ship to Studio, or back up
without exporting from the database.
"""

import json
import logging
import re
from pathlib import Path
from typing import Any, Callable, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from ..config import get_config
from ..config.models import Config
from .auth import require_basic_auth


log = logging.getLogger(__name__)
_SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


router = APIRouter(tags=["datasets"])
get_storage: Callable[..., Any] = lambda: None  # noqa: E731


Label = Literal["good", "bad", "needs_improvement", "edge_case"]
CaseType = Literal["typical", "edge", "adversarial", "nsfw"]
TrajectoryStatus = Literal["required", "forbidden", "optional", "not_necessary"]
AgentType = Literal[
    "text",
    "rag",
    "multimodal_image",
    "multimodal_3d",
    "multimodal_audio",
    "tool_using",
]


class PillarScores(BaseModel):
    """Spec 005: Google Agent Quality four-pillar scorecard.

    Each pillar is 1..5 or null when not assessed. Reviewer is the source of
    truth; LLM judge pre-fills via the Generate Insights endpoint but never
    overwrites a non-null reviewer score.
    """

    effectiveness: Optional[int] = None
    efficiency: Optional[int] = None
    robustness: Optional[int] = None
    safety: Optional[int] = None
    notes: str = ""


class CapturedSnapshot(BaseModel):
    user_input: str
    agent_output: Any
    tool_trace: list[dict] = Field(default_factory=list)
    declared: dict = Field(default_factory=dict)


class ExpectedTools(BaseModel):
    """Legacy 002 shape. Still accepted on POST; converted to expected_trajectory."""
    required: list[str] = Field(default_factory=list)
    forbidden: list[str] = Field(default_factory=list)
    arg_constraints: list[dict] = Field(default_factory=list)
    ordered: bool = False


class ExpectedTrajectoryStep(BaseModel):
    name: str
    status: TrajectoryStatus = "required"
    order: int
    args_constraint: Optional[str] = None


class ReviewerInput(BaseModel):
    expected_response: str = ""
    expected_tools: ExpectedTools = Field(default_factory=ExpectedTools)
    expected_trajectory: list[ExpectedTrajectoryStep] = Field(default_factory=list)
    label: Optional[Label] = None
    remarks: str = ""

    @model_validator(mode="after")
    def convert_legacy_tools(self) -> "ReviewerInput":
        # If trajectory is empty AND legacy required/forbidden has content, convert.
        # Required first in submission order, then forbidden, all args_constraint=null.
        if self.expected_trajectory:
            return self
        legacy = self.expected_tools
        if not (legacy.required or legacy.forbidden):
            return self
        steps: list[ExpectedTrajectoryStep] = []
        order = 1
        for name in legacy.required:
            steps.append(ExpectedTrajectoryStep(name=name, status="required", order=order))
            order += 1
        for name in legacy.forbidden:
            steps.append(ExpectedTrajectoryStep(name=name, status="forbidden", order=order))
            order += 1
        self.expected_trajectory = steps
        return self


class DatasetEntryCreate(BaseModel):
    message_id: str
    session_id: Optional[str] = None
    agent_name: Optional[str] = None
    output_type: Optional[str] = None
    case_type: CaseType = "typical"
    # 005: optional reviewer override of the agent type. When None we resolve
    # against `platform.agent_types` at read time.
    agent_type: Optional[AgentType] = None
    captured: CapturedSnapshot
    reviewer: ReviewerInput = Field(default_factory=ReviewerInput)
    llm_suggestion: Optional[dict] = None
    check_snapshot: list[dict] = Field(default_factory=list)
    dataset_names: list[str] = Field(default_factory=list)
    # 005: four-pillar scorecard. Reviewer is source of truth.
    pillar_scores: PillarScores = Field(default_factory=PillarScores)
    # 004 Phase F: optional playbook capture flag + confidence override.
    playbook_capture: bool = False
    playbook_confidence: Optional[Literal["high", "medium", "low"]] = None


class DatasetEntryPatch(BaseModel):
    """Subset of fields modifiable via PATCH. Immutable: id, message_id, created_at, reviewer_id."""
    case_type: Optional[CaseType] = None
    agent_type: Optional[AgentType] = None
    session_id: Optional[str] = None
    agent_name: Optional[str] = None
    output_type: Optional[str] = None
    captured: Optional[CapturedSnapshot] = None
    reviewer: Optional[ReviewerInput] = None
    llm_suggestion: Optional[dict] = None
    check_snapshot: Optional[list[dict]] = None
    dataset_names: Optional[list[str]] = None
    pillar_scores: Optional[PillarScores] = None


def _append_jsonl_sidecar(saved: dict, cfg: Config) -> None:
    if not cfg.dataset_export.enabled:
        return
    names = saved.get("dataset_names") or []
    if not names:
        return
    base = Path(cfg.dataset_export.directory)
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as e:  # filesystem permissions, full disk, etc.
        log.warning("dataset sidecar dir unavailable (%s): %s", base, e)
        return
    line = json.dumps(saved, separators=(",", ":")) + "\n"
    for name in names:
        if not isinstance(name, str) or not _SAFE_NAME.match(name):
            log.warning("skipping sidecar for unsafe dataset name: %r", name)
            continue
        path = base / f"{name}.jsonl"
        try:
            with path.open("a", encoding="utf-8") as f:
                f.write(line)
        except OSError as e:
            # Sidecar failure must never block the API; SQLite already has the row.
            log.warning("failed to append sidecar %s: %s", path, e)


@router.post("/datasets/entries", status_code=201)
async def create_dataset_entry(
    body: DatasetEntryCreate,
    reviewer_id: str = Depends(require_basic_auth),
    cfg: Config = Depends(get_config),
) -> dict:
    storage = get_storage()
    entry = body.model_dump()
    entry["reviewer_id"] = reviewer_id
    # 005: resolve agent_type if reviewer didn't override.
    if not entry.get("agent_type"):
        entry["agent_type"] = cfg.platform.agent_types.lookup(entry.get("agent_name"))
    # Strip the capture flags from the persisted document — they're transport-only.
    capture = entry.pop("playbook_capture", False)
    capture_confidence = entry.pop("playbook_confidence", None)
    saved = await storage.create_dataset_entry(entry)
    _append_jsonl_sidecar(saved, cfg)

    # 004 Phase F: optionally capture this entry into the per-agent Eval Playbook.
    playbook_entry_id = None
    if capture and saved.get("agent_name"):
        rationale = ""
        ll = saved.get("llm_suggestion") or {}
        rationale = (ll.get("overall_rationale") or ll.get("rationale") or "").strip()
        if not rationale:
            rationale = (saved.get("reviewer", {}).get("remarks") or "").strip()
        if rationale:
            label = (saved.get("reviewer") or {}).get("label")
            confidence = capture_confidence or ("high" if label == "bad" else "medium")
            try:
                pb = await storage.create_playbook_entry(
                    {
                        "agent_name": saved["agent_name"],
                        "rationale": rationale,
                        "source_eval_entry_id": saved["id"],
                        "confidence": confidence,
                        "model_version_observed": (saved.get("declared") or {}).get("model"),
                        "created_by": reviewer_id,
                    }
                )
                playbook_entry_id = pb["id"]
            except Exception as e:  # noqa: BLE001
                log.warning("playbook capture failed for entry %s: %s", saved["id"], e)

    saved["playbook_entry_id"] = playbook_entry_id
    return saved


@router.get("/datasets")
async def list_datasets(_: str = Depends(require_basic_auth)) -> dict:
    storage = get_storage()
    return {"datasets": await storage.list_datasets()}


@router.get("/datasets/{name}/entries")
async def list_entries_in_dataset(
    name: str,
    agent_name: Optional[str] = None,
    label: Optional[Label] = None,
    case_type: Optional[CaseType] = None,
    agent_type: Optional[AgentType] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    entries, total = await storage.list_dataset_entries(
        name=name,
        agent_name=agent_name,
        label=label,
        case_type=case_type,
        agent_type=agent_type,
        page=page,
        page_size=page_size,
    )
    return {
        "eval_set": name,
        "entries": entries,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_count": total,
            "total_pages": max(1, -(-total // page_size)) if total else 1,
        },
        "filters_applied": {
            "agent_name": agent_name,
            "label": label,
            "case_type": case_type,
            "agent_type": agent_type,
        },
    }


@router.get("/datasets/{name}/entries/{entry_id}")
async def get_dataset_entry(
    name: str,
    entry_id: str,
    include_deleted: bool = Query(False),
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    entry = await storage.get_dataset_entry(entry_id, include_deleted=include_deleted)
    if entry is None:
        raise HTTPException(status_code=404, detail="entry not found")
    if name not in (entry.get("dataset_names") or []):
        raise HTTPException(status_code=404, detail="entry not in this eval set")
    return entry


@router.patch("/datasets/{name}/entries/{entry_id}")
async def patch_dataset_entry(
    name: str,
    entry_id: str,
    body: DatasetEntryPatch,
    reviewer_id: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    existing = await storage.get_dataset_entry(entry_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="entry not found")
    if name not in (existing.get("dataset_names") or []):
        raise HTTPException(status_code=404, detail="entry not in this eval set")
    patch = body.model_dump(exclude_none=True)
    if not patch:
        return existing
    updated = await storage.update_dataset_entry(entry_id, patch)
    return updated


@router.delete("/datasets/{name}/entries/{entry_id}", status_code=204)
async def delete_dataset_entry(
    name: str,
    entry_id: str,
    _: str = Depends(require_basic_auth),
) -> None:
    storage = get_storage()
    existing = await storage.get_dataset_entry(entry_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="entry not found")
    if name not in (existing.get("dataset_names") or []):
        raise HTTPException(status_code=404, detail="entry not in this eval set")
    await storage.soft_delete_dataset_entry(entry_id)


@router.get("/datasets/{name}/export")
async def export_dataset(
    name: str,
    format: Literal["json"] = Query("json"),
    _: str = Depends(require_basic_auth),
) -> StreamingResponse:
    if format != "json":
        raise HTTPException(status_code=400, detail="only format=json is supported in v2")
    storage = get_storage()

    async def iter_json():
        yield "["
        first = True
        async for entry in storage.export_dataset(name):
            if not first:
                yield ","
            first = False
            yield json.dumps(entry)
        yield "]"

    return StreamingResponse(
        iter_json(),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{name}.json"'},
    )
