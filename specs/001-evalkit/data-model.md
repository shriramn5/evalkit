# Data Model: EvalKit

**Feature**: 001-evalkit | **Date**: 2026-05-12

## Normalized Message (in-memory, derived from platform response)

| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | string | yes | platform-native message id |
| `session_id` | string | yes | groups messages into a conversation |
| `user_id` | string | yes | opaque identifier from platform |
| `agent_name` | string | yes | which agent produced the output |
| `timestamp` | ISO8601 string | yes | of the agent turn |
| `user_input` | string | yes | may be empty for system messages |
| `agent_output` | object | yes | see Agent Output below |
| `output_type` | enum | yes | `text` \| `image_2d` \| `model_3d` |
| `attachments` | array[Attachment] | no | may be empty |
| `metadata` | object | no | unmapped platform fields preserved here |

### Agent Output

Shape depends on `output_type`:

- `text`: `{ text: string }`
- `image_2d`: `{ image_url: string, caption?: string }`
- `model_3d`: `{ model_url: string, thumbnail_url?: string, format?: string }`

### Attachment

| Field | Type | Required |
|---|---|---|
| `kind` | enum: `image` \| `file` | yes |
| `url` | string | yes |
| `name` | string | no |
| `size_bytes` | integer | no |

## EvalEntry (persisted)

| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | UUID | yes | server-assigned |
| `schema_version` | integer | yes | `1` for v1 |
| `session_id` | string | yes | |
| `message_id` | string | yes | from normalized message |
| `agent_name` | string | yes | denormalized from message at save time |
| `output_type` | enum | yes | determines the rubric shape |
| `rubric` | object | yes | see Rubric below |
| `label` | enum | yes | `good` \| `bad` \| `needs_improvement` \| `edge_case` |
| `remarks` | string | no | reviewer free-text |
| `original_agent_output` | object | yes | snapshot of agent_output at eval time |
| `ideal_response` | string | yes | reviewer-confirmed/edited |
| `llm_suggestion` | object | no | `{ session_summary, suggested_ideal_response }` if auto-analyze used |
| `eval_sets` | array[string] | yes | zero or more set names |
| `reviewer_id` | string | yes | basic-auth username at save time |
| `created_at` | ISO8601 | yes | |
| `updated_at` | ISO8601 | yes | |

### Rubric

For `output_type: text`:

| Field | Type | Range |
|---|---|---|
| `overall_rating` | integer | 1–5 |
| `accuracy` | integer | 1–5 |
| `helpfulness` | integer | 1–5 |
| `tone` | integer | 1–5 |

For `output_type: image_2d`:

| Field | Type | Range |
|---|---|---|
| `overall_rating` | integer | 1–5 |
| `prompt_fidelity` | integer | 1–5 |
| `visual_quality` | integer | 1–5 |
| `artifact_freedom` | integer | 1–5 |

For `output_type: model_3d`:

| Field | Type | Range |
|---|---|---|
| `overall_rating` | integer | 1–5 |
| `geometric_fidelity` | integer | 1–5 |
| `material_fidelity` | integer | 1–5 |
| `usability` | integer | 1–5 |

## EvalSet (derived, not a separate row)

An EvalSet is the distinct value set of `eval_sets[]` across EvalEntry rows. No
separate CRUD table in v1 — creating a set is "write an entry with this set name".
Listing sets is a distinct aggregation query.

## Storage tables (SQLite)

```sql
CREATE TABLE eval_entries (
    id              TEXT PRIMARY KEY,
    document        TEXT NOT NULL  -- JSON blob
);

CREATE TABLE eval_metadata (
    id              TEXT PRIMARY KEY REFERENCES eval_entries(id) ON DELETE CASCADE,
    session_id      TEXT NOT NULL,
    message_id      TEXT NOT NULL,
    agent_name      TEXT NOT NULL,
    output_type     TEXT NOT NULL,
    label           TEXT NOT NULL,
    reviewer_id     TEXT NOT NULL,
    eval_sets       TEXT NOT NULL, -- JSON array
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX idx_eval_metadata_session   ON eval_metadata(session_id);
CREATE INDEX idx_eval_metadata_message   ON eval_metadata(message_id);
CREATE INDEX idx_eval_metadata_agent     ON eval_metadata(agent_name);
CREATE INDEX idx_eval_metadata_label     ON eval_metadata(label);
CREATE INDEX idx_eval_metadata_reviewer  ON eval_metadata(reviewer_id);
CREATE INDEX idx_eval_metadata_created   ON eval_metadata(created_at);
```

Postgres schema mirrors the above with `JSONB` for `document` and `eval_sets`, plus
a GIN index on `eval_sets` for set-membership queries.

## Config (YAML, validated by Pydantic)

See `evalkit.config.example.yaml` for the self-documenting authoritative source.
High-level shape:

```yaml
platform:
  name: string
  base_url: string
  auth: { type: bearer|api_key|basic|cookie, ... }
  pagination: { type: offset|page|cursor|next_url, ... }
  endpoints:
    messages: string
    session_by_id: string | null
    attachments_allowlist: [string]
  schema_map:
    id: string                    # dotted path
    session_id: string
    user_id: string
    agent_name: string
    timestamp: string
    user_input: string
    agent_output: string
    output_type: string | { literal: text|image_2d|model_3d } | { infer_from: string, mapping: {...} }
    attachments: string | null
    metadata_passthrough: true|false
  enrichment:
    - name: string
      endpoint: string
      key_field: string
      join_on: string
      on_failure: warn|skip
storage:
  provider: sqlite|postgres
  sqlite: { path: string }
  postgres: { dsn: string }
llm:
  enabled: true|false
  provider: azure_anthropic|openai|ollama
  azure_anthropic: { endpoint, api_key, model, anthropic_version, timeout_seconds }
  openai: { api_key, model, timeout_seconds }
  ollama: { endpoint, model, timeout_seconds }
  system_prompt: string
auth:
  enabled: true|false
  users:
    - username: string
      password_hash: string      # bcrypt
ui:
  platform_display_name: string
```
