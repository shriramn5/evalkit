# Implementation Plan: Judge v2 + Eval Set CRUD

**Branch**: `003-judge-v2-and-eval-sets`
**Date**: 2026-05-18
**Spec**: [spec.md](spec.md)

## Technical Context

| | |
|---|---|
| **Language/runtime** | Python 3.11 (backend), React 18 + Vite (frontend) — unchanged from 002 |
| **Storage** | SQLite (default), Postgres (opt-in). Additive `ALTER TABLE` only. JSONL sidecar dir stays `/app/data/datasets/`. |
| **LLM judge** | Azure Anthropic via `LLMAdapter` (existing). Prompt rebuilt; output schema extended. |
| **Drag-reorder UI** | `@dnd-kit/core` + `@dnd-kit/sortable` (small, accessible, no React 18 quirks). New dependency. |
| **Spec terminology** | "Eval Set" in UI; storage table stays `datasets`; route prefix becomes `/api/eval-sets/*` aliasing `/api/datasets/*`. |

## Architecture changes from 002

### Backend

```
backend/
  api/
    eval_sets.py        ← NEW. Aliases /api/datasets/* under /api/eval-sets/*. Adds CRUD endpoints not currently exposed.
    datasets.py         ← unchanged behaviour; keeps responding for back-compat.
  checks/judge/
    expected_response.py ← refactored into:
    judge_v2.py          ← NEW. Returns JudgeReport with 4 new dimensions.
    judge_v1.py          ← thin shim wrapping judge_v2 to old response shape (used only by deprecated POST /api/checks/judge).
    rag_detector.py      ← NEW. Pure helper: returns True if any step name matches the RAG regex.
  api/
    datasets.py         ← extend POST to accept `expected_trajectory` and back-compat `required`/`forbidden` lists.
  adapters/storage/
    sqlite_adapter.py   ← extend SCHEMA with ALTER TABLE migrations (idempotent IF NOT EXISTS pattern via PRAGMA).
```

### Frontend

```
frontend/src/components/
  ReviewPanel/
    MessageEvalCard.jsx       ← rename labels; replace required/forbidden inputs with <ExpectedTrajectory/>.
    ExpectedTrajectory.jsx    ← NEW. Drag-reorderable list of steps. Powered by @dnd-kit.
    JudgeReportCard.jsx       ← NEW. Renders the 4 new dimension chips.
  EvalSets/
    EvalSetsPage.jsx          ← rename of DatasetsPage.jsx (keep file path? rename file to mirror UX).
    EvalSetDetailPage.jsx     ← NEW. Full CRUD list view.
    EvalSetSelector.jsx       ← NEW. Dropdown + "Create new…" inline.
    ManualEntryModal.jsx      ← NEW. Opens from EvalSetDetailPage's "+ Add manual entry" button.
```

## Schema deltas (additive only)

```sql
-- add to existing `datasets` table
ALTER TABLE datasets ADD COLUMN case_type TEXT;        -- 'typical'|'edge'|'adversarial'|'nsfw'
-- expected_trajectory persists in the existing `document` JSON blob; no new column.
-- judge_v2 report persists in the existing `document` JSON blob under `llm_suggestion`.
-- Back-compat: missing case_type reads as 'typical'.
```

The `expected_trajectory` and the new judge dimensions live inside the per-row JSON `document` so we do **not** need a schema bump beyond `case_type`.

## Route aliasing (FR-008)

```
GET    /api/eval-sets                       → existing list_datasets()
POST   /api/eval-sets/entries                → existing create_dataset_entry()
GET    /api/eval-sets/{name}/entries         → existing list_entries_in_dataset()
GET    /api/eval-sets/{name}/entries/{id}    → NEW: get_dataset_entry(name, id)
PATCH  /api/eval-sets/{name}/entries/{id}    → NEW: update_dataset_entry(name, id, patch)
DELETE /api/eval-sets/{name}/entries/{id}    → NEW: soft_delete_dataset_entry(name, id)
GET    /api/eval-sets/{name}/export          → existing export_dataset()
```

The legacy `/api/datasets/*` routes stay as is — the new file just re-mounts the same router with the new prefix. The 3 NEW endpoints (single-entry GET / PATCH / DELETE) are added to **both** prefixes simultaneously.

## Judge v2 prompt design (FR-001, FR-010)

System prompt skeleton:

```
You are evaluating an AI agent's response. Score these dimensions:

1. overall: did the agent achieve the user's intent?
2. tool_response_interpretation: after each tool returned, did the agent
   correctly understand the result (numbers, error states, key entities)?
3. trajectory_efficiency: was the path efficient (avoided redundant calls,
   excessive thinking, retries that achieved nothing)?
4. robustness: when the agent encountered an error or unexpected state,
   did it recover gracefully or fail silently?
5. rag_quality: ONLY if the trajectory contains retrieval steps — were the
   retrieved snippets relevant, and did the agent use them faithfully?

For each dimension return:
  status: pass | warn | fail
  score: integer 1..5 or null
  rationale: 1-2 sentences

Also propose an `expected_trajectory`: an ordered list of tool calls
that an ideal agent would have made. Each step: { name, status: 'required',
order: 1-indexed, args_constraint: null }. The reviewer will edit and
mark some as forbidden/optional/not_necessary.

Output strict JSON. No prose.
```

Token-cost guardrail: trajectory truncated to first 30 steps, each step's `output` truncated to 500 chars. Verified by unit test.

## Drag-reorder UX

`@dnd-kit/sortable` chosen over `react-beautiful-dnd` (unmaintained) and HTML5 native DnD (broken on iOS). Small bundle (12KB gzip), accessible by keyboard.

Step rows render as cards with: drag handle • tool name input • status pill (clickable cycles required → forbidden → optional → not_necessary) • args constraint (collapsed) • × delete. "+ Add step" appends a new step with `status=required, order=max+1`.

## Out of scope (deferred)

- **Embedding-based judge memory retrieval** (covered in 004 Phase F).
- **Pairwise comparison judge** (recommended in the Google paper) — future spec 005.
- **Trajectory replay against live agent** — Studio's job, not ours.

## Constitution gates

- All new endpoints have happy-path + bad-config integration tests.
- Schema-mapper unit tests now include three configs (1 minimal, 1 full, 1 with `case_type` manual).
- No credentials in the new judge prompts (tested by the existing log-scrub assertion).
- Drag-reorder works without a mouse (keyboard `Tab` + `Space` per `@dnd-kit/sortable`).

## Phases (cross-reference [tasks.md](tasks.md))

- **Phase A** (backend): models, judge_v2, eval-set routes, schema migration.
- **Phase B** (frontend renames + buttons + selector): smaller, depends on A's `/api/config` shape.
- **Phase C** (Eval Set Detail page CRUD): largest UI work; depends on A's new single-entry endpoints.
