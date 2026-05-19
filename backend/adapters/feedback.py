"""Resolve user feedback signals from a normalized row.

Feedback comes from one of two sources:
  - inline in the messages API response (mapped via `columns:` declared fields)
  - separate enrichment endpoint (merged into `row.declared.<join.name>` by
    [message_adapter.enrich()](message_adapter.py))

Either way, by the time `resolve_feedback` is called the path is just a dotted
lookup against `row.declared`. The mapping (`platform.feedback_mapping`) tells
us which paths to look at.

When the platform config has no `feedback_mapping`, callers should not invoke
this helper at all — feedback features are silently disabled. See FR-112.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal, Optional

from ..config.models import FeedbackMapping, RatingScale


Thumbs = Literal["up", "down"]


@dataclass
class Feedback:
    rating: Optional[int] = None
    thumbs: Optional[str] = None        # "up" | "down" | None
    comment: Optional[str] = None
    scale: Optional[RatingScale] = None

    def is_negative(self) -> bool:
        if self.thumbs == "down":
            return True
        if self.rating is not None and self.scale is not None:
            return self.rating <= self.scale.negative_threshold
        return False

    def is_positive(self) -> bool:
        if self.thumbs == "up":
            return True
        if self.rating is not None and self.scale is not None:
            return self.rating >= self.scale.positive_threshold
        return False

    def to_dict(self) -> dict:
        d = asdict(self)
        # `scale` is internal — don't leak it on the wire; expose useful booleans instead.
        d.pop("scale", None)
        d["is_negative"] = self.is_negative()
        d["is_positive"] = self.is_positive()
        return d


def _lookup(obj: Any, path: Optional[str]) -> Any:
    """Dotted-path lookup. None / missing path → None."""
    if not path or obj is None:
        return None
    cur: Any = obj
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _coerce_thumbs(v: Any) -> Optional[str]:
    if v in ("up", "down"):
        return v
    if isinstance(v, bool):
        return "up" if v else "down"
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("up", "thumbs_up", "👍", "+1", "positive"):
            return "up"
        if s in ("down", "thumbs_down", "👎", "-1", "negative"):
            return "down"
    return None


def _coerce_rating(v: Any) -> Optional[int]:
    if v is None:
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return None


def resolve_feedback(row: dict, mapping: Optional[FeedbackMapping]) -> Optional[Feedback]:
    """Return a Feedback or None.

    None is returned when:
      - mapping is None (feature disabled)
      - mapping is set but neither rating nor thumbs resolves to a usable value
    """
    if mapping is None:
        return None
    declared = (row or {}).get("declared") or {}
    rating = _coerce_rating(_lookup(declared, mapping.rating_field))
    thumbs = _coerce_thumbs(_lookup(declared, mapping.thumbs_field))
    comment = _lookup(declared, mapping.comment_field)
    if rating is None and thumbs is None:
        return None
    return Feedback(
        rating=rating,
        thumbs=thumbs,
        comment=str(comment) if comment is not None else None,
        scale=mapping.rating_scale,
    )
