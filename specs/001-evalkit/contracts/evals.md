# Contract: Evals

All routes require basic auth.

## POST /api/evals

Creates one EvalEntry for a single selected message.

**Request**
```json
{
  "session_id": "...",
  "message_id": "...",
  "agent_name": "...",
  "output_type": "text | image_2d | model_3d",
  "rubric": { ... },
  "label": "good | bad | needs_improvement | edge_case",
  "remarks": "optional",
  "original_agent_output": { ... },
  "ideal_response": "string",
  "llm_suggestion": { ... } | null,
  "eval_sets": ["set-a", "set-b"]
}
```

**201 Created** — returns the full saved EvalEntry including server-assigned `id`,
`schema_version`, `reviewer_id`, `created_at`, `updated_at`.

**400 Bad Request** — validation failure. Body includes the failing field.

## PATCH /api/evals/{id}

Partial update. Same request shape with any subset of fields. `reviewer_id` and
`created_at` are immutable. `updated_at` is server-assigned.

## GET /api/evals

Lists saved eval entries with filtering.

**Query parameters**: `session_id`, `message_id`, `agent_name`, `label`,
`reviewer_id`, `eval_set`, `date_from`, `date_to`, `page`, `page_size`.

**200 OK**
```json
{ "entries": [ EvalEntry, ... ], "pagination": { ... } }
```

## GET /api/evals/{id}

Returns the full EvalEntry document.
