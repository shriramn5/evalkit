---
description: "Task list for EvalKit 003 — Judge v2 + Eval Set CRUD"
---

# Tasks: 003 Judge v2 + Eval Set CRUD

**Input**: Design documents from `/specs/003-judge-v2-and-eval-sets/`
**Tests**: Included — constitution mandates per-endpoint happy + bad-config tests.

## Phase A — Backend judge v2 + Eval Set CRUD routes (P1)

- [ ] T301 Add `case_type` to `EvalEntry` Pydantic model in [backend/api/datasets.py](../../backend/api/datasets.py); default `'typical'`; allowed `{typical,edge,adversarial,nsfw}`.
- [ ] T302 Add `expected_trajectory: list[ExpectedTrajectoryStep]` to `ReviewerInput` model. Define `ExpectedTrajectoryStep`. Keep legacy `expected_tools` accepted; add a `model_validator` that converts legacy → trajectory if trajectory is empty (FR-004).
- [ ] T303 Extend [backend/adapters/storage/sqlite_adapter.py](../../backend/adapters/storage/sqlite_adapter.py) `SCHEMA` block: idempotent `ALTER TABLE datasets ADD COLUMN case_type TEXT DEFAULT 'typical'` + index. Wrap in try/except `OperationalError` for the case where it already exists.
- [ ] T304 [P] Unit tests for legacy → trajectory conversion in `backend/tests/unit/test_eval_entry_models.py`.
- [ ] T305 Create `backend/checks/judge/rag_detector.py` with the regex per FR-002. Pure function. [P] Unit tests covering retrieve/search/rag/vector/index/knowledge/kb/lookup/query (case-insensitive) + negatives.
- [ ] T306 Refactor [backend/checks/judge/expected_response.py](../../backend/checks/judge/expected_response.py) into `judge_v2.py`: build new system prompt per [plan.md](plan.md), parse the 4 new dimensions, return `JudgeReport` schema per [contracts/judge-v2.md](contracts/judge-v2.md). Truncate trajectory to 30 steps × 500 char output for token guard.
- [ ] T307 [P] Unit tests for `judge_v2`: happy path, RAG present, RAG absent, token-budget guard, schema-mismatch retry.
- [ ] T308 Update [backend/api/checks.py](../../backend/api/checks.py) `checks_judge` to return v2 response shape. Keep `suggested_tool_trace` populated for v1 clients (deprecation path).
- [ ] T309 Create [backend/api/eval_sets.py](../../backend/api/eval_sets.py): mount the same router as datasets under `/api/eval-sets` prefix. Add 3 NEW routes per [contracts/eval-sets.md](contracts/eval-sets.md): `GET/PATCH/DELETE /eval-sets/{name}/entries/{id}`. Mirror the same NEW routes under `/datasets` for parity.
- [ ] T310 Implement `get_dataset_entry`, `update_dataset_entry`, `soft_delete_dataset_entry` in the SQLite adapter. PATCH must reject changes to immutable fields (id, message_id, created_at, reviewer_id) with 422.
- [ ] T311 Wire eval_sets router into [backend/main.py](../../backend/main.py).
- [ ] T312 [P] Integration tests for new CRUD routes in `backend/tests/integration/test_eval_sets_crud.py`: happy path GET, PATCH-then-GET, DELETE-then-GET-404, immutable-field-422, both prefixes return identical bytes.
- [ ] T313 [P] Integration test that legacy POST with `required: [...]` / `forbidden: [...]` saves and round-trips as `expected_trajectory`.

## Phase B — Frontend renames + Summarize/LLM Judge buttons + selector (P1)

