# Feature Specification: Dataset Curation with Checks & Tool Traces

**Feature Branch**: `002-dataset-curation`
**Created**: 2026-05-12
**Status**: Draft
**Input**: User description: Turn EvalKit into a dataset-curation front-end for Trimble Agent Studio. PMs connect via a YAML that only requires three fields, watch declared columns auto-render, run deterministic + LLM-judge checks for triage, capture tool traces, and curate goldens (expected response + expected tool calls) that publish as a Test Set.

## Clarifications

### Session 2026-05-12

- Q: Judge agent source? → A: Azure Claude (Anthropic-compatible) passthrough using `AZURE_CLAUDE_*` env/config values; swappable for Trimble Agent Studio judge later via the same `LLMAdapter` interface.
- Q: Where do checks run? → A: **Both.** Deterministic checks run in EvalKit for PM triage during curation. Studio remains authoritative during an evaluation job via its Metric Set.
- Q: Test Set publish format? → A: **Local dataset in SQLite for v2**; export as JSON. A later increment will add a direct publish to Trimble Agent Studio once the import format/API is available. The schema is designed to be projectable to that format without data loss.
- Q: How are tool-call expectations expressed? → A: Per-message reviewer-authored `expected_tools` with three primitives — `required` (names that must appear, order-agnostic by default), `forbidden` (names that must NOT appear), `arg_constraints` (JSON-path predicates on tool input). Optional `ordered: true` flips `required` into a strict-order match.
- Q: Scoring shape? → A: No composite single score. Each check is an independent result `{status: pass|fail|warn, score: 1-5|null, rationale: str}`. Aggregates are computed at the dataset level, not the row level.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Minimal config surfaces real data (Priority: P1) 🎯 MVP

A PM points EvalKit at a platform messages API by editing `evalkit.config.yaml`. The config requires only three message mappings: `message_id`, `user_input`, `agent_output`. Additional columns (agent name, model, latency, feedback score, arbitrary JSON fields) are declared under `columns:` with a path + display label + type + filter hint. The UI auto-renders a table with all declared columns and a type-appropriate filter for each, plus a free-text search over user_input and agent_output.

**Why this priority**: This is the foundation. Today's spec requires a full `schema_map`; a PM whose platform has unusual field names has to wrestle the YAML. Lowering this floor unlocks every downstream feature.

**Independent Test**: Create two configs — one with only the three required mappings, one with eight declared columns of mixed types (string, datetime, number, enum, json). Confirm both render; filters work per type; required-field failures produce a clear error.

**Acceptance Scenarios**:

1. **Given** a minimal config (only the 3 required mappings), **when** the PM opens the UI, **then** the table renders with those 3 columns plus auto-generated filters.
2. **Given** a config with declared `columns` of mixed types, **when** filters are applied, **then** each filter behaves according to its declared type (date-range for datetime, equality for enum, substring for string, numeric range for number).
3. **Given** an invalid column `path` that doesn't exist in the API response, **when** the config loads, **then** the column renders as `—` and a one-time warning banner lists the offending column ids.

---

### User Story 2 — Deterministic checks run on load (Priority: P1)

The moment a page of rows loads, EvalKit runs a configurable set of deterministic checks (no LLM, no network beyond the platform API). Each row shows a compact status strip: one icon per check. A failing-only filter hides rows where every enabled check passes. Checks are cached per `(message_id, check_id, config_hash)` so re-rendering is free.

**Why this priority**: This delivers immediate PM value with zero LLM cost. It surfaces the problems that are already in the data (errors in response, empty replies, high latency, language mismatch).

**Independent Test**: With the six built-in deterministic checks enabled and a known bad row (error JSON in response), confirm the check strip shows a failure and the failing-only filter isolates the row.

**Acceptance Scenarios**:

1. **Given** a row whose `agent_output` contains `{"error": ...}`, **when** the page loads, **then** the `error_present` check fails and the status strip shows a red icon with a tooltip containing the rationale.
2. **Given** checks cached for a row, **when** the PM re-opens the page, **then** no new check execution occurs (verified by identical response time under a debug flag).
3. **Given** a user turn in one language and agent turn in another, **when** the `language_match` check runs, **then** it fails with rationale `user=es agent=en` (or similar).

---

### User Story 3 — Tool-trace capture & display (Priority: P1)

