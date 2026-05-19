# Contract: Eval Sets

All routes require basic auth.

## GET /api/eval-sets

Lists distinct eval-set names across all saved entries.

**200 OK**
```json
{
  "eval_sets": [
    { "name": "regression-may-2026", "entry_count": 120, "updated_at": "2026-05-11T..." }
  ]
}
```

## GET /api/eval-sets/{name}/export?format=json|csv

Streams the set as JSON or DPO-style CSV.

**JSON** (`format=json`) — body is an array of full EvalEntry documents, ordered by
`created_at` ascending.

**CSV** (`format=csv`) — columns:

```
prompt,chosen,rejected,rating,label,reviewer_id,session_id,message_id,eval_set,created_at
```

- `prompt` = `user_input` from the original message.
- `chosen` = `ideal_response` (reviewer-confirmed).
- `rejected` = the original agent output rendered as text.
  - For `output_type=text`: the text body.
  - For `output_type=image_2d`: the `image_url` prefixed with `image:`.
  - For `output_type=model_3d`: the `model_url` prefixed with `model3d:`.
- `rating` = `rubric.overall_rating`.
- `label` = EvalEntry.label.
