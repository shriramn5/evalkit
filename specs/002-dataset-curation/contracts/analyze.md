# Contract: Analyze (LLM Judge)

002 moves Analyze into the checks engine. The legacy `POST /api/analyze` from
001 is kept as a thin compatibility wrapper for one release; it now internally
calls `POST /api/checks/judge` with a single-message body.

## POST /api/checks/judge

Request:

```json
{
  "message_ids": ["..."],
  "check_ids": ["judge_expected"]
}
```

Response (per message):

```json
{
  "results": [
    {
      "message_id": "...",
      "check_id": "judge_expected",
      "status": "pass|fail|warn",
      "score": 4,
      "rationale": "...",
      "duration_ms": 4200,
      "produced_at": "..."
    }
  ],
  "side_effects": [
    {
      "message_id": "...",
      "suggested_expected_response": "...",
      "suggested_tool_trace": [ ... ]
    }
  ]
}
```

`side_effects` holds the non-score output (suggested response + tool trace) so the
cached `check_results` row stays a simple pass/fail/warn record. The UI pre-fills
reviewer fields from `side_effects`; edits never re-trigger the judge.

Errors:

| HTTP | Body |
|---|---|
| 503 | `{ "error": "llm_disabled" }` — when `llm.enabled=false` |
| 504 | `{ "error": "llm_timeout", "provider": "...", "timeout_seconds": 60 }` |
| 502 | `{ "error": "judge_parse_error", "provider": "...", "raw_sample": "..." }` |
