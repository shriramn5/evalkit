# Contract: Auto-Analyze

Requires basic auth. Route is callable only when `llm.enabled: true`; otherwise
returns 503 with `{ "status": "skipped", "reason": "llm_disabled" }`.

## POST /api/analyze

**Request**
```json
{
  "session_id": "...",
  "selected_message_ids": ["...", "..."]
}
```

Backend loads the full session from the configured platform adapter, assembles a
prompt using `llm.system_prompt` + the session context, calls the configured LLM
adapter, and returns:

**200 OK**
```json
{
  "session_summary": "string",
  "suggestions": [
    { "message_id": "...", "suggested_ideal_response": "string" }
  ]
}
```

**504 Gateway Timeout** — LLM exceeded `llm.<provider>.timeout_seconds`. Body:
```json
{ "error": "llm_timeout", "provider": "openai", "timeout_seconds": 60 }
```

**502 Bad Gateway** — LLM provider returned non-2xx. Body includes provider name and
upstream status; never includes credentials.
