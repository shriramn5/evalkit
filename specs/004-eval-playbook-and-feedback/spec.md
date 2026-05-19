# Feature Specification: Eval Playbook + Feedback-Driven Reviewer Flow

**Feature Branch**: `004-eval-playbook-and-feedback`
**Created**: 2026-05-18
**Status**: Draft
**Input**: User description: When reviewers approve/edit an LLM-Judge verdict that contains generalizable wisdom for an agent, capture it as durable few-shot context (an "Eval Playbook") that future judge calls for the same agent will see. Tie capture to the eval-save flow with an opt-in checkbox that auto-checks for failure cases. Build a separate Eval Playbook page with full CRUD. Inject top entries (recency + confidence, ~1500-token cap) into the judge system prompt. Separately, make YAML configurable for ratings/feedback that come either inline in the messages API or via a separate enrichment endpoint. Use the feedback signal to drive reviewer flow: 👎 rows auto-trigger LLM Judge on first view; 👍 rows pre-fill the eval card as a positive example.

## Clarifications

### Session 2026-05-18

- Q: Naming? → A: **"Eval Playbook"**. Implies action-oriented rules of thumb for an agent. Not "Memory" (too LLM-jargon-y), not "Knowledge Base" (carries RAG/Confluence baggage).
- Q: Scope? → A: **Per-agent only**. Each entry belongs to one `agent_name`. No global/shared bucket in v1; future spec can add it if needed.
- Q: Capture trigger? → A: **Opt-in checkbox on save**, default off, **auto-checked when `label = bad`**. Failure cases teach the most; the auto-check nudges without coercing.
- Q: Injection strategy? → A: **Top N by `(confidence DESC, created_at DESC)`, capped at ~1,500 tokens via `tiktoken`**. Predictable cost. No embedding store in v1.
- Q: Negative feedback flow? → A: **Auto-trigger LLM Judge + pre-open the eval drawer** when the reviewer first opens a 👎 row. Matches the paper's event-driven feedback pipeline tip.
- Q: SketchUp doesn't expose feedback yet — what then? → A: **Build the config + checks but feature-flag them off**. If `platform.feedback_mapping` is absent in YAML, the two feedback checks are silently disabled and the auto-prefill flows do not fire. The day SketchUp adds an endpoint, flipping it on is a config edit.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Reviewer captures playbook wisdom on save (Priority: P1) 🎯

A reviewer finishes editing a 👎 row. The eval card shows the LLM Judge result with a four-dimension rubric. Below the dimensions there's a checkbox labeled **"Add this rationale to Eval Playbook for `act` agent"**, auto-checked because the reviewer marked `label = bad`. They click "Add to eval set"; the entry is saved AND a new playbook entry is created with the judge rationale, the reviewer's expected response, the source eval entry id, `confidence = high` (default for bad-label captures), and `model_version_observed` (read from `row.declared.model`).

**Why this priority**: Without capture there is no playbook. Tying capture to save is the lowest-friction trigger we can build, and auto-checking failure cases ensures the playbook fills with the highest-leverage examples first.

**Independent Test**: Save a 👎 entry to an eval set with the auto-check enabled. Confirm a new row in `playbook_entries` for that agent. Save a 👍 entry; confirm the checkbox is OFF by default and no new row is created unless the reviewer ticks it.

**Acceptance Scenarios**:

