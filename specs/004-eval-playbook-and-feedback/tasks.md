---
description: "Task list for EvalKit 004 — Eval Playbook + Feedback"
---

# Tasks: 004 Eval Playbook + Feedback

**Input**: Design documents from `/specs/004-eval-playbook-and-feedback/`
**Tests**: Included.

## Phase D — Feedback config + enrichment wiring + 2 new feedback checks (P1)

- [ ] T401 Add `RatingScale` and `FeedbackMapping` Pydantic models to [backend/config/models.py](../../backend/config/models.py). Wire `FeedbackMapping` onto `PlatformConfig`. Add `model_validator` requiring at least one of `rating_field` / `thumbs_field`.
- [ ] T402 Tighten existing `EnrichmentJoin` model: add `auth`, `fields`, `on_failure`, `cache_ttl` per [contracts/enrichment.md](contracts/enrichment.md). Keep back-compat for the simpler 002-era shape.
- [ ] T403 [P] Unit tests for the new config models (3 valid configs + 3 invalid) in `backend/tests/unit/test_feedback_mapping.py`.
- [ ] T404 Implement enrichment fetcher in [backend/adapters/message_adapter.py](../../backend/adapters/message_adapter.py): async `gather` (concurrency 8), in-process TTL+LRU cache, on_failure policy, merge into `raw_message.metadata[<join.name>]`.
- [ ] T405 [P] Unit tests for the enricher: cache hit/miss, retry, hard_fail propagates, skip drops row, warn keeps row with null fields.
- [ ] T406 Create [backend/adapters/feedback.py](../../backend/adapters/feedback.py) with `Feedback` dataclass + `resolve_feedback(row, mapping)` helper. [P] unit tests covering positive/negative/null scenarios across all signal combinations.
- [ ] T407 Update [backend/api/sessions.py](../../backend/api/sessions.py) to attach `row["feedback"] = resolve_feedback(...).to_dict()` to each row when `cfg.platform.feedback_mapping` is set; otherwise `null`.
- [ ] T408 Create `backend/checks/deterministic/negative_feedback_present.py` and `positive_feedback_present.py`. Both auto-register conditionally on `feedback_mapping` being non-null in config.
- [ ] T409 Update [backend/checks/registry.py](../../backend/checks/registry.py) to support conditional registration. [P] unit test that the two feedback checks are absent from registry when `feedback_mapping` is None.
- [ ] T410 Update [backend/api/config_route.py](../../backend/api/config_route.py) to expose `feedback_enabled: bool` and `feedback_thresholds`.
- [ ] T411 [P] Integration test: stub server returns `{rating: 2, comment: "x"}`; configure enrichment + mapping; assert sessions row has `feedback.is_negative == true` and `negative_feedback_present` check fires `status=warn`.
- [ ] T412 [P] Integration test for FR-112: with `feedback_mapping` absent, sessions return `feedback: null` and the two new checks are not in `GET /api/config.checks`.

## Phase E — Frontend feedback flows (P1)

