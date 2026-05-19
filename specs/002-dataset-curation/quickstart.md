# Quickstart: 002 Dataset Curation

**Feature**: 002-dataset-curation | **Date**: 2026-05-12

Prereqs: a working 001 install (`docker-compose up` or `uvicorn` + `npm run dev`).

## 1. Migrate config (optional but recommended)

Open `evalkit.config.yaml`. The three required mappings remain:

```yaml
platform:
  schema_map:
    message_id: "id"
    user_input: "userMessage"
    agent_output: "botMessage"
```

Everything else becomes an optional `columns` block. See `data-model.md` for the
shape. An unmigrated 001 config continues to work — 002 derives columns from the
legacy `schema_map` when `columns:` is absent.

## 2. Declare checks

Start with the six deterministic built-ins. See `contracts/checks.md` for the
full built-in catalog.

## 3. Declare tool-trace extraction

```yaml
tool_calls:
  path: "botMessage"
  filter_by: { field: "response_type", equals: "tool_call" }
  name_field: "agent"
  input_field: "message"
  output_field: "message"
  status_field: "status"
  order: chronological
```

## 4. Restart the backend

```bash
# if running via uvicorn
Ctrl+C; uvicorn backend.main:app --reload

# if docker compose
docker-compose restart backend
```

## 5. Verify

- Open the UI: the table now shows your declared columns with per-type filters.
- A status strip appears on every row — hover each icon to read the rationale.
- Toggle "failing only" to isolate rows with ≥ 1 failing check.
- Click a row → the drawer shows the tool-trace timeline and editable
  `expected_tools`.
- Click "Analyze" (top-right of drawer) with an LLM configured → suggested
  response + suggested tool trace pre-fill.
- From the drawer or table selection, click "Add to dataset" → pick a name → the
  entry is persisted locally (SQLite).
- Open the Datasets page → export as JSON.

## 6. Publish to Trimble Agent Studio (v3)

Deferred. For now: download the JSON export and import manually. When Studio
exposes a public Test Set API, EvalKit will add a direct Publish button.
