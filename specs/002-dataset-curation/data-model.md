# Data Model: 002 Dataset Curation

**Feature**: 002-dataset-curation | **Date**: 2026-05-12

## Config additions (YAML)

```yaml
platform:
  schema_map:
    # ONLY three required fields remain (down from 8).
    message_id: "id"
    user_input: "userMessage"
    agent_output: "botMessage"

  # Declared columns auto-render in the table.
  columns:
    - { id: agent_name, label: "Agent", path: "agentName", type: string, filter: equality }
    - { id: model, label: "Model", path: "modelName", type: string, filter: equality }
    - { id: started_at, label: "Started", path: "startTime", type: datetime, filter: daterange }
    - { id: ended_at, label: "Ended", path: "endTime", type: datetime, filter: none }
    - { id: user_id, label: "User", path: "userId", type: string, filter: equality }
    - { id: attachments, label: "Attachments", path: "attachments", type: json, filter: none }
    - { id: workflow, label: "Workflow", path: "workflow_params.workflow_id", type: enum, filter: equality }

  # Tool trace extraction.
  tool_calls:
    path: "botMessage"           # array of event objects for this platform
    filter_by: { field: "response_type", equals: "tool_call" }  # optional
    name_field: "agent"
    input_field: "message"
    output_field: "message"
    status_field: "status"
    order: chronological         # or "explicit" with `order_field: "step_index"`

checks:
  - { id: no_errors,           type: error_present,       params: { paths: ["botMessage.*.message"], pattern: "\"error\"" } }
  - { id: not_empty,           type: empty_reply }
  - { id: fast,                type: latency,             params: { threshold_seconds: 30, start: "startTime", end: "endTime" } }
  - { id: lang_match,          type: language_match }
  - { id: viewport_tool_count, type: tool_count,          params: { min: 1, max: 1 }, applies_to: ["viewport_suggestions"] }
  - { id: not_duplicate,       type: response_duplicate }
  - { id: needs_ruby_tool,     type: required_tools_present, params: { tools: ["ruby_exec"] }, applies_to: ["ruby"] }
  - { id: no_delete_calls,     type: forbidden_tools_absent, params: { tools: ["delete_scene"] } }
  - { id: judge_expected,      type: judge_expected_response, params: { scorer: azure_anthropic } }
```

## Normalized row (returned by GET /api/sessions)

```json
{
  "message_id": "...",
  "user_input": "...",
  "agent_output": { /* raw or normalized object */ },
  "declared": {
    "agent_name": "autogen",
    "model": "claude-sonnet-4-6",
    "started_at": "2026-05-11 22:05:48",
    "ended_at": "2026-05-11 22:06:06",
    "user_id": "5a456cdc-...",
    "attachments": ["..."],
    "workflow": "autogen"
  },
  "tool_trace": [
    { "order": 1, "name": "autogen", "input": "...", "output": "...", "status": "success" }
  ],
  "check_results": [
    { "check_id": "no_errors",  "status": "fail", "score": null, "rationale": "Found \"error\" at botMessage[1].message" },
    { "check_id": "fast",       "status": "pass", "score": null, "rationale": "latency=18s" },
    { "check_id": "lang_match", "status": "warn", "score": null, "rationale": "could not detect language" }
  ]
}
```

## SQLite tables

```sql
-- Preserved from 001: eval_entries, eval_metadata (read-only legacy).

-- NEW: results cache (both deterministic and judge results).
CREATE TABLE check_results (
    message_id   TEXT NOT NULL,
    check_id     TEXT NOT NULL,
    config_hash  TEXT NOT NULL,        -- hash of check params + target row fingerprint
    status       TEXT NOT NULL,        -- pass | fail | warn
    score        INTEGER,              -- 1..5 or null
    rationale    TEXT NOT NULL,
    duration_ms  INTEGER NOT NULL,
    produced_at  TEXT NOT NULL,
    PRIMARY KEY (message_id, check_id, config_hash)
);

CREATE INDEX idx_check_results_by_message ON check_results(message_id);
CREATE INDEX idx_check_results_status     ON check_results(status);

-- NEW: dataset entries (replaces 001's eval_entries for new curation work).
CREATE TABLE datasets (
    id                   TEXT PRIMARY KEY,           -- uuid
    message_id           TEXT NOT NULL,
    session_id           TEXT,
    agent_name           TEXT,
    document             TEXT NOT NULL,              -- full JSON DatasetEntry
    dataset_names        TEXT NOT NULL,              -- JSON array
    reviewer_id          TEXT NOT NULL,
    label                TEXT,
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL,
    deleted_at           TEXT                         -- soft delete
);

CREATE INDEX idx_datasets_message  ON datasets(message_id);
CREATE INDEX idx_datasets_names    ON datasets(dataset_names);
CREATE INDEX idx_datasets_reviewer ON datasets(reviewer_id);
```

## DatasetEntry JSON document

```json
{
  "id": "uuid",
  "schema_version": 2,
  "message_id": "...",
  "session_id": "...",
  "agent_name": "...",
  "output_type": "text",
  "captured": {
    "user_input": "...",
    "agent_output": { ... },
    "tool_trace": [ ... ],
    "declared": { ... }
  },
  "reviewer": {
    "expected_response": "...",
    "expected_tools": {
      "required": ["ruby_exec"],
      "forbidden": ["delete_scene"],
      "arg_constraints": [
        { "tool": "ruby_exec", "path": "language", "op": "eq", "value": "ruby" }
      ],
      "ordered": false
    },
    "label": "good | bad | needs_improvement | edge_case",
    "remarks": "..."
  },
  "llm_suggestion": {
    "provider": "azure_anthropic",
    "suggested_expected_response": "...",
    "suggested_tool_trace": [ ... ],
    "edited_by_reviewer": true
  },
  "check_snapshot": [ CheckResult, ... ],
  "reviewer_id": "reviewer",
  "dataset_names": ["regression-may-2026"],
  "created_at": "...",
  "updated_at": "..."
}
```

## Check plugin contract

```python
class Check(Protocol):
    id: str                                    # configured id, not type
    type: str                                  # registry key
    cost: Literal["free", "llm"]               # free = deterministic

    async def run(
        self,
        row: NormalizedRow,
        tool_trace: list[ToolCall],
        params: dict,
    ) -> CheckResult: ...
```

A `CheckResult` is `{check_id, message_id, status, score|None, rationale, duration_ms}`.
