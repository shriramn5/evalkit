# Contract: POST /api/checks/judge (v2 response)

**Spec**: [../spec.md](../spec.md) · **Plan**: [../plan.md](../plan.md)

The route is unchanged. The response is **strictly extended** — all v1 keys remain, four new dimensions added.

## Request (unchanged from 002)

```http
POST /api/checks/judge
Content-Type: application/json

{ "message_ids": ["..."], "force_refresh": false }
```

## Response (extended)

```http
200 OK
{
  "results": [
    {
      "message_id": "...",
      "check_id": "judge_expected",
      "status": "pass|warn|fail",
      "score": 1-5|null,
      "rationale": "..."
    }
  ],
  "side_effects": [
    {
      "message_id": "...",
      "schema_version": 2,                                  // NEW. Always 2 for v2; old clients ignore.
      "suggested_expected_response": "...",
      "suggested_trajectory": [                             // NEW. Replaces suggested_tool_trace.
        { "name": "store_parameters", "status": "required", "order": 1, "args_constraint": null },
        { "name": "execute_code",     "status": "required", "order": 2, "args_constraint": null }
      ],
      "suggested_tool_trace": [/* DEPRECATED but still emitted for v1 clients */],
      "tool_response_interpretation": {                     // NEW
        "status": "pass|warn|fail",
        "score": 1-5|null,
        "rationale": "..."
      },
      "trajectory_efficiency": {                            // NEW
        "status": "...", "score": 1-5|null, "rationale": "..."
      },
      "robustness": {                                       // NEW
        "status": "...", "score": 1-5|null, "rationale": "..."
      },
      "rag_quality": null                                   // NEW. null when no retrieval steps; otherwise same shape.
    }
  ]
}
```

## RAG detection rule (FR-002)

`rag_quality` is `null` if and only if every step in the trajectory has `name` that does NOT match:

```
^(retrieve|search|rag|vector|index|knowledge|kb|lookup|query)
```

(case-insensitive). Detector lives in `backend/checks/judge/rag_detector.py` as a pure function for testability.

## Errors

- `503 {"error": "llm_disabled"}` if `llm.enabled: false` (existing behavior).
- `502 {"error": "llm_error", "provider": "azure_anthropic", "detail": "..."}` on provider error.
- `504 {"error": "llm_timeout", "provider": "...", "timeout_seconds": 60}` on timeout.
- `502 {"error": "judge_schema_mismatch", "detail": "missing key 'rag_quality'"}` if the LLM response can't be parsed into the v2 schema after one retry.

## Token-budget guarantee (FR-010)

Implementation truncates trajectory to first 30 steps; each step's `output` to 500 chars. Test asserts the resulting prompt is < 8000 tokens for the seed SketchUp row.
