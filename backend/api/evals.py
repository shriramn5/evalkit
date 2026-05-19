from typing import Any, Callable, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

from .auth import require_basic_auth


router = APIRouter(tags=["evals"])

get_storage: Callable[..., Any] = lambda: None  # noqa: E731


Label = Literal["good", "bad", "needs_improvement", "edge_case"]
OutputType = Literal["text", "image_2d", "model_3d"]


class TextRubric(BaseModel):
    overall_rating: int = Field(..., ge=1, le=5)
    accuracy: int = Field(..., ge=1, le=5)
    helpfulness: int = Field(..., ge=1, le=5)
    tone: int = Field(..., ge=1, le=5)


class Image2dRubric(BaseModel):
    overall_rating: int = Field(..., ge=1, le=5)
    prompt_fidelity: int = Field(..., ge=1, le=5)
    visual_quality: int = Field(..., ge=1, le=5)
    artifact_freedom: int = Field(..., ge=1, le=5)


class Model3dRubric(BaseModel):
    overall_rating: int = Field(..., ge=1, le=5)
    geometric_fidelity: int = Field(..., ge=1, le=5)
    material_fidelity: int = Field(..., ge=1, le=5)
    usability: int = Field(..., ge=1, le=5)


class EvalCreate(BaseModel):
    session_id: str
    message_id: str
    agent_name: str
    output_type: OutputType
    rubric: dict
    label: Label
    remarks: Optional[str] = None
    original_agent_output: dict
    ideal_response: str
    llm_suggestion: Optional[dict] = None
    eval_sets: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_rubric_shape(self) -> "EvalCreate":
        mapping = {"text": TextRubric, "image_2d": Image2dRubric, "model_3d": Model3dRubric}
        model = mapping[self.output_type]
        model.model_validate(self.rubric)  # raises ValidationError on mismatch
        return self


class EvalPatch(BaseModel):
    rubric: Optional[dict] = None
    label: Optional[Label] = None
    remarks: Optional[str] = None
    ideal_response: Optional[str] = None
    eval_sets: Optional[list[str]] = None


@router.post("/evals", status_code=201)
async def create_eval(
    payload: EvalCreate, reviewer: str = Depends(require_basic_auth)
) -> dict:
    storage = get_storage()
    entry = payload.model_dump()
    entry["reviewer_id"] = reviewer
    return await storage.create_entry(entry)


@router.patch("/evals/{entry_id}")
async def patch_eval(entry_id: str, patch: EvalPatch, _: str = Depends(require_basic_auth)) -> dict:
    storage = get_storage()
    merged = await storage.update_entry(entry_id, patch.model_dump(exclude_none=True))
    if merged is None:
        raise HTTPException(status_code=404, detail="Eval entry not found")
    return merged


@router.get("/evals/{entry_id}")
async def get_eval(entry_id: str, _: str = Depends(require_basic_auth)) -> dict:
    storage = get_storage()
    entry = await storage.get_entry(entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Eval entry not found")
    return entry


@router.get("/evals")
async def list_evals(
    session_id: Optional[str] = None,
    message_id: Optional[str] = None,
    agent_name: Optional[str] = None,
    label: Optional[Label] = None,
    reviewer_id: Optional[str] = None,
    eval_set: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    _: str = Depends(require_basic_auth),
) -> dict:
    storage = get_storage()
    entries, total = await storage.list_entries(
        session_id=session_id,
        message_id=message_id,
        agent_name=agent_name,
        label=label,
        reviewer_id=reviewer_id,
        eval_set=eval_set,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    total_pages = max(1, -(-total // page_size)) if total else 1
    return {
        "entries": entries,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_count": total,
            "total_pages": total_pages,
        },
    }