1. **Given** an eval entry with `label = bad`, **when** the eval card renders, **then** the "Add to Eval Playbook" checkbox is pre-checked.
2. **Given** the checkbox is checked at save time, **when** the entry is saved, **then** a `playbook_entries` row is inserted with `agent_name`, `rationale` (judge's `overall_rationale`), `source_eval_entry_id`, `confidence='high'`, `model_version_observed`, `created_by`.
3. **Given** the checkbox is unchecked, **when** the entry is saved, **then** no playbook row is created.

---

### User Story 2 — Eval Playbook page with full CRUD (Priority: P1)

A new top-nav tab "Playbook" opens a page filtered per-agent (dropdown of agent names). Each entry shows: rationale text, confidence pill (high/medium/low), model_version_observed chip, created_at, source eval entry link. Reviewer can edit the rationale, change confidence, archive (soft-delete via existing pattern), or click the source link to open the originating eval entry.

**Why this priority**: A playbook that cannot be edited becomes wrong fast. Reviewers need to delete duplicates, demote stale entries, and clean up after themselves.

**Independent Test**: Open Playbook page for the `act` agent. Edit one entry's confidence from `high` → `medium`. Archive another. Reload. Confirm both changes persist and the archived entry is hidden by default but appears with `?include_archived=true`.

**Acceptance Scenarios**:

1. **Given** 5 playbook entries for agent `act`, **when** the page loads, **then** entries appear sorted by `(confidence DESC, created_at DESC)`.
2. **Given** an entry, **when** the reviewer clicks Archive, **then** `archived_at` is set and the entry is hidden from default list.
3. **Given** a reviewer clicks the source link, **then** the originating eval entry opens in a side panel (uses Phase C's `EvalSetDetailPage` infrastructure).

---

### User Story 3 — Judge v2 prompt includes playbook wisdom (Priority: P1)

When LLM Judge runs for a row whose `agent_name = act`, the system prompt now includes a section "## Past reviewer wisdom for this agent" with up to N entries from the act playbook, ordered by `(confidence DESC, created_at DESC)`, truncated to fit a 1,500-token budget. The judge sees this as accumulated context, not as ground-truth examples — its rationale should reference these when applicable.

**Why this priority**: This is the entire point of capturing the playbook. Without injection, the data is dead weight.

**Independent Test**: Seed the playbook with 3 entries for `act` saying things like "must call `store_parameters` first", "should not call `delete_scene`", "expected response should describe materials". Run LLM Judge on a fresh `act` row that violates one of these. Confirm the judge's `trajectory_efficiency.rationale` references the violation.

**Acceptance Scenarios**:

1. **Given** zero playbook entries for an agent, **when** LLM Judge runs, **then** the prompt has no playbook section (no empty header).
2. **Given** 50 playbook entries totaling 8,000 tokens, **when** LLM Judge runs, **then** the playbook section in the prompt is ≤ 1,500 tokens (high-confidence entries kept; older/lower-confidence dropped).
3. **Given** a playbook entry is archived, **when** LLM Judge runs after the archive, **then** that entry is excluded from the prompt.

---

### User Story 4 — Configurable feedback enrichment (Priority: P1)

A platform's user feedback may live inline in the messages API response (e.g. `metadata.user_rating`) OR in a separate API (e.g. `GET /api/v1/feedback?message_id=…`). The `evalkit.config.yaml` supports both via `platform.enrichment` (per-row async fetch with caching, retry, on_failure policy) and `platform.feedback_mapping` (declares which fields ARE feedback). When mapping is absent, all feedback-driven UI is silently disabled.

**Why this priority**: Without configurable feedback, the paper's "user feedback as an event-driven pipeline" advice is unreachable for any platform whose data model differs from EvalKit's hardcoded assumptions.

**Independent Test**: Configure a stub server that returns `{rating: 2, comment: "wrong"}` for `/feedback?message_id=X`. Configure `enrichment` to call it and `feedback_mapping` to map the fields. Confirm the table row for X shows the rating column populated and the deterministic `negative_feedback_present` check fires with `status=warn`.

**Acceptance Scenarios**:

1. **Given** `platform.feedback_mapping` is absent in YAML, **when** the UI loads, **then** the two feedback checks are silently disabled and the auto-prefill flows do not fire.
2. **Given** an enrichment endpoint returns 500, **when** the row is fetched and `on_failure=warn`, **then** the row renders with `null` feedback fields and a one-time banner mentions the failure.
3. **Given** `feedback_mapping.thumbs_field` resolves to `"down"` for a row, **when** the deterministic checks run, **then** `negative_feedback_present` returns `status=warn`.

---

### User Story 5 — Negative feedback auto-judge + positive pre-fill (Priority: P1)

When a reviewer first opens (clicks into) a 👎 row, the eval drawer pre-runs LLM Judge so the reviewer lands on a row with a drafted expected response. When opening a 👍 row, the eval card pre-checks "Add to Eval Set," pre-fills `case_type='typical'`, `label='good'`, and copies `agent_output` verbatim into `expected_response` — the reviewer just confirms.

**Why this priority**: Turns the highest-signal user actions into one-click curation. The Google paper's first principle: "every interaction is a signal of usefulness, clarity, and trust." We make those signals operative.

**Independent Test**: Mock feedback so message X has 👎 and Y has 👍. Open X. Confirm LLM Judge has run automatically (cache hit on second open) and the expected_response field is pre-filled with the suggestion. Open Y. Confirm the eval card has dataset checked, label='good', and expected_response = agent_output verbatim.

**Acceptance Scenarios**:

1. **Given** a row with `feedback.thumbs='down'`, **when** the reviewer first opens the drawer for that row, **then** LLM Judge runs automatically (visible spinner) and the result populates the form.
2. **Given** the same row is reopened, **when** LLM Judge would run, **then** the cached result is reused — no second LLM call.
3. **Given** a row with `feedback.thumbs='up'`, **when** the reviewer opens the drawer, **then** the eval card shows the dataset selector pre-checked with the user's preferred default eval set, `case_type='typical'`, `label='good'`, and `expected_response` pre-filled with `agent_output` verbatim.

---

## Functional Requirements

- **FR-101 Playbook entity**: SQLite table `playbook_entries(id PK, agent_name NOT NULL, rationale TEXT, source_eval_entry_id TEXT, confidence TEXT CHECK IN ('high','medium','low'), model_version_observed TEXT, created_by TEXT, created_at TEXT, updated_at TEXT, archived_at TEXT)`.
- **FR-102 Capture trigger**: A `playbook_capture: bool` flag on the eval-entry create payload. When `true`, after the entry persists, a new playbook row is inserted with the judge's `overall_rationale` (or reviewer's `remarks` if no judge result).
- **FR-103 Auto-check on bad**: The frontend checkbox MUST be pre-checked if `reviewer.label === 'bad'`.
- **FR-104 Per-agent scope**: Playbook list and judge prompt injection MUST filter by `agent_name`.
- **FR-105 Token budget**: Playbook injection MUST fit within ~1,500 tokens (`tiktoken` count). Strategy: order by `(confidence DESC, created_at DESC)`, prepend until adding the next entry would exceed the budget, then stop.
- **FR-106 Archive semantics**: Archived entries MUST NOT appear in the judge prompt nor in the default list view (toggled by `?include_archived=true`).
- **FR-107 Feedback mapping**: New YAML block `platform.feedback_mapping: { rating_field, rating_scale, comment_field, thumbs_field }`. Each field is a path that resolves against either `row.declared` (declared columns) or the enrichment results.
- **FR-108 Feedback checks**: Two new check types `negative_feedback_present` and `positive_feedback_present`, both reading via `feedback_mapping`. They are auto-registered ONLY if `feedback_mapping` is non-null in config.
- **FR-109 Enrichment wiring**: The existing `platform.enrichment` block MUST actually fetch per row (async, with cache + retry + on_failure policy) and merge the result into `row.declared` so that filters, checks, AND `feedback_mapping` paths can reference enrichment fields.
- **FR-110 Auto-judge on 👎**: Frontend `ReviewPanel` MUST detect rows whose feedback resolves to negative (per `feedback_mapping`) and trigger `POST /api/checks/judge` on first drawer open if no cached result exists.
- **FR-111 Pre-fill on 👍**: Frontend MUST pre-check the dataset selector, set `case_type='typical'`, `label='good'`, `expected_response = agent_output` for positive-feedback rows.
- **FR-112 Feature-flag fallback**: When `feedback_mapping` is absent, FR-108 / FR-110 / FR-111 MUST be silently skipped — no warnings, no broken UI elements.

## Success Criteria

- **SC-101**: A reviewer captures a playbook entry from a 👎 case in ≤ 2 clicks (the auto-check + the existing Add-to-eval-set button).
- **SC-102**: After 10 playbook entries are seeded for `act`, a fresh LLM Judge call's prompt size is < 8,000 tokens AND the playbook section is < 1,500 tokens.
- **SC-103**: When `feedback_mapping` is configured against a stub server, the table column for rating populates within 2 seconds of a page load (cache miss) and < 50 ms (cache hit).
- **SC-104**: When the SketchUp config has `feedback_mapping` absent (current state), no part of the UI breaks and no error logs are emitted.
- **SC-105**: Auto-judge on first open of a 👎 row completes in < 60 s for the typical SketchUp trajectory.

## Key Entities

- **PlaybookEntry** — durable per-agent learned wisdom. Per FR-101.
- **FeedbackMapping** — config block declaring which fields are user feedback. Per FR-107.
- **EnrichmentJoin (existing)** — gains real wiring: cache, retry, on_failure. Per FR-109.
- **AutoJudgeTrigger** — frontend-only logical entity: per-row dedup of "did we already auto-judge this 👎 row this session?" Backed by the existing check_results cache for cross-session dedup.
