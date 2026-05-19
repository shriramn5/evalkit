---
description: "Task list for EvalKit (feature 001-evalkit)"
---

# Tasks: EvalKit

**Input**: Design documents from `/specs/001-evalkit/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Tests ARE included — the constitution mandates per-endpoint happy/bad-config
tests and ≥3 schema-mapper configurations.

**Organization**: Tasks are grouped by user story (US1–US4) for independent delivery.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Create repository structure per plan.md in the repo root (backend/, frontend/, specs/, top-level Dockerfiles, docker-compose.yml skeleton)
- [X] T002 Initialize backend Python project in backend/requirements.txt (FastAPI, Uvicorn, Pydantic v2, httpx, PyYAML, aiosqlite, asyncpg, bcrypt, pytest, pytest-asyncio)
- [X] T003 [P] Initialize frontend project in frontend/package.json and frontend/vite.config.js (React 18 + Vite, dev proxy for /api/* → backend:8000)
- [X] T004 [P] Write evalkit.config.example.yaml with inline comments for every field per data-model.md
- [X] T005 [P] Configure backend linting/formatting in backend/pyproject.toml (ruff + black)
- [X] T006 [P] Configure frontend linting/formatting in frontend/.eslintrc.json + frontend/.prettierrc

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T007 Implement Pydantic config schema in backend/config/models.py (Config, PlatformConfig, AuthConfig, PaginationConfig, SchemaMap, EnrichmentConfig, StorageConfig, LLMConfig, AuthUserConfig)
- [X] T008 Implement config loader in backend/config/config_loader.py (load YAML from path in EVALKIT_CONFIG or default /app/evalkit.config.yaml; validate with Pydantic; raise with field path on failure)
- [X] T009 [P] Unit tests for config loader in backend/tests/unit/test_config_loader.py (happy path + at least one bad-config error per mandatory field)
- [X] T010 Implement basic auth middleware + dependency in backend/api/auth.py (bcrypt verify; skip /api/health; WARN log + banner flag when auth.enabled=false)
- [X] T011 [P] Unit tests for auth in backend/tests/unit/test_auth.py (valid creds, invalid creds, disabled mode, health bypass)
- [X] T012 Implement FastAPI app factory in backend/main.py (mount routers, attach auth dependency, serve frontend/dist in prod mode, emit startup log lines)
- [X] T013 Implement abstract StorageAdapter in backend/adapters/storage/base.py (create_entry, update_entry, get_entry, list_entries, list_eval_sets, export_set_json, export_set_csv)
- [X] T014 Implement SQLite storage adapter in backend/adapters/storage/sqlite_adapter.py with schema bootstrap per data-model.md
- [X] T015 [P] Unit tests for SQLite adapter in backend/tests/unit/test_storage_sqlite.py (round-trip, filter, export)
- [X] T016 [P] Implement Postgres storage adapter in backend/adapters/storage/postgres_adapter.py (feature-parity with SQLite adapter; connection via asyncpg)
- [X] T017 Implement health route in backend/api/health.py (GET /api/health, open; respond per contracts/health.md)
- [X] T018 Implement runtime config route in backend/api/config_route.py (GET /api/config; never returns credentials)
- [X] T019 [P] Integration test for health + config routes in backend/tests/integration/test_config_endpoint.py

**Checkpoint**: Foundation ready — US1–US4 can begin.

## Phase 3: User Story 1 — Connect platform and browse sessions (Priority: P1) 🎯 MVP

**Goal**: YAML-configured ingest + paginated, filterable sessions table.

**Independent Test**: Point config at a stub platform server; verify rows render,
pagination works, filters narrow results, schema map is applied correctly.

### Tests for US1

- [X] T020 [P] [US1] Schema mapper unit tests in backend/tests/unit/test_schema_mapper.py with ≥3 distinct platform configurations (different auth, pagination, field names) per constitution Principle V
- [ ] T021 [P] [US1] Message adapter unit tests in backend/tests/unit/test_message_adapter.py (bearer, api_key, basic, cookie auth; offset/page/cursor/next_url pagination; timeout path surfaces config field name)
- [ ] T022 [P] [US1] Integration test GET /api/sessions happy path + bad-config in backend/tests/integration/test_sessions_endpoint.py
- [ ] T023 [P] [US1] Integration test GET /api/sessions/{id} in backend/tests/integration/test_sessions_endpoint.py
- [ ] T024 [P] [US1] Integration test GET /api/attachments allow-list in backend/tests/integration/test_attachments_endpoint.py

### Implementation for US1

- [X] T025 [P] [US1] Implement schema mapper in backend/adapters/schema_mapper.py (dotted-path extractor, output_type literal/infer, metadata passthrough, row-skip warnings)
- [X] T026 [P] [US1] Implement message adapter in backend/adapters/message_adapter.py (async httpx client, auth+pagination configurable per research.md, explicit timeout + field-identified errors)
- [X] T027 [US1] Implement optional enrichment joins in backend/adapters/message_adapter.py (per-row async calls, on_failure warn|skip per config)
- [X] T028 [US1] Implement sessions router in backend/api/sessions.py (GET /api/sessions, GET /api/sessions/{id}, GET /api/attachments with allow-list enforcement)
- [X] T029 [P] [US1] Implement frontend API client in frontend/src/api/client.js (fetch wrapper injecting Basic auth, loading-state hooks, error normalization)
- [X] T030 [P] [US1] Implement runtime config fetch in frontend/src/config.js (GET /api/config; expose platform_name, llm_enabled, storage_provider, auth_enabled)
- [X] T031 [US1] Implement SessionsTable component tree in frontend/src/components/SessionsTable/ (SessionsTable.jsx, Filters.jsx, Pagination.jsx; filters for agent, date range, user_id, free text)
- [X] T032 [US1] Wire SessionsTable into App shell in frontend/src/App.jsx + frontend/src/main.jsx

**Checkpoint**: US1 delivers a working MVP (browse real platform data through EvalKit).

## Phase 4: User Story 2 — Review & annotate (Priority: P1)

**Goal**: Reviewers open a session, select messages, fill rubrics, and save per-message
eval entries with partial-progress safety.

**Independent Test**: Open a known mixed-output session, select two messages, fill
rubrics (text + image or 3D), save, restart stack, reload, confirm persistence.

### Tests for US2

- [X] T033 [P] [US2] Integration test POST /api/evals happy path + 400 bad rubric in backend/tests/integration/test_evals_endpoint.py
- [X] T034 [P] [US2] Integration test PATCH /api/evals/{id} + immutable fields in backend/tests/integration/test_evals_endpoint.py
- [ ] T035 [P] [US2] Integration test GET /api/evals filters in backend/tests/integration/test_evals_endpoint.py

### Implementation for US2

- [X] T036 [P] [US2] Implement evals router in backend/api/evals.py (POST, PATCH, GET list, GET by id; Pydantic models for per-output-type rubric validation; reviewer_id from auth)
- [X] T037 [P] [US2] Implement ReviewPanel component tree in frontend/src/components/ReviewPanel/ (ReviewPanel.jsx, SessionConversation.jsx rendering text/image/3D turns + attachments, EvalSidebar.jsx, MessageEvalCard.jsx with rubric fields matching output_type)
- [X] T038 [US2] Wire ReviewPanel to open on sessions-table row click; local selection state per-message; per-message save calls POST/PATCH /api/evals with loading + success/error affordances
- [X] T039 [US2] Add AuthBanner component in frontend/src/components/AuthBanner.jsx; render persistently when /api/config reports auth_enabled=false

**Checkpoint**: US1 + US2 deliver the core annotation workflow without LLM assistance.

## Phase 5: User Story 3 — Auto-Analyze (Priority: P2)

**Goal**: When LLM is enabled, one click sends selected messages to the LLM and
pre-fills reviewer-editable suggestions.

**Independent Test**: With `llm.enabled: true` and a stub adapter returning a fixed
payload, click Auto-Analyze; confirm suggestions populate and remain editable; with
`llm.enabled: false`, confirm the button is absent.

### Tests for US3

- [X] T040 [P] [US3] Integration test POST /api/analyze happy path + 503 llm_disabled in backend/tests/integration/test_analyze_endpoint.py
- [ ] T041 [P] [US3] Integration test POST /api/analyze 504 on adapter timeout in backend/tests/integration/test_analyze_endpoint.py
- [ ] T042 [P] [US3] LLM adapter unit tests in backend/tests/unit/test_llm_adapters.py (azure_anthropic, openai, ollama — mock httpx, assert no credentials logged)

### Implementation for US3

- [X] T043 [P] [US3] Implement abstract LLMAdapter in backend/llm/base.py (analyze(messages, system_prompt) -> LLMAnalyzeResponse)
- [X] T044 [P] [US3] Implement azure_anthropic adapter in backend/llm/azure_anthropic.py
- [X] T045 [P] [US3] Implement openai adapter in backend/llm/openai_adapter.py
- [X] T046 [P] [US3] Implement ollama adapter in backend/llm/ollama_adapter.py
- [X] T047 [US3] Implement analyze router in backend/api/analyze.py (POST /api/analyze; 503 when llm.enabled=false; 504 on provider timeout; 502 on provider error)
- [X] T048 [US3] Add Auto-Analyze button + loading state to MessageEvalCard / EvalSidebar in frontend/src/components/ReviewPanel/; hide button entirely when /api/config.llm_enabled=false

**Checkpoint**: US1 + US2 + US3 deliver the full single-reviewer flow.

## Phase 6: User Story 4 — Eval sets & export (Priority: P2)

**Goal**: Users list saved entries by eval set and export in JSON or DPO CSV.

**Independent Test**: Create a set with three entries covering different output types;
export as JSON and as CSV; confirm outputs match contracts/eval-sets.md.

### Tests for US4

- [ ] T049 [P] [US4] Integration test GET /api/eval-sets in backend/tests/integration/test_eval_sets_endpoint.py
- [ ] T050 [P] [US4] Integration test GET /api/eval-sets/{name}/export?format=json in backend/tests/integration/test_eval_sets_endpoint.py
- [ ] T051 [P] [US4] Integration test GET /api/eval-sets/{name}/export?format=csv (verify DPO columns) in backend/tests/integration/test_eval_sets_endpoint.py

### Implementation for US4

- [X] T052 [P] [US4] Implement eval-sets router in backend/api/eval_sets.py (list sets, JSON export stream, CSV export stream per contracts)
- [X] T053 [P] [US4] Implement EvalSets page in frontend/src/components/EvalSets/EvalSetsPage.jsx + EvalSetBrowser.jsx (list, filter by label/agent)
- [X] T054 [US4] Implement ExportDialog in frontend/src/components/EvalSets/ExportDialog.jsx with format selection and download trigger

**Checkpoint**: All four user stories are independently functional.

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T055 [P] Write Dockerfile.backend (python:3.11-slim, install requirements, copy backend/, copy frontend/dist into /app/static, expose 8000)
- [X] T056 [P] Write Dockerfile.frontend (node:18-alpine build stage + static serve or dev Vite serve; wire vite dev-proxy to backend)
- [X] T057 Finalize docker-compose.yml (backend + frontend services, evalkit_data named volume, evalkit.config.yaml bind-mount read-only) per plan.md
- [X] T058 [P] Expand evalkit.config.example.yaml comments covering all schema-map, auth, pagination, enrichment, storage, llm, and auth.users variations
- [X] T059 [P] Update README at repo root with quickstart pointing at specs/001-evalkit/quickstart.md
- [X] T060 [P] Add .gitignore, .dockerignore entries (evalkit.config.yaml, data/, __pycache__/, node_modules/, dist/, .env*)
- [X] T061 Verify constitution compliance: grep for hardcoded platform names in backend/; confirm no credentials appear in logs or response bodies in integration tests
- [ ] T062 Run the manual smoke-test checklist from specs/001-evalkit/quickstart.md end-to-end

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 Setup** → no deps.
- **Phase 2 Foundational** → depends on Phase 1; blocks Phase 3+.
- **Phase 3 US1** → depends on Phase 2.
- **Phase 4 US2** → depends on Phase 2; may proceed in parallel with US1 after Phase 2 (distinct files).
- **Phase 5 US3** → depends on Phase 2 and US2 (Auto-Analyze populates rubric fields defined in US2 components).
- **Phase 6 US4** → depends on Phase 2 and US2 (needs saved entries to export).
- **Phase 7 Polish** → depends on all user stories being complete.

### Parallel Opportunities

- Setup T003, T004, T005, T006 can run in parallel.
- Foundational T009, T011, T015, T016, T019 can run in parallel (distinct files).
- Within US1: T020–T024 (tests) and T025, T026, T029, T030 (implementation in distinct files) are parallelizable.
- US2, US3, US4 implementation tasks across distinct files are parallelizable.

## Implementation Strategy

### MVP First (US1)

1. Phase 1 Setup → Phase 2 Foundational → Phase 3 US1.
2. Stop & validate: sessions table renders real platform data; schema-mapper tests pass for three platform configs.
3. Deploy/demo.

### Incremental Delivery

1. Add US2 → full single-reviewer annotation flow. Deploy/demo.
2. Add US3 → Auto-Analyze (still optional at runtime). Deploy/demo.
3. Add US4 → export. Deploy/demo.
4. Polish (Phase 7): container build hardening, docs, final audit.

## Notes

- `[P]` tasks = different files, no dependencies.
- Every API handler task ships with both a happy-path and bad-config test per constitution Principle V.
- Schema mapper MUST be tested with ≥3 distinct platform configurations (T020).
- Auto-Analyze UI MUST be entirely absent when `llm.enabled: false` (T048 + contract test T040).
- Auth-disabled banner MUST appear whenever `/api/config.auth_enabled=false` (T039).
- Commit after each task or logical group.
