# Contract: Checks Engine

## Config

```yaml
checks:
  - id: <unique slug>         # referenced in CheckResult.check_id
    type: <registry type>     # built-in type below, or "custom:<module.ClassName>"
    params: { ... }           # arbitrary, validated by the check's Pydantic model
    applies_to: [agent_name]  # optional; if set, check only runs on matching rows
```

## Built-in deterministic types

| Type | Params | Pass / Fail rule |
|---|---|---|
| `error_present` | `paths: [string]`, `pattern: string` | Fail if any matched JSON path contains the substring/regex `pattern`. |
| `empty_reply` | — | Fail if all extracted agent message payloads are empty after trimming. |
| `latency` | `threshold_seconds: int`, `start: string`, `end: string` | Fail if `end - start > threshold`. Warn if either timestamp missing. |
| `language_match` | — | Fail if user and agent language detections differ. Warn on low-confidence detection. |
| `tool_count` | `min: int?`, `max: int?`, `name: string?` | Fail if the number of tool calls (optionally filtered by `name`) falls outside `[min, max]`. |
| `response_duplicate` | `window: int`, `similarity: float` | Fail if the agent response is ≥ `similarity` cosine/overlap with any of the last `window` rows for the same session. |
| `required_tools_present` | `tools: [string]`, `ordered: bool?` | Fail if any tool name is missing (or out-of-order when `ordered=true`). |
| `forbidden_tools_absent` | `tools: [string]` | Fail if any forbidden tool name appears in the trace. |

## Built-in judge type

| Type | Params | Output |
|---|---|---|
| `judge_expected_response` | `scorer: azure_anthropic\|openai\|ollama` (default: the configured `llm.provider`) | `status = pass\|fail\|warn`, `score = 1..5`, `rationale`, plus side-channel output `suggested_expected_response` + `suggested_tool_trace`. |

## API

### POST /api/checks/run

Body:
```json
{ "message_ids": ["..."], "check_ids": ["..."?] }   // check_ids optional → run all
```

Runs any uncached checks and returns all results for the given message ids:

```json
{
  "results": [
    { "message_id": "...", "check_id": "...", "status": "pass|fail|warn",
      "score": 1, "rationale": "...", "duration_ms": 12, "produced_at": "..." }
  ]
}
```

### GET /api/checks/results?message_ids=...

Returns cached results only (no execution). Used by the UI to rehydrate the table.

### POST /api/checks/judge

Body:
```json
{ "message_ids": ["..."], "check_ids": ["judge_expected"] }
```

Separate route because it hits an LLM and costs money. Returns the same shape as
`/checks/run`. Never invoked implicitly — only on explicit Analyze click.

## Caching

Key: `(message_id, check_id, config_hash)` where `config_hash = sha256(type + json.dumps(params, sort_keys=True))`.
Hits are free; changing params invalidates; never TTL-expired.

## Failure modes

- Check raises → `status=warn, rationale=<exception type + message>`. Row still shows other checks.
- LLM judge times out → HTTP 504 with `{ "error": "llm_timeout", "provider": "...", "timeout_seconds": 60 }`.
- LLM judge malformed JSON → HTTP 502 with `{ "error": "judge_parse_error", "provider": "...", "raw_sample": "..." }`.
