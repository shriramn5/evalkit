# EvalKit

> **Self-hosted dataset curation for conversational AI agents.** Point EvalKit
> at your messages API via one YAML file, browse real agent traffic, run
> automated checks, and curate gold-standard datasets your team can hand to
> Trimble Agent Studio (or any evaluation runner).

EvalKit is built with spec-driven development ([Spec-Kit](https://github.com/github/spec-kit)).
Both the original MVP and the current Phase A–E build are tracked under
[specs/](specs/) — see [001-evalkit](specs/001-evalkit/) and
[002-dataset-curation](specs/002-dataset-curation/).

---

## What you get

| Capability | What it means in practice |
|---|---|
| **Dynamic columns** | Declare per-row fields in YAML; the table auto-renders with type-aware filters. Only `message_id`, `user_input`, `agent_output` are required from your API. |
| **Deterministic checks** | Free, fast, on-load: error-present, empty-reply, latency, language-match, response-duplicate, forbidden-tools-absent. Add your own as ~20-line Python files. |
| **LLM judge** | Per-message "Analyze with AI" runs an Azure Claude (or OpenAI / Ollama) judge that scores quality, drafts an expected response, and reconstructs a tool trace. Results are cached per `(message_id, check_id, config_hash)` so reruns cost nothing. |
| **Tool-trace capture** | Map your platform's tool/step events into a normalized `{name, input, output, status, started_at}` trace shown in the row drawer. |
| **Datasets** | "Add to dataset" persists captured row + reviewer-authored expected response + expected-tools constraints. SQLite-backed; auto-mirrored to JSONL files. |
| **Read-only on platform** | Every platform call is GET. EvalKit never writes to your source-of-truth API. |

## Quickstart (Docker)

```bash
# 1. Configure your platform.
cp evalkit.config.example.yaml evalkit.config.yaml
# Edit platform.base_url, auth, pagination, schema_map, columns, auth.users, ...

# 2. Set secrets via .env (gitignored, auto-loaded by Compose).
cp .env.example .env
# Fill in API tokens, judge LLM credentials, etc.

# 3. Run.
docker compose up --build -d
```

- UI → <http://127.0.0.1:3000>
- API → <http://127.0.0.1:8000/api/health>

Default login is whatever you set under `auth.users` in `evalkit.config.yaml`.
Generate a bcrypt hash with:

```bash
python -c "import bcrypt; print(bcrypt.hashpw(b'your-password', bcrypt.gensalt()).decode())"
```

For local dev without Docker, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Data and backups

EvalKit's source of truth is a SQLite database at `/app/data/evalkit.db`,
mounted on the `evalkit_data` named Docker volume.

| What you run | What happens to your data |
|---|---|
| `docker compose stop` / `restart` / `up` | **Preserved.** |
| `docker compose down` | **Preserved.** |
| `docker compose down -v` | **Wiped.** This is destructive — only use it intentionally. |

In addition, every "Add to dataset" call appends one JSON line per dataset to
`/app/data/datasets/<name>.jsonl`. Use these files for git-based handoff to
Studio or other consumers.

To take a one-click backup of the SQLite file:

```bash
curl -u reviewer:your-password \
  http://127.0.0.1:8000/api/admin/backup -o evalkit-backup-$(date +%F).db
```

For Postgres deployments (set `storage.provider: postgres`), use `pg_dump` or
your provider's snapshot feature instead — EvalKit does not implement Postgres
backup.

## Configuration secrets

`evalkit.config.yaml` is gitignored. Everywhere a secret might go you can use
`${ENV_VAR}` or `${ENV_VAR:-default}` — the loader expands these from the
process environment. With Docker Compose, `.env` is auto-loaded; in local dev,
export them in your shell or a `direnv` file.

```yaml
auth:
  type: "basic"
  username: "${PLATFORM_USER}"
  password: "${PLATFORM_PASSWORD}"
```

## Repository layout

```
eval_tools/
├── backend/                FastAPI app (Python 3.11)
│   ├── api/                routers: sessions, datasets, checks, analyze, admin, …
│   ├── adapters/           platform HTTP + schema mapper + tool-trace + storage
│   ├── checks/             deterministic checks + LLM judge
│   ├── llm/                Azure Anthropic, OpenAI, Ollama adapters
│   └── config/             Pydantic config schema + env-var-aware YAML loader
├── frontend/               React 18 + Vite UI (dynamic columns, ReviewPanel, Datasets)
├── specs/
│   ├── 001-evalkit/        spec, plan, tasks for the original rubric MVP
│   └── 002-dataset-curation/   spec for the current build (checks + judge + datasets)
├── evalkit.config.example.yaml
├── docker-compose.yml      Compose stack with named volume
├── Dockerfile.backend      multi-stage: builds frontend, ships served from backend in prod
├── Dockerfile.frontend     dev-mode Vite container
├── CONTRIBUTING.md
└── LICENSE                 Apache-2.0
```

## Security posture

- Basic auth is on by default. Disabling requires `auth.enabled: false` and
  triggers both a startup `WARN` log and a persistent UI banner.
- Credentials (API keys, passwords, bearer tokens) are never logged or returned
  in API responses.
- Attachment fetches are proxied server-side using platform auth — platform
  credentials never reach the browser.
- `${ENV_VAR}` substitution in YAML keeps secrets out of git.
- Allow-list is enforced for the attachment proxy so the backend cannot be
  used as an SSRF amplifier.

## License

[Apache-2.0](LICENSE)
