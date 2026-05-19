# Contract: /api/eval-sets/*

**Spec**: [../spec.md](../spec.md) · **Plan**: [../plan.md](../plan.md)

All routes alias `/api/datasets/*` 1:1 unless marked **NEW**. Both prefixes return identical bytes.

## GET /api/eval-sets

List all eval sets visible to the caller, with entry counts.

```http
GET /api/eval-sets
Authorization: Basic ...

200 OK
{
  "eval_sets": [
    { "name": "regression-may-2026", "entry_count": 47, "updated_at": "2026-05-18T05:52:47Z" },
    { "name": "act-agent-v1", "entry_count": 12, "updated_at": "2026-05-15T22:10:11Z" }
  ]
}
```

## POST /api/eval-sets/entries

Create a new entry. Accepts both new (`expected_trajectory`) and legacy (`expected_tools.required/forbidden`) shapes.

```http
POST /api/eval-sets/entries
Content-Type: application/json

{
  "message_id": "...",
  "session_id": "...",
  "agent_name": "act",
  "case_type": "typical",
  "captured": { "user_input": "...", "agent_output": "...", "tool_trace": [...], "declared": {...} },
  "reviewer": {
    "expected_response": "...",
    "expected_trajectory": [
      { "name": "store_parameters", "status": "required", "order": 1, "args_constraint": null },
      { "name": "delete_scene",     "status": "forbidden", "order": 99, "args_constraint": null }
    ],
    "label": "good",
    "remarks": ""
  },
  "llm_suggestion": null,
  "check_snapshot": [],
  "dataset_names": ["regression-may-2026"]   // alias: eval_set_names accepted too
}

201 Created → returns the saved EvalEntry v2.1
```

**Errors**:

- `400` if neither `expected_trajectory` nor legacy `expected_tools` is parseable.
- `422` if `case_type` is outside the allowed enum.
- `409` if `dataset_names` is empty (entries must belong to ≥ 1 set).

## GET /api/eval-sets/{name}/entries

Paginated list with filters.

```http
GET /api/eval-sets/regression-may-2026/entries
  ?page=1&page_size=25
  &case_type=adversarial          # optional
  &label=bad                      # optional
  &include_deleted=false          # default false

200 OK
{
  "eval_set": "regression-may-2026",
  "entries": [/* EvalEntry v2.1 array */],
  "pagination": { "page": 1, "page_size": 25, "total_count": 47, "total_pages": 2 },
  "filters_applied": { "case_type": "adversarial", "label": "bad" }
}
```

## GET /api/eval-sets/{name}/entries/{id}    **NEW**

Fetch one entry. Useful for the Edit modal.

```http
200 OK → EvalEntry v2.1
404 if not found OR soft-deleted (unless ?include_deleted=true)
```

## PATCH /api/eval-sets/{name}/entries/{id}    **NEW**

Partial update. Any subset of fields. Server merges; arrays replace wholesale.

```http
PATCH /api/eval-sets/regression-may-2026/entries/54ee7435-c7cc...
Content-Type: application/json

{
  "case_type": "edge",
  "reviewer": { "expected_response": "...corrected..." }
}

200 OK → updated EvalEntry v2.1 with new updated_at
404 if not found / soft-deleted
422 if patch contains immutable fields (id, message_id, created_at, reviewer_id)
```

## DELETE /api/eval-sets/{name}/entries/{id}    **NEW**

Soft delete. Sets `deleted_at`, removes from default list views.

```http
204 No Content
404 if already deleted (unless idempotent flag passed)
```

## GET /api/eval-sets/{name}/export

Unchanged from `/api/datasets/{name}/export`. JSONL or JSON-array per `?format=`.

```http
GET /api/eval-sets/regression-may-2026/export?format=json
200 OK   Content-Type: application/json
[/* EvalEntry v2.1 array */]
```

## Back-compat guarantees (FR-008)

For the lifetime of v2.x:
- `POST /api/datasets/entries` ≡ `POST /api/eval-sets/entries`
- `GET /api/datasets` ≡ `GET /api/eval-sets`
- `GET /api/datasets/{name}/export` ≡ `GET /api/eval-sets/{name}/export`

The 3 NEW routes (single-entry GET / PATCH / DELETE) are mounted under **both** prefixes.
