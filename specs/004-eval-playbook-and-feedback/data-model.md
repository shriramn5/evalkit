# Data Model: Eval Playbook + Feedback

**Spec**: [spec.md](spec.md) · **Plan**: [plan.md](plan.md)

## PlaybookEntry

```jsonc
{
  "id": "uuid",
  "agent_name": "act",                     // per-agent scope
  "rationale": "Agent must always call store_parameters before any geometry tool.",
  "source_eval_entry_id": "uuid|null",     // soft FK to a datasets row
  "confidence": "high|medium|low",         // default 'high' on bad-label captures, 'medium' otherwise
  "model_version_observed": "claude-opus-4-7",  // best-effort; null if unknown
  "created_by": "reviewer",
  "created_at": "iso8601",
  "updated_at": "iso8601",
  "archived_at": "iso8601|null"            // soft delete
}
```

### Confidence semantics

| Value | When set | Effect on prompt injection |
|---|---|---|
| `high` | Default for entries captured from `label = bad` cases. | First in line for prompt injection. |
| `medium` | Default for entries captured from `good`/`needs_improvement` cases when reviewer ticks the box manually. | Included if budget allows. |
| `low` | Reviewer manually demotes (e.g. "still useful but stale"). | Last in line; first to drop when budget tight. |

### Sort order for prompt injection (FR-105)

```sql
ORDER BY
  CASE confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 WHEN 'low' THEN 2 END ASC,
  created_at DESC
```

Newer high-confidence entries beat older high-confidence entries.

## EvalEntryCreate request — extension for capture

```jsonc
{
  // ...existing v2.1 fields...
  "playbook_capture": true,                // NEW
  "playbook_confidence": "high"            // NEW. Optional; defaults per FR rules above.
}
```

Server-side: after the dataset row persists, if `playbook_capture` is true AND we have an `agent_name` AND we have either a judge rationale or reviewer remarks, insert a `playbook_entries` row in the same transaction.

## FeedbackMapping (config)

```yaml
platform:
  feedback_mapping:
    rating_field:   "user_rating"        # path in row.declared
    rating_scale:
      min: 1
      max: 5
      positive_threshold: 4              # rating >= this is 👍
      negative_threshold: 2              # rating <= this is 👎
    comment_field:  "user_comment"
    thumbs_field:   "thumbs"             # values: "up" | "down" | null
```

Pydantic shape:

```python
class RatingScale(BaseModel):
    min: int = 1
    max: int = 5
    positive_threshold: int = 4
    negative_threshold: int = 2

class FeedbackMapping(BaseModel):
    rating_field:   Optional[str] = None
    rating_scale:   Optional[RatingScale] = None
    comment_field:  Optional[str] = None
    thumbs_field:   Optional[str] = None

    @model_validator(mode="after")
    def at_least_one_signal(self) -> "FeedbackMapping":
        if not (self.rating_field or self.thumbs_field):
            raise ValueError("feedback_mapping requires at least rating_field or thumbs_field")
        return self
```

## EnrichmentJoin (existing, fleshed out)

```python
class EnrichmentJoin(BaseModel):
    name: str                                                 # e.g. "feedback"
    endpoint: str                                             # may include {message_id} placeholder
    auth: Literal["inherit", "none"] = "inherit"
    join_on: str = "message_id"                               # raw_message field used for {message_id}
    fields: dict[str, str] = Field(default_factory=dict)      # output_name → path in response
    on_failure: Literal["warn", "skip", "hard_fail"] = "warn"
    cache_ttl: int = 3600                                     # seconds; 0 disables cache
```

After enrichment, each row's `declared` dict gains `<join.name>` keys: `row.declared.feedback.user_rating`, etc.

## Resolved Feedback shape (in-memory only, not persisted)

```python
@dataclass
class Feedback:
    rating: Optional[int]
    thumbs: Optional[Literal["up", "down"]]
    comment: Optional[str]
    scale: Optional[RatingScale]

    def is_negative(self) -> bool:
        if self.thumbs == "down": return True
        if self.rating is not None and self.scale and self.rating <= self.scale.negative_threshold:
            return True
        return False

    def is_positive(self) -> bool:
        if self.thumbs == "up": return True
        if self.rating is not None and self.scale and self.rating >= self.scale.positive_threshold:
            return True
        return False
```

Surfaced on each session row as `row["feedback"] = Feedback(...).to_dict() | None`.

## SQLite delta

```sql
CREATE TABLE IF NOT EXISTS playbook_entries (
  id                       TEXT PRIMARY KEY,
  agent_name               TEXT NOT NULL,
  rationale                TEXT NOT NULL,
  source_eval_entry_id     TEXT,
  confidence               TEXT NOT NULL CHECK(confidence IN ('high','medium','low')),
  model_version_observed   TEXT,
  created_by               TEXT NOT NULL,
  created_at               TEXT NOT NULL,
  updated_at               TEXT NOT NULL,
  archived_at              TEXT
);
CREATE INDEX IF NOT EXISTS idx_playbook_agent    ON playbook_entries(agent_name);
CREATE INDEX IF NOT EXISTS idx_playbook_archived ON playbook_entries(archived_at);
```

## API response envelopes

`GET /api/config` adds:

```json
{
  // ...existing fields...
  "feedback_enabled": true,                    // boolean = (feedback_mapping is set)
  "feedback_thresholds": { "positive": 4, "negative": 2 }   // null when disabled
}
```

`GET /api/sessions` row gains:

```json
{
  // ...existing fields...
  "feedback": {                                // null when feedback_mapping unset OR resolves to nothing
    "rating": 2,
    "thumbs": "down",
    "comment": "wrong tool",
    "is_negative": true,
    "is_positive": false
  }
}
```
