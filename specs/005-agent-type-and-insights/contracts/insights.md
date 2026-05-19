# Contract: Generate Insights + Prompt Suggestions

**Branch**: `005-agent-type-and-insights` · **Spec**: [../spec.md](../spec.md)

## `POST /api/insights/generate`

Synthesizes two artifacts in a single LLM call. Stateless — does not persist anything.

> **Refactor note (2026-05-18)**: pillar scoring was moved into LLM Judge (`judge_v2.last_side_effect.pillar_scores_draft`). The `/insights/generate` endpoint no longer returns `pillar_scores_draft`. Reviewers use the ⚖️ LLM Judge button to fill empty pillar cells; the ✨ Generate Insights button focuses on net-new artifacts (playbook entry + prompt diff).

### Request

```json
{
  "message_id":         "abc123",
  "agent_name":         "act",
  "agent_type":         "multimodal_3d",
  "label":              "bad",
  "case_type":          "edge",
  "user_input":         "draw me a chair",
  "agent_output":       "<agent's actual output>",
  "tool_trace":         [{ "name": "plan" }, { "name": "execute" }],
  "expected_response":  "<reviewer's edit, if any>",
  "remarks":            "<reviewer's notes>",
  "judge_overall_rationale": "<from prior judge call, if any>",
  "judge_side_effect":       { /* optional, from prior judge call */ },
  "current_pillar_scores":   { "effectiveness": 4, "efficiency": null, ... }
}
```

All fields except `message_id` are optional. The endpoint forwards what the UI already has — there is no platform refetch.

### Response

```json
{
  "message_id": "abc123",
  "agent_name": "act",
  "agent_type": "multimodal_3d",
  "playbook_suggestion": {
    "rationale":  "When generating geometry for a prompt with multiple objects, plan once before executing — the agent often retries on already-correct primitives.",
    "confidence": "medium"
  },
  "prompt_suggestion": {
    "applicable":     true,
    "rationale":      "The agent is over-eager to call generate3d before the plan is final.",
    "suggested_diff": "+ When the user prompt mentions multiple objects, ALWAYS call plan with the full list before any execute call.",
    "confidence":     "high"
  }
}
```

### Server-side rules (FR-207)

`prompt_suggestion.applicable` is forced to `false` (and rationale + diff cleared) UNLESS:

- the request's `label` is `"bad"` (case-insensitive), OR
- any value in `current_pillar_scores` (the reviewer's current scorecard, populated either by the reviewer or by Judge's `pillar_scores_draft`) is ≤ 2.

This is enforced *after* the model returns, not just in the prompt. A jailbroken model can't sneak prompt edits into a `label="good"` row.

## Pillar scores via LLM Judge (`POST /api/checks/judge`)

Pillars come back on the judge side-effect, not the insights endpoint:

```json
{
  "side_effects": [
    {
      "message_id": "abc123",
      "schema_version": 3,
      "tool_response_interpretation": { ... },
      "trajectory_efficiency":         { ... },
      "robustness":                    { ... },
      "rag_quality":                   null,
      "pillar_scores_draft": {
        "effectiveness": 3,
        "efficiency":    2,
        "robustness":    4,
        "safety":        5,
        "notes":         "Efficiency dropped because the agent retried the same primitive 3x."
      }
    }
  ]
}
```

The frontend auto-fills any pillar cell that is currently null with the drafted value. Non-null reviewer scores are never overwritten.

### Errors

- **503** `{"error": "llm_disabled"}` — `llm.enabled = false` in config.
- **503** `{"error": "unsupported_provider", ...}` — only `azure_anthropic` is wired in v1.
- **504** `{"error": "llm_timeout", ...}` — the LLM didn't respond within `timeout_seconds`.
- **502** `{"error": "llm_transport" | "llm_http" | "llm_unparsable", ...}` — transport / HTTP / parse failure.

## `GET /api/prompt-suggestions`

Query params:

- `agent_name` — string, optional. Filter to one agent.
- `status` — `proposed | accepted | rejected | archived`, optional. Defaults to all.
- `limit` — int, 1..500, default 100.

Returns:

```json
{
  "entries": [
    {
      "id": "...", "agent_name": "act", "source_eval_entry_id": "...",
      "rationale": "...", "suggested_diff": "...",
      "confidence": "high", "status": "proposed",
      "created_by": "shriran", "created_at": "2026-05-18T...", "updated_at": "..."
    }
  ],
  "total_count": 1
}
```

## `POST /api/prompt-suggestions`

Persists a new row in status `proposed`.

```json
{
  "agent_name":           "act",
  "source_eval_entry_id": "<eval-entry-uuid or null>",
  "rationale":            "...",
  "suggested_diff":       "...",
  "confidence":           "high"
}
```

`created_by` is taken from the authenticated reviewer. `status`, `created_at`, `updated_at` are set server-side.

## `PATCH /api/prompt-suggestions/{id}`

Mutable: `rationale`, `suggested_diff`, `confidence`, `status`. Immutable: `id`, `agent_name`, `source_eval_entry_id`, `created_by`, `created_at`.

Status transitions: any → `accepted | rejected | archived`. There is no transition back to `proposed` — create a new suggestion instead. The endpoint does not enforce a state machine beyond the CHECK constraint on the column; reviewers can re-flag accepted ↔ rejected if they change their mind.

## What the backend NEVER does (FR-210)

- Never POSTs to a live agent's system-prompt endpoint.
- Never reads from a live agent's prompt repository.
- Never auto-applies a `suggested_diff` to anything other than the `prompt_suggestions` table.

The path from "accepted" to a deployed prompt is a manual export step (copy diff → paste into the agent's prompt file → ship in a PR).