- [ ] T320 Add `@dnd-kit/core` and `@dnd-kit/sortable` to [frontend/package.json](../../frontend/package.json).
- [ ] T321 Rename UI strings: "Auto-Analyze selected" → **"Summarize"** in [frontend/src/components/ReviewPanel/EvalSidebar.jsx](../../frontend/src/components/ReviewPanel/EvalSidebar.jsx).
- [ ] T322 Rename "Analyze with AI" → **"LLM Judge"** in [frontend/src/components/ReviewPanel/MessageEvalCard.jsx](../../frontend/src/components/ReviewPanel/MessageEvalCard.jsx).
- [ ] T323 Rename "Dataset" → "Eval Set" everywhere in user-facing UI strings: nav tab in [frontend/src/App.jsx](../../frontend/src/App.jsx), button labels, modal titles, page titles, table headers.
- [ ] T324 Rename component file [frontend/src/components/Datasets/DatasetsPage.jsx](../../frontend/src/components/Datasets/DatasetsPage.jsx) → `frontend/src/components/EvalSets/EvalSetsPage.jsx`. Update all imports.
- [ ] T325 Create [frontend/src/components/EvalSets/EvalSetSelector.jsx](../../frontend/src/components/EvalSets/EvalSetSelector.jsx): multi-select dropdown sourced from `GET /api/eval-sets` with inline "+ Create new…" option. Replaces the comma-separated text input on the eval card.
- [ ] T326 Create [frontend/src/components/ReviewPanel/JudgeReportCard.jsx](../../frontend/src/components/ReviewPanel/JudgeReportCard.jsx): renders the 4 new dimension chips with status pill + score + rationale. Empty/null `rag_quality` collapses gracefully.
- [ ] T327 Create [frontend/src/components/ReviewPanel/ExpectedTrajectory.jsx](../../frontend/src/components/ReviewPanel/ExpectedTrajectory.jsx): drag-reorderable list using `@dnd-kit/sortable`. Step row = drag handle + name input + status pill (clickable cycle) + collapsed args constraint + delete. "+ Add step" appends.
- [ ] T328 Wire `JudgeReportCard` and `ExpectedTrajectory` into `MessageEvalCard.jsx`. Remove the old required/forbidden text inputs. LLM Judge response pre-populates the trajectory.
- [ ] T329 Update API client in [frontend/src/api/client.js](../../frontend/src/api/client.js): add `listEvalSets`, `createEvalSetEntry`, `getEvalSetEntry`, `patchEvalSetEntry`, `deleteEvalSetEntry`. Keep old dataset methods as alias arrows.
- [ ] T330 [P] Frontend grep test (CI): `grep -r "Dataset" frontend/src --include="*.jsx" --include="*.js" | grep -v "// legacy"` → must be empty.

## Phase C — Eval Set Detail page with full CRUD (P2)

- [ ] T340 Create [frontend/src/components/EvalSets/EvalSetDetailPage.jsx](../../frontend/src/components/EvalSets/EvalSetDetailPage.jsx): paginated list of entries; columns for `case_type`, `agent_name`, `label`, judge score, reviewer, created_at; filters for case_type + label.
- [ ] T341 Create [frontend/src/components/EvalSets/ManualEntryModal.jsx](../../frontend/src/components/EvalSets/ManualEntryModal.jsx): minimal form with `user_input` (required), `expected_response` (required), `case_type` (default `'adversarial'`), `agent_name` (optional), `label`, `remarks`. Calls `POST /api/eval-sets/entries`.
- [ ] T342 Wire entry-row click → side panel showing read-only EvalEntry detail; "Edit" button reuses `MessageEvalCard.jsx` in edit mode (pre-populated from `GET /api/eval-sets/{name}/entries/{id}`).
- [ ] T343 Wire "Delete" button → confirm dialog → `DELETE /api/eval-sets/{name}/entries/{id}` → optimistic remove from list.
- [ ] T344 Add route from `EvalSetsPage` row-click to `EvalSetDetailPage` (using simple state-based routing — no router dependency added).
- [ ] T345 [P] Frontend smoke test: open eval set with seeded entries, edit one, delete one, add one manual `case_type=nsfw`, export, verify count and case_type values via the `/api/eval-sets/{name}/export` payload.

## Acceptance gates

- All happy-path FRs (FR-001 through FR-010) covered by at least one passing test.
- Manual smoke: open the SketchUp `act` 👎 row, click LLM Judge, confirm 4 new dimensions render and Expected Trajectory pre-populates with all actual tool calls.
- Manual smoke: type "regression-may" in the new EvalSetSelector for an empty backend, save, confirm the set is created on first entry.
- Manual smoke: open Eval Set Detail page, add an NSFW manual entry, verify it shows up in the list with `case_type=nsfw` chip.
