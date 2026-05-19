from fastapi import APIRouter, Depends

from ..config import get_config
from ..config.models import Config

router = APIRouter(tags=["config"])


@router.get("/config")
async def runtime_config(cfg: Config = Depends(get_config)) -> dict:
    """Returns non-sensitive runtime flags the frontend needs for conditional rendering."""
    fm = cfg.platform.feedback_mapping
    feedback_thresholds = None
    if fm is not None and fm.rating_scale is not None:
        feedback_thresholds = {
            "positive": fm.rating_scale.positive_threshold,
            "negative": fm.rating_scale.negative_threshold,
        }
    return {
        "platform_name": cfg.ui.platform_display_name or cfg.platform.name,
        "llm_enabled": cfg.llm.enabled,
        "storage_provider": cfg.storage.provider,
        "auth_enabled": cfg.auth.enabled,
        "feedback_enabled": fm is not None,
        "feedback_thresholds": feedback_thresholds,
        "columns": [
            {"id": c.id, "label": c.label, "type": c.type, "filter": c.filter}
            for c in cfg.platform.columns
        ],
        "checks": [
            {"id": c.id, "type": c.type, "applies_to": c.applies_to}
            for c in cfg.platform.checks
        ],
    }
