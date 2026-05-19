---
description: "Task list for EvalKit 002 — dataset curation with checks and tool traces"
---

# Tasks: 002 Dataset Curation

**Input**: Design documents from `/specs/002-dataset-curation/`
**Tests**: Included — constitution mandates per-endpoint happy + bad-config tests
and ≥ 3 check-engine configurations.

## Phase A — Dynamic columns (US1)

- [ ] T101 Extend backend/config/models.py with ColumnConfig (id, label, path, type: Literal[string,enum,number,datetime,json,boolean], filter: Literal[substring,equality,range,daterange,none])
- [ ] T102 Extend PlatformConfig: optional columns list + soften schema_map to require only {message_id, user_input, agent_output}; keep the other fields as optional for 001 compatibility
- [ ] T103 [P] Unit tests for relaxed schema_map + columns in backend/tests/unit/test_config_loader.py
- [ ] T104 Implement backend/adapters/columns.py (dotted-path extractor using the same rules as schema_mapper)
- [ ] T105 [P] Unit tests for column extractor (missing path, null, nested, wildcard) in backend/tests/unit/test_columns.py
- [ ] T106 Update backend/api/sessions.py to include rows with `{message_id, user_input, agent_output, declared: {...}}` and return column metadata in the response envelope
- [ ] T107 Update GET /api/config in backend/api/config_route.py to include columns + tool_trace_enabled + checks metadata (no credentials)
- [ ] T108 [P] Integration test: minimal-config render + full-columns render in backend/tests/integration/test_sessions_columns.py
- [ ] T109 Frontend: rewrite SessionsTable.jsx to consume declared columns from /api/config + render a <td> per column with value from row.declared
- [ ] T110 [P] Frontend: columnFilters.jsx with per-type filter widgets (substring input, equality select, number range, daterange, json preview)
- [ ] T111 Frontend: replace hardcoded Filters.jsx with column-driven filter bar that reads types from /api/config

## Phase B — Deterministic checks (US2)

- [ ] T120 Implement backend/checks/base.py (Check ABC, CheckResult dataclass, CheckError)
- [ ] T121 Implement backend/checks/registry.py (register/lookup by type string)
- [ ] T122 [P] Implement error_present in backend/checks/deterministic/error_present.py
- [ ] T123 [P] Implement empty_reply in backend/checks/deterministic/empty_reply.py
- [ ] T124 [P] Implement latency in backend/checks/deterministic/latency.py
- [ ] T125 [P] Implement language_match in backend/checks/deterministic/language_match.py (stdlib heuristic, no new deps; warn if inconclusive)
- [ ] T126 [P] Implement tool_count in backend/checks/deterministic/tool_count.py
- [ ] T127 [P] Implement response_duplicate in backend/checks/deterministic/response_duplicate.py (per-session rolling window)
- [ ] T128 [P] Unit tests for each deterministic check in backend/tests/unit/checks/ (≥ 3 configurations per constitution Principle V)
- [ ] T129 Extend SQLite schema with `check_results` table in backend/adapters/storage/sqlite_adapter.py + Postgres mirror
- [ ] T130 Add storage methods: upsert_check_result, list_check_results(by message_ids[, check_ids])
- [ ] T131 [P] Unit tests for storage check_results in backend/tests/unit/test_storage_sqlite.py
- [ ] T132 Implement POST /api/checks/run + GET /api/checks/results in backend/api/checks.py (auto-runs missing results, returns cached + new)
- [ ] T133 [P] Integration tests for /api/checks/run (cache hit/miss, malformed params) in backend/tests/integration/test_checks_endpoint.py
- [ ] T134 Auto-trigger /api/checks/run on GET /api/sessions when `checks_autorun: true` (default) so the table shows check strips without a second click
- [ ] T135 Frontend CheckStatusStrip.jsx — compact row of icons with hover rationale
- [ ] T136 Frontend failing-only toggle in SessionsTable that hides rows with zero failures

