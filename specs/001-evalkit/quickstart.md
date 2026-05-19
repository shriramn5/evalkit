# Quickstart: EvalKit

**Feature**: 001-evalkit | **Date**: 2026-05-12

## 1. Prerequisites

- Docker Desktop 4.x+ (or an equivalent Docker + Compose v2 setup).
- Read access to your platform's messages API.

## 2. Configure

1. Copy `evalkit.config.example.yaml` to `evalkit.config.yaml` at the repo root.
2. Edit `platform.base_url`, `platform.auth`, `platform.pagination`,
   `platform.endpoints.messages`, and `platform.schema_map` to match your platform.
3. Decide on storage. Leave `storage.provider: sqlite` for the zero-dependency path.
4. (Optional) Enable the LLM adapter by setting `llm.enabled: true` and filling in
   the block for your chosen provider.
5. Define at least one basic-auth user under `auth.users` (or set
   `auth.enabled: false` and accept the banner + warning on every startup).

## 3. Run

```bash
docker-compose up --build
```

- Frontend: <http://localhost:3000>
- Backend API: <http://localhost:8000/api/health>

## 4. Smoke tests (manual)

1. Browse: open the Sessions page; confirm at least one page of messages renders and
   filters narrow results.
2. Review: click any row; confirm the full session renders with appropriate renderers
   for text / image / 3D outputs.
3. Annotate: select a message, fill the rubric, click Save. Confirm a success toast
   within 2 seconds. Restart the stack (`docker-compose down && up`) and verify the
   entry persists.
4. (If LLM enabled) Click Auto-Analyze with at least one message selected; confirm
   the suggestion fields populate.
5. Eval sets: open Eval Sets; export a set as JSON and CSV; inspect the files against
   the documented shapes in `contracts/eval-sets.md`.
6. Auth: set `auth.enabled: false`, restart, confirm the banner is visible and the
   startup log emits `[auth] Authentication disabled via config`.

## 5. Upgrade path

- Moving from SQLite to Postgres: set `storage.provider: postgres`, fill in
  `storage.postgres.dsn`, restart. Importing existing data is out of scope for v1 —
  export → reimport via the JSON export format.