The config `tool_calls:` block tells EvalKit how to extract an ordered list of tool invocations from each row (name, input, output, status, order). The row detail drawer renders the trace as a numbered timeline. Deterministic checks can now reference tool names/counts; reviewers can also author `expected_tools` at curation time.

**Why this priority**: Without this, tool-based agents (SketchUp's `act`, `ruby`, `viewport_suggestions`) are effectively black boxes. Tool traces are the primary signal PMs want to see.

**Independent Test**: With a config pointing at a row known to call N tools, confirm the drawer shows exactly N steps, in chronological order, with input/output visible.

**Acceptance Scenarios**:

1. **Given** a row with 3 tool invocations, **when** the drawer opens, **then** the trace lists 3 steps numbered 1–3 in chronological order, each showing name + input + output.
2. **Given** a row that made zero tool calls, **when** the drawer opens, **then** the timeline shows an explicit "No tool calls" state, not an empty container.

---

### User Story 4 — LLM judge drafts an expected response (Priority: P2)

An "Analyze" button is available above the table (bulk for selected rows) and inside the row drawer (single row). Clicking it calls the configured judge (Azure Claude today, Trimble Agent Studio judge later via the same interface) with:

- full session context,
- the specific row being judged,
- captured tool trace,
- reviewer's authored `expected_tools` if present.

The judge returns `suggested_expected_response`, `suggested_tool_trace`, and a set of LLM-judged check results with rationale. Suggestions pre-fill reviewer-editable fields in the drawer.

**Why this priority**: Accelerates the "write the golden" step. Critical for scale but not strictly required for MVP — P1 stories already let a PM curate manually.

**Independent Test**: With the judge configured and a known row, click Analyze. Confirm a suggested response appears within the timeout, is editable, and editing it does not re-call the judge.

**Acceptance Scenarios**:

1. **Given** the judge is configured and reachable, **when** the PM clicks Analyze on a row, **then** suggested fields populate within the judge's configured timeout and are fully editable.
2. **Given** the PM edits the suggested response, **when** they save, **then** the saved entry records both the reviewer-edited text and the original suggestion (for audit), and the `llm_suggestion.edited_by_reviewer: true` flag is set.
3. **Given** the judge times out or errors, **when** the failure surfaces, **then** the drawer shows a clear error identifying the provider + error, and the PM can continue to author manually.

---

### User Story 5 — Curate dataset + export (Priority: P2)

From any row's drawer or by bulk-selecting rows, the PM adds entries to a named **dataset** (renamed from "eval set" to match Trimble Studio terminology). Each dataset entry carries: the normalized message, captured tool trace, reviewer-authored `expected_response`, `expected_tools`, label, remarks, and a snapshot of the latest check results. Datasets are listable, filterable by label/agent/check-status, and exportable as JSON.

**Why this priority**: Export is what closes the loop — the PM can hand the JSON to Studio today (manual upload) and later EvalKit will publish directly.

**Independent Test**: Curate a dataset of 5 entries across mixed agents, export as JSON, verify every entry has the documented fields and no credentials.

**Acceptance Scenarios**:

1. **Given** saved entries in a dataset, **when** the PM exports as JSON, **then** the file contains one object per entry with normalized message, tool trace, expected response, expected tools, label, remarks, and captured check snapshot.
2. **Given** the export is complete, **when** the PM inspects the file, **then** no credentials (API keys, bearer tokens) appear anywhere in the output.

---

### Edge Cases

- A column's declared `path` returns `null` for some rows and a value for others → render `—` for null, value for others; no check failure implied.
- Tool trace config declares an ordered list path that is absent on some rows → drawer shows "No tool calls"; no check failure implied.
- Deterministic check timeout (shouldn't happen — all local): if a check throws, mark it as `warn` with the exception message as rationale; other checks still run.
- LLM judge returns malformed JSON → the analyze route surfaces a clear 502 with `provider=azure_anthropic` and `parse_error` details; drawer stays usable.
- Reviewer removes a row from a dataset → entry is soft-deleted (kept in storage, not in exports) so undo is possible in the session.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Config MUST require only three message mappings: `message_id`, `user_input`, `agent_output`. All other fields (agent name, timestamp, model, user_id, etc.) become optional declared columns.
- **FR-002**: Config MUST accept a `columns: [{id, label, path, type, filter}]` list; `type` in `{string, enum, number, datetime, json, boolean}`; `filter` in `{substring, equality, range, daterange, none}`.
- **FR-003**: The UI MUST auto-render declared columns and produce a filter per column matching its declared type.
- **FR-004**: The UI MUST provide free-text search over `user_input` and `agent_output` independent of declared filters.
- **FR-005**: Config MUST accept a `tool_calls: {path, name_field, input_field, output_field, status_field, order_field}` block to extract an ordered tool trace per row.
- **FR-006**: Config MUST accept a `checks: [{id, type, params}]` list. Built-in deterministic check types MUST include: `error_present`, `empty_reply`, `latency`, `language_match`, `tool_count`, `response_duplicate`.
- **FR-007**: Deterministic checks MUST run automatically on page load, produce a result per `(row, check)` with `{status, score|null, rationale, duration_ms}`, and cache results keyed by `(message_id, check_id, config_hash)`.
- **FR-008**: The table MUST display a compact check-status strip per row summarizing check results at a glance; a failing-only filter MUST hide rows where all enabled checks pass.
- **FR-009**: A row drawer MUST display the normalized message, tool trace, all check results with rationale, and reviewer-editable `expected_response` and `expected_tools` fields.
- **FR-010**: `expected_tools` MUST support `required: [name]`, `forbidden: [name]`, `arg_constraints: [{tool, path, op, value}]`, and an optional `ordered: true` flag for strict ordering of `required`.
- **FR-011**: LLM-judge checks MUST run only on explicit reviewer action (Analyze button); MUST surface timeout + provider error distinctly; MUST be cached like deterministic checks.
- **FR-012**: The judge prompt MUST include: session context, target row, tool trace, and `expected_tools` if present. The expected shape of the judge response MUST be a single JSON object that the backend validates.
- **FR-013**: Dataset entries MUST carry the normalized message, captured tool trace, reviewer-authored fields, check snapshot, reviewer id, and timestamps. JSON export MUST be lossless wrt these fields.
- **FR-014**: Credentials MUST NEVER appear in any dataset export or UI response.
- **FR-015**: All new routes MUST be protected by basic auth when `auth.enabled: true` (unchanged from 001).
- **FR-016**: The existing 001 eval-entry model MUST be preserved; 002 dataset entries are a superset stored in a new table so existing entries are still readable.

### Key Entities

- **Column**: `{id, label, path, type, filter}`. A user-declared mapping from raw-message JSON to a display column.
- **ToolCall**: `{name, input, output, status, order, started_at?, ended_at?}`. Extracted via `tool_calls` config.
- **CheckDefinition**: `{id, type, params, applies_to?}`. Declares a check and optionally restricts it to certain agent names.
- **CheckResult**: `{check_id, message_id, status, score|null, rationale, duration_ms, produced_at}`. Cached by `(message_id, check_id, config_hash)`.
- **ExpectedTools**: `{required: [], forbidden: [], arg_constraints: [], ordered: bool}`.
- **DatasetEntry**: normalized message + tool trace + `{expected_response, expected_tools, label, remarks}` + `check_snapshot` + `{reviewer_id, created_at, updated_at}` + `dataset_names: []`.
- **Dataset**: a named bucket of DatasetEntries (was: EvalSet in 001; renamed).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A new PM can go from empty config to a rendered table with filters in ≤ 5 minutes, declaring only 3 required mappings + 3 optional columns.
- **SC-002**: Deterministic checks run in ≤ 50 ms per row end-to-end; cache hit ratio ≥ 95% on re-page load.
- **SC-003**: LLM-judge analyze returns first suggestions within its configured timeout or surfaces a clear provider error; no partial-render.
- **SC-004**: Dataset JSON export is parseable by standard tooling and contains exactly the documented field set; no credentials appear.
- **SC-005**: Tool-trace drawer renders correctly for rows with 0, 1, and N (≥ 5) tool calls.
- **SC-006**: Auth on 100% of non-health-check routes by default; disabled mode requires explicit flag + banner + startup warn (unchanged from 001).

## Assumptions

- Trimble Agent Studio's Test Set import format is not yet public; EvalKit's dataset JSON is shaped as a superset that will project losslessly to Studio's format when documented.
- Azure Claude's Anthropic-compatible `/anthropic/v1/messages` endpoint is the judge for v2; swap is a one-line config change.
- Secondary APIs for enrichment (feedback, step-level data) are still fetched via the existing `platform.enrichment` block from 001.
- A single-tenant deployment is sufficient; multi-user RBAC remains out of scope.
