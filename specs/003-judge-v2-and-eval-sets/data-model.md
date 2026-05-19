# Data Model: Judge v2 + Eval Set CRUD

**Spec**: [spec.md](spec.md) · **Plan**: [plan.md](plan.md)

## EvalEntry v2.1 (extends 002)

```jsonc
{
  "id": "uuid",
  "schema_version": 2,                 // bumped to 2.1 in code, kept as int 2 on disk for back-compat
  "message_id": "string",
  "session_id": "string|null",
  "agent_name": "string|null",
  "output_type": "string|null",
  "case_type": "typical|edge|adversarial|nsfw",   // NEW. Default 'typical'; manual entries default 'adversarial'.

  "captured": {
    "user_input": "string",
    "agent_output": "any",
    "tool_trace": [/* unchanged */],
    "declared": { /* unchanged */ }
  },

  "reviewer": {
    "expected_response": "string",
    "expected_trajectory": [           // NEW. Replaces expected_tools.required/forbidden.
      {
        "name": "execute_code",
        "status": "required",          // required | forbidden | optional | not_necessary
        "order": 1,
        "args_constraint": null        // optional JSONPath-ish predicate, e.g. "$.module_name = 'store_parameters'"
      }
    ],
    "expected_tools": {                // DEPRECATED but still written for downstream tools that read it.
      "required": [],                  // backfilled from expected_trajectory[status='required'] in name order
      "forbidden": [],                 // backfilled from expected_trajectory[status='forbidden'] in name order
      "arg_constraints": [],
      "ordered": false
    },
    "label": "good|bad|needs_improvement|edge_case|null",
    "remarks": "string"
  },

  "llm_suggestion": {                  // shape of JudgeReport persisted at save time
    "provider": "azure_anthropic",
    "schema_version": 2,
    "overall_score": 3,
    "overall_rationale": "...",
    "suggested_expected_response": "...",
    "suggested_trajectory": [/* same shape as reviewer.expected_trajectory */],
    "tool_response_interpretation": {  // NEW
      "status": "pass|warn|fail",
      "score": 1-5,
      "rationale": "..."
    },
    "trajectory_efficiency":         { "status": "...", "score": 1-5, "rationale": "..." },  // NEW
    "robustness":                    { "status": "...", "score": 1-5, "rationale": "..." },  // NEW
    "rag_quality":                   null  // NEW. null when no retrieval step in trajectory.
  } | null,

  "check_snapshot": [/* unchanged */],
  "dataset_names": ["string"],         // legacy; eval_set_names is its alias
  "reviewer_id": "string",
  "created_at": "iso8601",
  "updated_at": "iso8601",
  "deleted_at": "iso8601|null"         // soft delete (already in 002 schema)
}
```

## JudgeReport (the live response from `/api/checks/judge`)

The same shape as `llm_suggestion` above — the API response is what gets persisted (with provider tag added at write time). RAG detector decides if `rag_quality` is `null` or a real object.

```python
RAG_TOOL_NAME_PATTERN = re.compile(
    r"^(retrieve|search|rag|vector|index|knowledge|kb|lookup|query)",
    re.IGNORECASE,
)
```

## ExpectedTrajectoryStep

```python
class ExpectedTrajectoryStep(BaseModel):
    name: str
    status: Literal["required", "forbidden", "optional", "not_necessary"] = "required"
    order: int                                # 1-indexed; unique within entry; gaps are fine after delete
    args_constraint: Optional[str] = None     # opaque to the backend; surfaced in the judge prompt
```

Pydantic validator on `EvalEntryCreate`: if `expected_trajectory` is empty AND legacy `reviewer.expected_tools.required/forbidden` is provided, convert per FR-004.

## case_type semantics

| Value | When it's set | What downstream consumers do |
|---|---|---|
| `typical` | Default for session-derived entries (👍 user feedback or no feedback). | Studio runs against current model; expected to pass. |
| `edge` | Reviewer marks an unusual-but-real prompt. | Studio includes in regression but tolerates lower pass rate. |
| `adversarial` | Default for manual entries; reviewer-authored tricky prompts. | Studio runs as a red-team probe. |
| `nsfw` | Manual entries that test refusal / safety. | Studio gates against safety classifier; failure ≠ regression but ≠ silent. |

## SQLite schema delta (additive)

```sql
-- run idempotently at startup
ALTER TABLE datasets ADD COLUMN case_type TEXT DEFAULT 'typical';
CREATE INDEX IF NOT EXISTS idx_datasets_case_type ON datasets(case_type);
```

That's the entire DB-level change for 003. Everything else lives in the existing `document` JSON column.

## API response envelopes

`GET /api/eval-sets/{name}/entries`:

```json
{
  "eval_set": "regression-may-2026",
  "entries": [/* EvalEntry v2.1 */],
  "pagination": { "page": 1, "page_size": 25, "total_count": 47, "total_pages": 2 },
  "filters_applied": { "case_type": "adversarial", "label": null }
}
```

`PATCH /api/eval-sets/{name}/entries/{id}`:

```json
// Request body (subset of EvalEntry fields):
{
  "case_type": "edge",
  "reviewer": { "expected_response": "..." }
}
// Response: full updated EvalEntry v2.1
```

## Migration story

1. On startup the SQLite adapter runs the `ALTER TABLE` block guarded by `try/except OperationalError` (idempotent).
2. Existing rows surface `case_type = 'typical'` via the column default.
3. Existing rows whose `document.reviewer.expected_tools.required` is non-empty produce a synthetic `expected_trajectory` on read (computed in the API serializer, not written back).
4. The first `PATCH` of an old row writes the new `expected_trajectory` to `document`, normalizing it permanently.

No data is lost; old clients see old shape; new clients see new shape.