- [ ] T420 Update [frontend/src/config.js](../../frontend/src/config.js) to surface `feedback_enabled` and thresholds on `getRuntimeConfig()`.
- [ ] T421 Add a feedback column to [frontend/src/components/SessionsTable/SessionsTable.jsx](../../frontend/src/components/SessionsTable/SessionsTable.jsx). Renders 👍 / 👎 / "—". Hidden when `!feedback_enabled`.
- [ ] T422 In [frontend/src/components/ReviewPanel/ReviewPanel.jsx](../../frontend/src/components/ReviewPanel/ReviewPanel.jsx), on first open of a row with `feedback.is_negative === true`, fire `POST /api/checks/judge` and stream the result into the eval card. Show a "Judging…" spinner. Deduplicate via the existing check_results cache server-side.
- [ ] T423 In `MessageEvalCard.jsx`, when opening a row with `feedback.is_positive === true`, pre-check the EvalSetSelector (use the user's last-saved set name from localStorage), set `case_type='typical'`, `label='good'`, `expected_response = JSON.stringify(agent_output) | agent_output` verbatim.
- [ ] T424 [P] Frontend smoke test: load mock data with one 👍 row and one 👎 row, open each, confirm the expected UI states.
- [ ] T425 [P] Frontend smoke test for feature-flag-off: when `feedback_enabled === false`, the SessionsTable feedback column is absent and ReviewPanel does not auto-fire judge.

## Phase F — Eval Playbook table + API + page + judge prompt injection (P1)

- [ ] T430 Add `playbook_entries` table to [backend/adapters/storage/sqlite_adapter.py](../../backend/adapters/storage/sqlite_adapter.py) `SCHEMA` (idempotent CREATE TABLE IF NOT EXISTS).
- [ ] T431 Implement `create_playbook_entry`, `list_playbook_entries`, `get_playbook_entry`, `update_playbook_entry`, `archive_playbook_entry` in the SQLite adapter.
- [ ] T432 Create [backend/api/eval_playbook.py](../../backend/api/eval_playbook.py) with the routes from [contracts/eval-playbook.md](contracts/eval-playbook.md): `GET/POST /entries`, `PATCH/DELETE /entries/{id}`, `GET /preview`.
- [ ] T433 [P] Integration tests for all 5 routes in `backend/tests/integration/test_eval_playbook.py`.
- [ ] T434 Extend [backend/api/datasets.py](../../backend/api/datasets.py) `EvalEntryCreate` model with `playbook_capture: bool = False` and `playbook_confidence: Optional[Literal['high','medium','low']] = None`. After dataset insert, conditionally insert into playbook (same transaction); response gains `playbook_entry_id`.
- [ ] T435 [P] Integration test: POST entry with `label='bad'` and `playbook_capture=true` → response includes `playbook_entry_id` AND `GET /api/eval-playbook/entries?agent_name=...` returns the new entry.
- [ ] T436 Create [backend/playbook.py](../../backend/playbook.py): pure helpers — `build_playbook_section(agent_name, max_tokens=1500)` per FR-105. Use `tiktoken.get_encoding("cl100k_base")` for budgeting.
- [ ] T437 Add `tiktoken` to [backend/requirements.txt](../../backend/requirements.txt).
- [ ] T438 [P] Unit tests for `build_playbook_section`: 0 entries → empty; 50 entries → ≤ 1500 tokens; archived excluded; ordering by (confidence, created_at).
- [ ] T439 Update [backend/checks/judge/judge_v2.py](../../backend/checks/judge/judge_v2.py) to prepend the playbook section to the system prompt when `agent_name` is non-null. Token guard: total prompt < 8k.
- [ ] T440 [P] Integration test: seed 3 playbook entries for `act`; run judge on a fresh `act` row; confirm the entries appear in the prompt (mock the LLM and assert prompt content).
- [ ] T441 Create [frontend/src/components/EvalPlaybook/EvalPlaybookPage.jsx](../../frontend/src/components/EvalPlaybook/EvalPlaybookPage.jsx): per-agent dropdown, list of entries with confidence pill / model_version chip / source link, row actions (edit, archive). Routed from a new top nav tab "Playbook".
- [ ] T442 Add the "Add this rationale to Eval Playbook" checkbox to [MessageEvalCard.jsx](../../frontend/src/components/ReviewPanel/MessageEvalCard.jsx). Auto-checked when `label === 'bad'` (FR-103). Wired to `playbook_capture` in the POST body.
- [ ] T443 Update [frontend/src/api/client.js](../../frontend/src/api/client.js) with playbook methods: `listPlaybookEntries`, `createPlaybookEntry`, `patchPlaybookEntry`, `archivePlaybookEntry`, `previewPlaybookSection`.
- [ ] T444 [P] Frontend smoke test: save a `label='bad'` entry with checkbox → assert toast confirms playbook entry created; open Playbook page → see it.

## Acceptance gates

- All FR-101 through FR-112 covered by at least one passing test.
- Manual smoke: SketchUp config (no `feedback_mapping`) loads cleanly with zero errors and zero new UI elements.
- Manual smoke: Stub-fed feedback config shows feedback column, `negative_feedback_present` triggers, auto-judge fires.
- Manual smoke: Save 3 bad-label entries with playbook_capture; run judge on a new `act` row; observe playbook section in the prompt (verified via `GET /api/eval-playbook/preview`).
