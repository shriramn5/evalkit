# Research: EvalKit

**Feature**: 001-evalkit | **Date**: 2026-05-12

All items below resolve NEEDS CLARIFICATION entries from the plan's Technical Context
and drive Phase 1 design choices.

## Decision: Generic HTTP adapter for platform messages API

- **Decision**: Single configurable adapter supporting bearer, API-key header, basic,
  and cookie auth, and offset/limit, page/page_size, cursor, and next-URL pagination
  shapes. Choice encoded in `platform.auth.type` and `platform.pagination.type`.
- **Rationale**: Platform variability is the product's core value proposition; any
  hardcoded coupling violates Constitution Principle I.
- **Alternatives considered**:
  - Per-platform adapter classes: rejected — every new platform requires code.
  - Plugin loader (import user Python module): rejected — violates the zero-runtime
    install portability principle.

## Decision: Schema mapping expressed as dotted paths

- **Decision**: Mapping is a flat dict `{normalized_field: "dotted.path.in.raw"}` with
  an optional `metadata_passthrough: true` flag that preserves unmapped fields under
  `metadata`.
- **Rationale**: Dotted-path extraction covers ~95% of real-world shapes with zero
  code. Preserving unmapped fields keeps enrichment possible without re-ingest.
- **Alternatives considered**:
  - jq/JMESPath expressions: more power but steeper learning curve for non-technical
    config authors.
  - Strict required-only mapping: simpler but loses information downstream apps may
    need.

## Decision: SQLite default, Postgres opt-in

- **Decision**: SQLite file stored on the `evalkit_data` Docker volume is the default.
  Setting `storage.provider: postgres` with a DSN switches to asyncpg.
- **Rationale**: Constitution Principle IV demands zero external dependencies for the
  happy path; SQLite meets this. Postgres supports production scale when a team
  outgrows SQLite.
- **Alternatives considered**:
  - Postgres-only: rejected — breaks the one-command portability promise.
  - LibSQL/Turso: viable but adds a dependency and multi-binary story.

## Decision: Per-message EvalEntry documents with metadata index

- **Decision**: Store the full EvalEntry JSON document in an `eval_entries` row, and
  mirror high-cardinality filterable fields (session_id, message_id, agent_name,
  label, reviewer_id, eval_sets JSON-array, created_at, updated_at) into a sibling
  `eval_metadata` table (SQLite) or columns with GIN index (Postgres).
- **Rationale**: Filter performance without giving up schema flexibility for rubric
  evolution.
- **Alternatives considered**:
  - Pure relational schema: rejected — rubric fields change per output_type and will
    evolve.
  - Full JSON scan on every filter: rejected — unacceptable past a few thousand rows.

## Decision: Three LLM adapters behind a single interface

- **Decision**: `LLMAdapter.analyze(messages, system_prompt) -> LLMAnalyzeResponse`.
  Implementations: `azure_anthropic`, `openai`, `ollama`. Active adapter chosen via
  `llm.provider`.
- **Rationale**: Adapters mirror the platform HTTP adapter pattern. Swapping providers
  is a config change.
- **Alternatives considered**:
  - LangChain: unnecessary dependency weight for a three-call integration.

## Decision: Basic auth via FastAPI dependency + middleware

- **Decision**: A single `require_basic_auth` FastAPI dependency is applied to every
  router except `/api/health`. Credentials stored in config under
  `auth.users: [{username, password_hash}]`. Passwords are hashed with bcrypt.
- **Rationale**: Simple, well-understood, universally supported in browsers, avoids
  a session store for v1. Hashed storage satisfies Principle II.
- **Alternatives considered**:
  - OAuth2/OIDC: overkill for single-tenant self-host.
  - No-auth with network gating: violates secure-by-default.

## Decision: Attachment proxy

- **Decision**: Frontend never fetches platform URLs directly. A backend route
  `GET /api/attachments?url=<encoded>` validates the URL is in the allow-list derived
  from the platform config, fetches using platform auth, and streams the bytes back.
- **Rationale**: Keeps platform credentials server-side. Allow-list prevents SSRF.

## Decision: LLM Auto-Analyze payload shape

- **Decision**: Request includes `session_context` (the full session conversation)
  and `selected_message_ids`. Response shape: `{session_summary: str, suggestions: [{message_id, suggested_ideal_response}]}`.
- **Rationale**: Lets the model reason over full context while only producing
  suggestions for selected turns, matching the UX.

## Decision: Export shapes

- **Decision**:
  - JSON export: array of EvalEntry documents with embedded metadata.
  - CSV export (DPO mode): columns `prompt, chosen, rejected, rating, label,
    reviewer_id, session_id, message_id, eval_set, created_at`. `chosen` is
    `ideal_response`; `rejected` is `original_agent_output`.
- **Rationale**: Matches the two dominant consumption patterns (arbitrary
  post-processing via JSON, direct DPO training via CSV).

## Decision: Dev vs prod serving

- **Decision**: In dev, Vite runs on 3000 and proxies `/api/*` to backend:8000. In
  prod, the backend Dockerfile copies the built `frontend/dist` into a `/static`
  directory and FastAPI serves it, so the frontend container is optional in prod.
- **Rationale**: Keeps dev DX fast while simplifying prod to a single exposed port.
