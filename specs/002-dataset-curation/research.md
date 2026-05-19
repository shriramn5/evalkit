# Research: 002 Dataset Curation

**Feature**: 002-dataset-curation | **Date**: 2026-05-12

## Decision: Column config over rigid schema_map

- **Decision**: Three required mappings (`message_id`, `user_input`, `agent_output`)
  plus a declared `columns: []` list. 001's full `schema_map` becomes legacy-supported.
- **Rationale**: Lowers the floor for a new PM. Avoids per-platform code.
- **Alternatives considered**:
  - Keep the rigid 001 schema: rejected — too many required fields for platforms
    that omit some (e.g., no explicit `user_id`).
  - Full JSONPath/jq: rejected — steeper learning curve than dotted-paths.

## Decision: Independent check results, no composite

- **Decision**: Each check returns `{status, score|null, rationale}`; no aggregate row score.
- **Rationale**: Aggregation hides signal. PMs want to know *which* dimension is
  failing, not an averaged number.
- **Alternatives considered**:
  - Weighted composite score: rejected — weights are political; every user wants
    different weights; hides regressions.

## Decision: Cache keyed by config_hash, no TTL

- **Decision**: `sha256(type + canonical-json(params))` keys the cache. Reruns are
  explicit via the API.
- **Rationale**: TTLs lie — users assume fresh data. Explicit invalidation is honest.

## Decision: Expected tools expressed as required/forbidden/arg_constraints

- **Decision**: Ordered by default is false; `ordered: true` is an opt-in flag.
- **Rationale**: Strict ordering is rare in practice (tools that MUST be in a
  specific order are a tight minority). Over-strict expectations produce noisy false
  positives.
- **Alternatives considered**:
  - Fully expected tool trace (order always matters): rejected per above.
  - Only forbidden tools: rejected — required coverage is a very common check.

## Decision: JSON-only export for v2

- **Decision**: v2 ships JSON export. CSV export and direct Studio publish are
  deferred.
- **Rationale**: Studio's Test Set import format is not public yet. Designing a CSV
  now risks throwing it away.

## Decision: Reuse existing `LLMAdapter` for the judge

- **Decision**: `judge_expected_response` wraps the existing Azure Anthropic adapter.
- **Rationale**: Swapping providers is already a config change. Zero net-new deps.

## Decision: Side-channel output for LLM-judge suggestions

- **Decision**: Judge returns two payloads: cacheable pass/fail + non-cacheable
  `side_effects` (suggested response, suggested trace). The UI stores the suggestion
  in the DatasetEntry at save time, not in the cache.
- **Rationale**: Cache rows stay homogeneous (status/score/rationale). Suggestions
  are part of the curated record, not of the automatic evaluation.

## Decision: Datasets in a new SQLite table, 001 eval_entries preserved

- **Decision**: `datasets` table is additive. `eval_entries` / `eval_metadata` from
  001 remain for read compatibility; 002 code does not write to them.
- **Rationale**: Zero-risk migration; old exports still work.