## Phase C — Tool-trace capture (US3)

- [ ] T140 Extend backend/config/models.py with ToolCallConfig and ExpectedTools
- [ ] T141 Implement backend/adapters/tool_trace.py (extracts ordered list per config; supports filter_by + order modes)
- [ ] T142 [P] Unit tests for tool_trace extractor (3 platform-style fixtures) in backend/tests/unit/test_tool_trace.py
- [ ] T143 Include `tool_trace` on every row in GET /api/sessions response
- [ ] T144 [P] Implement required_tools_present in backend/checks/deterministic/required_tools_present.py
- [ ] T145 [P] Implement forbidden_tools_absent in backend/checks/deterministic/forbidden_tools_absent.py
- [ ] T146 [P] Unit tests for required/forbidden tool checks in backend/tests/unit/checks/
- [ ] T147 Frontend ToolTraceTimeline.jsx (ordered list + empty state)
- [ ] T148 Frontend ExpectedToolsEditor.jsx (required[], forbidden[], arg_constraints[], ordered toggle) in the review drawer

## Phase D — LLM-judge check (US4)

- [ ] T160 Implement backend/checks/judge/expected_response.py using the existing LLMAdapter (Azure Claude default)
- [ ] T161 Update backend/api/checks.py with POST /api/checks/judge (body-validated, cache-aware, returns results + side_effects)
- [ ] T162 Backward compat: backend/api/analyze.py becomes a thin wrapper calling /api/checks/judge for a single message id
- [ ] T163 [P] Integration tests for /api/checks/judge: 503 when disabled, 504 on timeout, 502 on parse error, happy path in backend/tests/integration/test_judge_endpoint.py
- [ ] T164 Frontend: Analyze button above the table (bulk for selected rows) — disabled when llm_enabled=false
- [ ] T165 Frontend: Analyze button in the drawer (single row) — pre-fills expected_response + expected_tools from side_effects

## Phase E — Datasets (US5)

- [ ] T180 Extend SQLite schema with `datasets` table in backend/adapters/storage/sqlite_adapter.py + Postgres mirror
- [ ] T181 Implement backend/api/datasets.py — POST entry, PATCH entry, DELETE (soft) entry, GET named list, GET entries, GET export=json
- [ ] T182 Mount datasets router at /api/datasets; keep legacy /api/eval-sets routes responding with a 308 redirect for one release
- [ ] T183 [P] Integration tests for datasets endpoints (CRUD, filters, JSON export shape, no-credentials assertion) in backend/tests/integration/test_datasets_endpoint.py
- [ ] T184 Frontend Datasets page (DatasetsPage.jsx, DatasetBrowser.jsx) replacing EvalSets
- [ ] T185 Frontend "Add to dataset" action in row drawer (single) + bulk from table selection
- [ ] T186 Frontend JSON download via anchor using /api/datasets/{name}/export?format=json

## Polish

- [ ] T200 [P] Update evalkit.config.example.yaml with columns, tool_calls, checks, and judge section (fully commented)
- [ ] T201 [P] README update: link to specs/002-dataset-curation/quickstart.md
- [ ] T202 [P] Add a `checks_autorun: false` escape hatch in config for heavy deterministic checks the operator wants to batch
- [ ] T203 Constitution audit: grep for hardcoded platform names; assert no credentials in /api/config or /api/datasets/*/export responses

## Dependencies & order

- A → B → C → D → E (each phase strictly depends on the previous).
- Within A: T104/T105 and T109/T110 can parallelize after T101–T103.
- Within B: T122–T127 and T128 test suites parallelize; storage task T129 is the serialization point.
- Within C: T144 and T145 parallelize after T141.
- Within D: T160 and T161 serialize; T163 integration tests parallelize with T164/T165.
- Within E: T180 is the serialization point; T181 and T184 then parallelize.
