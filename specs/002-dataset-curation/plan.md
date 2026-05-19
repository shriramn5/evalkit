# Implementation Plan: Dataset Curation with Checks & Tool Traces

**Branch**: `002-dataset-curation` | **Date**: 2026-05-12 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/002-dataset-curation/spec.md`

## Summary

002 extends 001 with three new primitives (columns, checks, tool traces) and renames
"eval sets" → "datasets" to match Trimble Agent Studio terminology. The existing
FastAPI + React + SQLite stack is preserved; no new runtime dependencies.

## Technical Context

**Language/Version**: Python 3.11, Node 18 — unchanged.
**Primary Dependencies**: FastAPI, Pydantic v2, httpx, PyYAML, aiosqlite, bcrypt, React
18, Vite — unchanged. No additions.
**Storage**: SQLite default + Postgres optional — unchanged. Two new tables:
`check_results` (cache) and `datasets` (curated entries). Existing `eval_entries` and
`eval_metadata` tables are preserved read-only; new features use `datasets`.
**Testing**: pytest + TestClient; per-endpoint happy + bad-config tests; ≥ 3
check-engine configurations.
**Target Platform**: Docker Desktop on Linux/macOS/Windows.
**Project Type**: web.
**Performance Goals**: deterministic checks ≤ 50ms per row per check; cache hit
≥ 95% on re-render.
**Constraints**: `docker-compose up` remains the only operator command; zero host
runtime installs; secure-by-default; no credentials in exports.
**Scale/Scope**: single-tenant; thousands of curated entries per dataset; pagination
sized to platform API.

## Constitution Check

Checked against `.specify/memory/constitution.md` v1.0.0.

| Principle | Pass? | Notes |
|---|---|---|
| I. Code Quality (adapter-first, config-driven) | ✅ | New columns/checks/tool-trace primitives all live in config. Check plugins follow the existing adapter pattern. |
| II. Security (secure by default) | ✅ | New routes reuse basic-auth middleware; no credentials in check results or dataset exports. |
| III. UX Consistency | ✅ | Auto-Analyze remains hidden when LLM disabled. Every async action keeps its loading + success/error affordance. |
| IV. Portability | ✅ | No new dependencies. SQLite default preserved. |
| V. Testing standards | ✅ | Each new endpoint ships with happy + bad-config tests; checks engine ships with ≥ 3 config test cases. |

No deviations. Complexity Tracking section empty.

## Project Structure

### Documentation

```text
specs/002-dataset-curation/
├── plan.md              # This file
├── spec.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── columns.md
│   ├── checks.md
│   ├── tool-trace.md
│   ├── analyze.md
│   ├── datasets.md
│   └── config.md        # updated runtime-config shape
└── tasks.md             # /speckit.tasks output
```

### Source Code additions

```text
backend/
├── checks/                       # NEW: deterministic + LLM-judge check engine
│   ├── __init__.py
│   ├── base.py                   # Check ABC, CheckResult dataclass
│   ├── registry.py               # string id → Check class map
│   ├── deterministic/
│   │   ├── error_present.py
│   │   ├── empty_reply.py
│   │   ├── latency.py
│   │   ├── language_match.py
│   │   ├── tool_count.py
│   │   └── response_duplicate.py
│   └── judge/
│       └── expected_response.py  # Azure Claude-backed
├── adapters/
│   ├── columns.py                # NEW: declared-column extractor
│   └── tool_trace.py             # NEW: config-driven tool-call extractor
├── api/
│   ├── checks.py                 # NEW: POST /api/checks/run, GET /api/checks/results
│   ├── datasets.py               # NEW: CRUD + export; replaces eval_sets.py usage
│   └── sessions.py               # UPDATED: returns declared columns + check strip
├── config/
│   └── models.py                 # UPDATED: ColumnConfig, ToolCallConfig, ChecksConfig

