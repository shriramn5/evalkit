# Implementation Plan: Eval Playbook + Feedback

**Branch**: `004-eval-playbook-and-feedback`
**Date**: 2026-05-18
**Spec**: [spec.md](spec.md)

## Technical Context

| | |
|---|---|
| **Language/runtime** | unchanged |
| **Storage** | SQLite (default). New `playbook_entries` table. Fully additive. |
| **Token counter** | `tiktoken` (Anthropic-compatible cl100k_base; close enough for budgeting). New backend dependency. |
| **Frontend deps** | none new. |
| **Feature-flag mechanism** | absence of `platform.feedback_mapping` in YAML disables all feedback-driven UI silently. Detected once on `GET /api/config`. |

## Architecture changes from 003

### Backend

```
backend/
  api/
    eval_playbook.py         ← NEW. CRUD per [contracts/eval-playbook.md](contracts/eval-playbook.md).
    datasets.py              ← extend POST to accept `playbook_capture: bool`. On true, insert into playbook_entries after dataset insert (single transaction).
  checks/
    deterministic/
      negative_feedback_present.py ← NEW. Reads via feedback_mapping.
      positive_feedback_present.py ← NEW.
    judge/
      judge_v2.py             ← extend prompt builder to inject playbook section per FR-105.
  adapters/
    feedback.py               ← NEW. Resolves feedback_mapping fields against row.declared.
    message_adapter.py        ← extend `enrich()` to actually merge enrichment results into mapped rows (today it fetches but doesn't merge). Add cache + retry + on_failure policy.
  config/models.py           ← add FeedbackMapping config; tighten EnrichmentJoin schema.
  playbook.py                ← NEW. Pure helpers: token budgeting, format playbook entries into prompt section.
```

### Frontend

```
frontend/src/components/
  ReviewPanel/
    MessageEvalCard.jsx       ← add "Add this rationale to Eval Playbook" checkbox below judge result; default unchecked, auto-checked on label='bad'.
    ReviewPanel.jsx           ← detect feedback signals from row.declared; auto-fire judge on first 👎 open; pre-fill on 👍.
  EvalPlaybook/
    EvalPlaybookPage.jsx      ← NEW. Per-agent list with edit/archive/source-link.
    PlaybookEntryRow.jsx      ← NEW. Reusable row.
  SessionsTable/
    SessionsTable.jsx         ← add feedback column when feedback_mapping is set; show 👍 / 👎 / "—".
  config.js                   ← surface `runtime.feedback_enabled = !!cfg.feedback_mapping`.
```

## Schema deltas (additive)

```sql
CREATE TABLE IF NOT EXISTS playbook_entries (
  id                       TEXT PRIMARY KEY,
  agent_name               TEXT NOT NULL,
  rationale                TEXT NOT NULL,
  source_eval_entry_id     TEXT,                  -- FK-ish to datasets.id (no enforced FK; soft reference)
  confidence               TEXT NOT NULL CHECK(confidence IN ('high','medium','low')),
  model_version_observed   TEXT,
  created_by               TEXT NOT NULL,
  created_at               TEXT NOT NULL,
  updated_at               TEXT NOT NULL,
  archived_at              TEXT
);
CREATE INDEX IF NOT EXISTS idx_playbook_agent ON playbook_entries(agent_name);
CREATE INDEX IF NOT EXISTS idx_playbook_archived ON playbook_entries(archived_at);
```

## Token budgeting (FR-105)

```python
# pseudocode
def build_playbook_section(agent_name, max_tokens=1500):
    entries = list_active_entries(agent_name, sort=("confidence DESC", "created_at DESC"))
    if not entries:
        return ""
    out = "## Past reviewer wisdom for this agent\n\n"
    used = count_tokens(out)
    for e in entries:
        line = f"- ({e.confidence}) {e.rationale}\n"
        cost = count_tokens(line)
        if used + cost > max_tokens:
            break
        out += line
        used += cost
    return out
```

`tiktoken.get_encoding("cl100k_base")` is the encoder. Anthropic-tokens differ slightly but are within ~5% — close enough for budgeting.

## Feedback resolution (FR-107)

```python
def resolve_feedback(row, feedback_mapping):
    if not feedback_mapping:
        return None  # feature-flag off
    declared = row.get("declared", {})
    rating   = _lookup(declared, feedback_mapping.rating_field)   if feedback_mapping.rating_field   else None
    thumbs   = _lookup(declared, feedback_mapping.thumbs_field)   if feedback_mapping.thumbs_field   else None
    comment  = _lookup(declared, feedback_mapping.comment_field)  if feedback_mapping.comment_field  else None
    if not (rating or thumbs):
        return None
    return Feedback(rating=rating, thumbs=thumbs, comment=comment, scale=feedback_mapping.rating_scale)
```

Helpers `Feedback.is_negative()` / `is_positive()` apply the scale thresholds (`positive_threshold`, `negative_threshold`).

## Enrichment wiring (FR-109)

Today's `PlatformAdapter.enrich()` fetches but doesn't merge. The fix:

1. After `fetch_page` returns raw_messages, call `enrich(raw_messages, cfg.platform.enrichment)`.
2. For each enrichment join, fetch the secondary endpoint per row (concurrent with `asyncio.gather`, bounded to 8).
3. Merge the response into `raw_message.metadata[<join.name>]` so the schema_mapper picks it up via `metadata_passthrough` AND the columns extractor sees it via `metadata.<join.name>.<field>`.
4. Cache by `(message_id, join.name)` with TTL from config.
5. On exception: log + obey `on_failure` policy (`warn` continues with null; `skip` drops the row; `hard_fail` raises 502).

## Out of scope

- Embedding-based playbook retrieval (defer to spec 005 if desired).
- Cross-agent shared playbook bucket.
- Playbook diff/merge UI.
- Auto-archiving of stale entries by `model_version_observed` drift.

## Constitution gates

- New endpoints: happy-path + bad-config tests for both `/api/eval-playbook/*`.
- Three feedback_mapping configs: inline-only, enrichment-only, both. All three exercise the schema.
- Feature-flag-off path: integration test confirms zero new UI elements appear and zero new check warnings emit when `feedback_mapping` is absent.
- Token budgeting: unit test with 50-entry seed asserts < 1,500 tokens.

## Phases (cross-reference [tasks.md](tasks.md))

- **Phase D** — config + enrichment wiring + 2 new feedback checks.
- **Phase E** — frontend feedback flows (auto-judge on 👎, pre-fill on 👍, feedback column).
- **Phase F** — playbook table + API + page + judge prompt injection.
