# Contributing to EvalKit

Thank you for considering a contribution. EvalKit is an internal Trimble open-source
project and welcomes patches, bug reports, and config recipes for new platforms.

## Quick start (local dev, no Docker)

```bash
# Backend
python -m venv .venv
source .venv/Scripts/activate     # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

# Copy and edit your config
cp evalkit.config.example.yaml evalkit.config.yaml

# Run
EVALKIT_CONFIG=$(pwd)/evalkit.config.yaml \
  python -m uvicorn backend.main:app --reload --port 8000

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Open <http://127.0.0.1:3000>. Default credentials are whatever you set in
`evalkit.config.yaml` under `auth.users` (use `python -c "import bcrypt;
print(bcrypt.hashpw(b'your-pw', bcrypt.gensalt()).decode())"` to mint a hash).

## Quick start (Docker)

```bash
docker compose up --build -d
```

Frontend on :3000, backend on :8000. The SQLite database lives in the
`evalkit_data` named volume; see [README.md](README.md#data-and-backups).

## Project layout

```
backend/
  api/                 FastAPI routers (sessions, datasets, checks, judge, admin, …)
  adapters/            Platform HTTP, schema mapping, tool-trace, storage backends
  checks/              Deterministic + LLM-judge check implementations
  llm/                 Provider adapters (Azure Anthropic, OpenAI, Ollama)
  config/              Pydantic config schema + loader
frontend/
  src/components/      SessionsTable, ReviewPanel, Datasets — all dynamic-column-aware
specs/
  001-evalkit/         Spec-Kit artifacts for the original (rubric) MVP
  002-dataset-curation/ Spec-Kit artifacts for current (checks + judge + datasets) build
.specify/              Spec-Kit scaffolding (do not edit by hand)
spec-analysis/         Source notes used to seed Spec-Kit prompts
```

## Adding a new platform adapter (config-only)

99% of new platforms need zero code — just a new `evalkit.config.yaml`:

1. Map your messages-API auth (`bearer` / `api_key` / `basic` / `cookie`).
2. Map pagination (`offset` / `page` / `cursor` / `next_url`).
3. Set `schema_map` (only `message_id`, `user_input`, `agent_output` are required).
4. Declare `columns` for any per-row fields you want sortable/filterable in the UI.
5. (Optional) Add `tool_calls` and `checks`.

If your platform's response shape is too unusual for the dotted-path mapper,
open an issue — extending the mapper is preferable to hardcoding.

## Adding a new check

Deterministic check (free, fast, no LLM):

```python
# backend/checks/deterministic/my_check.py
from ..base import Check, ExecutionContext, Status
from ..registry import register_check

@register_check
class MyCheck(Check):
    type = "my_check"
    cost = "free"

    async def _evaluate(self, ctx: ExecutionContext):
        # return (status, score|None, rationale)
        if some_condition(ctx.row):
            return "fail", None, "explain why"
        return "pass", None, "looks good"
```

Reference it in `evalkit.config.yaml`:

```yaml
checks:
  - { id: my_thing, type: my_check, params: { ... }, applies_to: [agent_a] }
```

LLM-judge checks live under `backend/checks/judge/` — see
`expected_response.py` for the canonical example.

## Tests

```bash
pytest backend/tests
```

Constitutional rules (see [.specify/memory/constitution.md](.specify/memory/constitution.md)):

- Every API handler has at least one happy-path and one bad-config test.
- The schema mapper is unit-tested with at least three different platform configs.
- No credentials in logs or API responses.

## Pull request etiquette

- Keep diffs focused. One feature or one fix per PR.
- Update `evalkit.config.example.yaml` if you add/rename a config field.
- Update `specs/00X-…/tasks.md` checkboxes if you complete a planned task.
- Open-source-quality means **no internal URLs, secrets, or customer data
  in committed files**. The pre-commit hook should keep `evalkit.config.yaml`
  out of git, but inspect your diffs before pushing anyway.

## Security and disclosure

If you find a security issue, do **not** open a public GitHub issue. Email
the maintainers privately.