frontend/src/
├── components/
│   ├── SessionsTable/
│   │   ├── SessionsTable.jsx     # UPDATED: auto-render columns + check strip
│   │   ├── CheckStatusStrip.jsx  # NEW
│   │   └── columnFilters.jsx     # NEW: per-type filter renderers
│   ├── ReviewPanel/
│   │   ├── ToolTraceTimeline.jsx # NEW
│   │   └── ExpectedToolsEditor.jsx # NEW
│   └── Datasets/                 # NEW: replaces EvalSets
│       ├── DatasetsPage.jsx
│       ├── DatasetBrowser.jsx
│       └── PublishDialog.jsx     # JSON export only for v2
```

### Compatibility

- `backend/api/eval_sets.py` and `backend/adapters/storage/sqlite_adapter.py`'s
  `eval_entries`/`eval_metadata` tables stay. 002's `datasets` table is additive;
  reads against 001 data continue to work.
- The existing YAML config remains valid. New fields (`columns`, `tool_calls`,
  `checks`) are all optional. If absent, 002 behaves like 001.

## Phases (mirror spec user stories)

### Phase A — Dynamic columns (FR-001..FR-004)

1. Extend `config/models.py` with `ColumnConfig` (id, label, path, type, filter).
2. Add `backend/adapters/columns.py` — extract declared columns from a raw row.
3. `GET /api/sessions` returns `columns` metadata (declared list) + `rows` (each with
   `normalized` core fields and `declared` extracted values).
4. Frontend `SessionsTable.jsx` auto-renders columns + `columnFilters.jsx` per type.

### Phase B — Deterministic checks engine (FR-006..FR-008)

1. `backend/checks/base.py` + `registry.py` (Check ABC + id→class map).
2. Six deterministic built-ins under `backend/checks/deterministic/`.
3. `backend/api/checks.py` — `POST /api/checks/run` (body: `{message_ids: [...]}`).
4. SQLite table `check_results` with unique index on `(message_id, check_id, config_hash)`.
5. `sessions.py` merges cached check results into each row response.
6. Frontend `CheckStatusStrip.jsx` + failing-only filter in `SessionsTable`.

### Phase C — Tool-trace capture (FR-005, FR-010)

1. Extend `config/models.py` with `ToolCallConfig` + `ExpectedTools`.
2. `backend/adapters/tool_trace.py` — extract ordered `[{name, input, output, ...}]`.
3. `ToolTraceTimeline.jsx` in review drawer.
4. `ExpectedToolsEditor.jsx` for reviewer-authored expectations.
5. Two new deterministic checks piggyback here: `required_tools_present`,
   `forbidden_tools_absent`.

### Phase D — LLM-judge check (FR-011..FR-012)

1. `backend/checks/judge/expected_response.py` — uses the existing `LLMAdapter`
   (Azure Claude via 001's `azure_anthropic.py`).
2. `POST /api/analyze` evolves into `POST /api/checks/judge` (keeping the old route
   as a thin wrapper for backward compatibility).
3. Structured JSON output validated with Pydantic; malformed → 502.
4. Frontend "Analyze" button (bulk + single) + suggestion pre-fill in drawer.

### Phase E — Datasets (FR-013..FR-016)

1. New SQLite table `datasets` (one row per DatasetEntry, named-set membership as
   JSON array indexed like 001).
2. `backend/api/datasets.py` — CRUD + export-JSON.
3. Frontend `DatasetsPage.jsx` replacing `EvalSetsPage.jsx` (route retained and
   redirects).
4. "Add to dataset" action in row drawer + bulk-add from table selection.

## Key rules

- Backward compatibility: adding a 002 feature must not break a 001 config. Each new
  config field is optional with a sane default.
- Reuse first: no new LLM libraries, no new ORMs, no new build tooling. Everything
  rides on existing deps.
- Cache early: every check writes a result row. Invalidation is by `config_hash`
  changing, never by TTL — reruns are explicit.

## Out of scope for 002 (deferred)

- Direct publish to Trimble Agent Studio (awaits public Test Set import API).
- Multi-reviewer RBAC.
- Regression replay against a live agent.
- Quality-trend dashboards.
