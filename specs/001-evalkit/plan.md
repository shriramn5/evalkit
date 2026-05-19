# Implementation Plan: EvalKit

**Branch**: `001-evalkit` | **Date**: 2026-05-12 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-evalkit/spec.md`

## Summary

EvalKit is a self-hosted tool that ingests conversational-AI logs from any platform
via a YAML-configured HTTP adapter, lets reviewers annotate selected messages using
output-type-aware rubrics, and produces exportable eval sets. The stack is a
Python/FastAPI backend plus a React/Vite frontend, packaged as a two-service Docker
Compose deployment with SQLite default storage and optional Postgres.

## Technical Context

**Language/Version**: Python 3.11 (backend), Node 18 (frontend build)
**Primary Dependencies**: FastAPI, Uvicorn, Pydantic v2, httpx, PyYAML, aiosqlite,
asyncpg (optional), React 18, Vite
**Storage**: SQLite (default, file in Docker volume); Postgres 14+ (optional)
**Testing**: pytest + pytest-asyncio + httpx TestClient (backend);
Vitest + React Testing Library (frontend)
**Target Platform**: Docker Desktop on Linux/macOS/Windows; containers run Linux
**Project Type**: web (backend + frontend)
**Performance Goals**: Sessions table first paint ≤ 3s with a 25-row page; eval save
round-trip ≤ 2s p95; Auto-Analyze round-trip bounded by LLM timeout (default 60s).
**Constraints**: Single-command `docker-compose up`; zero host-side runtime
installation; basic auth on by default; credentials never logged or returned.
**Scale/Scope**: Single-tenant deployment; hundreds to low-thousands of sessions
browsed at a time via pagination; thousands of saved eval entries per database.

## Constitution Check

Checked against `.specify/memory/constitution.md` v1.0.0.

| Principle | Pass? | Notes |
|---|---|---|
| I. Code Quality (adapter-first, config-driven) | ✅ | All platform variation goes through `evalkit.config.yaml` + adapter layer. Core eval engine has no platform imports. |
| II. Security (secure by default) | ✅ | Basic auth middleware enabled by default; `auth.enabled: false` gates disable with startup WARN + UI banner. Credentials read only from config or env-var overrides; never logged. |
| III. UX Consistency | ✅ | `GET /api/config` drives conditional rendering; Auto-Analyze entirely absent when LLM disabled; every async call has loading + success/error affordances. |
| IV. Portability | ✅ | `docker-compose up` is the only required command. SQLite default, Postgres opt-in via `storage.provider`. |
| V. Testing standards | ✅ | Tasks file mandates per-endpoint happy + bad-config tests and ≥3 schema-mapper configs. |

No violations. Complexity Tracking section omitted.

## Project Structure

### Documentation (this feature)

```text
specs/001-evalkit/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (REST contracts)
│   ├── sessions.md
│   ├── evals.md
│   ├── eval-sets.md
│   ├── analyze.md
│   ├── config.md
│   └── health.md
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
docker-compose.yml
evalkit.config.yaml               # user-edited (gitignored in user repos)
evalkit.config.example.yaml       # committed, self-documenting
Dockerfile.backend
Dockerfile.frontend

backend/
├── main.py                       # FastAPI app entry point
├── requirements.txt
├── pytest.ini
├── config/
│   ├── __init__.py
│   ├── config_loader.py          # loads & validates evalkit.config.yaml
│   └── models.py                 # Pydantic config schema
├── adapters/
│   ├── __init__.py
│   ├── message_adapter.py        # generic HTTP client driven by config
│   ├── schema_mapper.py          # platform fields → normalized schema
│   └── storage/
│       ├── __init__.py
│       ├── base.py               # abstract StorageAdapter (ABC)
│       ├── sqlite_adapter.py
│       └── postgres_adapter.py   # optional
├── llm/
│   ├── __init__.py
│   ├── base.py                   # abstract LLMAdapter
│   ├── azure_anthropic.py
│   ├── openai_adapter.py
│   └── ollama_adapter.py
├── api/
│   ├── __init__.py
│   ├── auth.py                   # basic auth middleware
│   ├── config_route.py           # GET /api/config
│   ├── health.py                 # GET /api/health
│   ├── sessions.py               # GET /api/sessions, GET /api/sessions/{id}
│   ├── evals.py                  # POST/GET/PATCH /api/evals
│   ├── eval_sets.py              # CRUD + export /api/eval-sets
│   └── analyze.py                # POST /api/analyze
└── tests/
    ├── conftest.py
    ├── unit/
    │   ├── test_config_loader.py
    │   ├── test_schema_mapper.py
    │   ├── test_storage_sqlite.py
    │   └── test_auth.py
    └── integration/
        ├── test_sessions_endpoint.py
        ├── test_evals_endpoint.py
        ├── test_eval_sets_endpoint.py
        └── test_analyze_endpoint.py

frontend/
├── index.html
├── package.json
├── vite.config.js
└── src/
    ├── main.jsx
    ├── App.jsx
    ├── config.js                 # runtime config from GET /api/config
    ├── api/
    │   └── client.js             # thin fetch wrapper with basic auth + loading
    ├── components/
    │   ├── AuthBanner.jsx
    │   ├── SessionsTable/
    │   │   ├── SessionsTable.jsx
    │   │   ├── Filters.jsx
    │   │   └── Pagination.jsx
    │   ├── ReviewPanel/
    │   │   ├── ReviewPanel.jsx
    │   │   ├── SessionConversation.jsx
    │   │   ├── EvalSidebar.jsx
    │   │   └── MessageEvalCard.jsx
    │   └── EvalSets/
    │       ├── EvalSetsPage.jsx
    │       ├── EvalSetBrowser.jsx
    │       └── ExportDialog.jsx
    └── styles/
        └── app.css
```

**Structure Decision**: Web-app layout (backend + frontend) chosen over single-project
because the product requires both a Python async backend (for HTTP adapters to platform
APIs) and a React UI for non-technical reviewers. The two directories are packaged as
two Docker services; in production the backend also serves the built frontend as
static assets.

## Complexity Tracking

No deviations from the constitution. Section intentionally empty.
