# Step 4 — /speckit.plan

Paste the text below (everything after the dashed line) into the agent chat
after running `/speckit.plan`. This is where you specify the tech stack and
architecture. Do NOT paste this before running /speckit.specify and
/speckit.clarify first.

---

EvalKit uses a Python/FastAPI backend, a React frontend, SQLite default
storage, and ships as a Docker Compose stack.

## Repository layout

```
evalkit/
├── docker-compose.yml
├── evalkit.config.yaml          # user-edited config (gitignored in user repos)
├── evalkit.config.example.yaml  # committed example with inline comments
├── Dockerfile.backend
├── Dockerfile.frontend
│
├── backend/
│   ├── main.py                  # FastAPI app entry point
│   ├── requirements.txt
│   ├── config/
│   │   ├── config_loader.py     # loads and validates evalkit.config.yaml
│   │   └── models.py            # Pydantic models for the config schema
│   ├── adapters/
│   │   ├── message_adapter.py   # generic HTTP client using config
│   │   ├── schema_mapper.py     # maps platform fields → evalkit normalized fields
│   │   └── storage/
│   │       ├── base.py          # abstract StorageAdapter (ABC)
│   │       ├── sqlite_adapter.py
│   │       └── postgres_adapter.py  # optional, enabled via config
│   ├── llm/
│   │   ├── base.py              # abstract LLMAdapter
│   │   ├── azure_anthropic.py   # Azure AI Foundry / Anthropic endpoint
│   │   ├── openai_adapter.py
│   │   └── ollama_adapter.py
│   └── api/
│       ├── sessions.py          # GET /api/sessions — proxy to platform messages API
│       ├── evals.py             # POST/GET/PATCH /api/evals
│       ├── analyze.py           # POST /api/analyze — LLM auto-analyze
│       └── auth.py              # basic auth middleware
│
└── frontend/
    ├── index.html
    ├── vite.config.js
    ├── package.json
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── config.js            # reads /api/config at runtime (platform name, LLM enabled flag)
        └── components/
            ├── SessionsTable/   # paginated message table with filters
            ├── ReviewPanel/     # full-screen session review + eval sidebar
            │   ├── ReviewPanel.jsx
            │   ├── SessionConversation.jsx
            │   ├── EvalSidebar.jsx
            │   └── MessageEvalCard.jsx
            └── EvalSets/        # browse and export eval sets
```

## Backend — FastAPI

- Python 3.11+, FastAPI, Uvicorn, Pydantic v2, httpx (async HTTP client),
  PyYAML, aiosqlite, asyncpg (optional, for Postgres).
- Config is loaded once at startup via `config_loader.py`. All downstream code
  receives a typed config object — no raw YAML parsing outside the loader.
- The message adapter makes async HTTP calls using the config. It normalizes
  the platform's paginated response into a standard envelope:
  `{ messages: [...], pagination: { page, page_size, total_count, total_pages } }`.
- The schema mapper applies the config's `schema_map` to each raw message
  object, producing a normalized message with fixed field names. Unknown fields
  are preserved in a `metadata` passthrough object.
- All API routes are prefixed with `/api`. The frontend is served as static
  files from FastAPI in production.
- Basic auth is implemented as FastAPI middleware. It checks the
  `Authorization: Basic ...` header on every request except the health check
  endpoint `GET /api/health`.

## Frontend — React + Vite

- React 18, Vite. No UI component library — custom CSS, matching the existing
  admin tool's visual language (#0063A3 blue, clean table layout).
- On startup the frontend fetches `GET /api/config` which returns:
  `{ platform_name, llm_enabled, storage_provider }`. This drives conditional
  rendering (e.g. hide Auto-Analyze button when llm_enabled is false).
- The sessions table calls `GET /api/sessions` which proxies to the platform
  API. Filters (agent name, date range, free text) are passed as query params.
- The ReviewPanel calls `GET /api/sessions/{session_id}` to load all messages
  in a session, then renders them. Message selection state is local React state.
- Eval save calls `POST /api/evals`. Eval update calls `PATCH /api/evals/{id}`.

## Storage — SQLite (default)

- A single `evalkit.db` SQLite file, stored in a Docker volume.
- Two tables: `eval_entries` (the full JSON document stored as a JSON column)
  and `eval_metadata` (id, session_id, message_id, agent_name, label, eval_sets, created_at,
  updated_at — for fast filtering without parsing JSON).
- Postgres support: swap the adapter via `storage.provider: postgres` in config.
  The same abstract interface is used; only the adapter changes.

## LLM adapters

- Each adapter implements: `async def analyze(messages, system_prompt) -> str`.
- The analyze API route calls the configured adapter if `llm.enabled: true`,
  otherwise returns `{ status: "skipped" }`.
- Azure Anthropic adapter: POST to the Azure AI Foundry Anthropic endpoint with
  the `x-api-key` and `anthropic-version` headers.
- OpenAI adapter: POST to the OpenAI chat completions endpoint.
- Ollama adapter: POST to the local Ollama REST API.

## Docker Compose

```yaml
services:
  backend:
    build: { context: ., dockerfile: Dockerfile.backend }
    volumes:
      - ./evalkit.config.yaml:/app/evalkit.config.yaml:ro
      - evalkit_data:/app/data
    ports: ["8000:8000"]

  frontend:
    build: { context: ., dockerfile: Dockerfile.frontend }
    ports: ["3000:3000"]
    depends_on: [backend]

volumes:
  evalkit_data:
```

The frontend proxies `/api/*` to the backend in development via Vite's
proxy config, and in production is served as static files from FastAPI.

## Out of scope for Phase 1 (do not build yet)

- Eval regression runs (replaying an eval set against a live agent)
- Multi-user with role-based access control
- Quality dashboard / trend charts
- Publishing to Docker Hub
