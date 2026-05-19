# Feature Specification: Judge v2 + Eval Set CRUD

**Feature Branch**: `003-judge-v2-and-eval-sets`
**Created**: 2026-05-18
**Status**: Draft
**Input**: User description: Upgrade the LLM Judge to score four new pillars from the Google Agent Quality whitepaper (Tool-Response Interpretation, Trajectory Efficiency, Robustness, RAG Quality). Replace the current flat `required_tools`/`forbidden_tools` lists with a single ordered, drag-reorderable Expected Trajectory whose steps each carry a status (required / forbidden / optional / not-necessary). Rename "Auto-Analyze selected" → "Summarize" and "Analyze with AI" → "LLM Judge". Rename "Dataset" to "Eval Set" everywhere in the UI; add new `/api/eval-sets/*` routes that alias the existing `/api/datasets/*`. Provide an Eval Set Detail Page with full CRUD on entries, including a "+ Add manual entry" modal so reviewers can author NSFW / red-team / adversarial cases that didn't come from a real session. Tag every entry with a `case_type` (typical / edge / adversarial / nsfw).

## Clarifications

### Session 2026-05-18

- Q: How should Expected Tools be modeled? → A: **Ordered list of steps**, each `{name, status: required|forbidden|optional|not_necessary, args_constraint?, order: int}`. Reviewer can drag-reorder. LLM Judge pre-fills the list with `status=required` and an `order` derived from the actual trajectory. The legacy flat `required[]` / `forbidden[]` lists are deprecated but still accepted on `POST` for back-compat.
- Q: What dimensions does Judge v2 score? → A: Four new dimensions on top of the existing overall score and rationale: `tool_response_interpretation`, `trajectory_efficiency`, `robustness`, `rag_quality`. Each is `{status: pass|warn|fail, score: 1-5|null, rationale: str}`. `rag_quality` is `null` when the trajectory contains no retrieval steps.
- Q: What rename scope for Dataset → Eval Set? → A: **UI labels + new `/api/eval-sets/*` routes that alias the existing `/api/datasets/*`**. Storage table stays `datasets` to avoid migration risk. JSONL sidecar dir stays `/app/data/datasets/`. Old endpoints continue to work for back-compat.
- Q: Eval Set Detail page scope? → A: Full CRUD — list, view, add manual entry, edit existing entry, delete (soft-delete via existing `deleted_at` column).
- Q: What is `case_type`? → A: `typical | edge | adversarial | nsfw`. Default `typical`. Manual entries default to `adversarial`. Studio-side runners can filter test cases by type.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Judge v2 produces a richer rubric (Priority: P1) 🎯

A reviewer opens a session, selects a message, and clicks **LLM Judge** (renamed from "Analyze with AI"). The judge returns the existing overall score and rationale **plus** four new dimensions: Tool-Response Interpretation, Trajectory Efficiency, Robustness, and (when retrieval steps are present) RAG Quality. Each dimension is shown as a chip with a status pill (✓ pass / ⚠ warn / ✗ fail), an optional 1–5 score, and a one-paragraph rationale. The reviewer can edit any rationale before saving the entry to an Eval Set.

**Why this priority**: The Google whitepaper explicitly identifies these four dimensions as the most-missed failure modes in agent evaluation. Capturing them at curation time is the highest-leverage upgrade we can ship without touching the platform side.

**Independent Test**: Take a known-bad row (the existing SketchUp `act` agent that produced an empty reply with no tool calls). Click LLM Judge. Confirm the response now includes all four new dimensions, that `rag_quality` is `null` (no retrieval), that `robustness.status = fail`, and that the rationales reference specific events from the trajectory.

**Acceptance Scenarios**:

1. **Given** a row with a complete trajectory, **when** LLM Judge runs, **then** the response includes `tool_response_interpretation`, `trajectory_efficiency`, `robustness`, and `rag_quality` keys (with `rag_quality = null` if no retrieval).
2. **Given** a row whose trajectory contains a retrieval span (tool name matches `retrieve|search|rag|vector`), **when** LLM Judge runs, **then** `rag_quality` is non-null and the rationale references the retrieved-content quality.
3. **Given** an LLM Judge error (timeout / 5xx), **when** the reviewer clicks the button, **then** a clear error banner appears with the provider name and timeout (matches the 001 pattern); previously cached judge results are not lost.

---

### User Story 2 — Expected Trajectory replaces required/forbidden lists (Priority: P1)

In the eval card, the legacy "Required tools" and "Forbidden tools" comma-separated inputs are gone. In their place: a single **Expected Trajectory** widget — an ordered list of step rows, each with a tool name, a status dropdown (required / forbidden / optional / not_necessary), an optional args constraint, and a drag handle. The list is pre-filled by LLM Judge from the actual trajectory with all steps as `status=required` in chronological order. The reviewer reorders, marks unwanted steps as `forbidden` or `not_necessary`, adds missing steps with `+ Add step`, and edits as needed.

**Why this priority**: The flat lists hide ordering — the most common reviewer complaint about the v1 UX. They also can't express "this tool was called but should not have been" without losing its position in the trajectory. The ordered model fixes both.

**Independent Test**: Create an eval entry with a 5-step trajectory, mark step 3 as forbidden and step 5 as optional, drag step 2 to position 4, save. Reload the entry. Confirm the order, statuses, and args constraints persist exactly.

**Acceptance Scenarios**:

1. **Given** a fresh row with 4 actual tool calls, **when** LLM Judge runs, **then** the Expected Trajectory shows 4 ordered steps, all `status=required`, in trajectory order.
2. **Given** an Expected Trajectory step with `status=forbidden`, **when** the entry is saved and re-fetched, **then** the step is preserved with its order index and forbidden status.
3. **Given** a legacy entry posted with the old `required: [...]` / `forbidden: [...]` shape, **when** the backend receives it, **then** it converts to the new ordered shape on save (required entries first in array order, then forbidden, all `optional` by default for the args).

---

### User Story 3 — UI rename: Dataset → Eval Set (Priority: P1)

Every UI surface that currently says "Dataset" now says "Eval Set". The nav tab, the button on the eval card, the page title, table headers, modal titles, JSON export filename. The dataset-name text input on the eval card becomes a **dropdown of existing eval set names** with a "Create new…" option that reveals an inline text input. Backend gains `/api/eval-sets/*` routes that 1:1 alias the existing `/api/datasets/*`; old routes continue responding for back-compat.

**Why this priority**: Eliminates terminology drift. The Google paper, Trimble Studio's UI ("Select Test Set"), and our own conversation use the same word for the same thing. Reviewers were creating typos in dataset names — a dropdown stops that.

**Independent Test**: Search the rendered UI for "Dataset" — should be zero matches except the legacy export filename. Hit `/api/eval-sets` and `/api/datasets` — both must return identical payloads.

**Acceptance Scenarios**:

1. **Given** an empty backend, **when** the reviewer types "regression-may" in the new field, **then** the dropdown shows "+ Create eval set: regression-may" and selecting it creates the set on first save.
2. **Given** existing eval sets `[a, b, c]`, **when** the reviewer opens the dropdown, **then** all three appear and can be multi-selected (one entry can be in multiple eval sets, matching today's `dataset_names: list[str]` field).
3. **Given** a client still calling `POST /api/datasets/entries`, **when** the request arrives, **then** the response is identical to `POST /api/eval-sets/entries`.

---

### User Story 4 — Eval Set Detail page with full CRUD (Priority: P2)

A reviewer navigates to the Eval Sets nav tab and clicks an eval set. They see a paginated, filterable list of entries with columns for `case_type`, `agent_name`, `label`, judge score, reviewer, created_at. They can:

- Click an entry to view it in a read-only side panel.
- Click **Edit** to open the same eval card UI used during session review, pre-filled with the entry's current state.
- Click **Delete** to soft-delete (sets `deleted_at`).
- Click **+ Add manual entry** to author an entry from scratch (NSFW / red-team / adversarial cases that didn't come from a real session).

**Why this priority**: Without this, the only way to fix a typo or add a red-team case is to delete the eval set and rebuild it. Studio's Test Set import will eventually require manual entries for adversarial cases.

**Independent Test**: Create an eval set with 3 entries via session review. Open the detail page. Edit entry 2's `expected_response`. Delete entry 1. Add a manual `case_type=nsfw` entry. Re-export the eval set and confirm 3 entries (1 deleted, 1 edited, 1 manual) with correct `case_type` values.

**Acceptance Scenarios**:

1. **Given** an eval set with 50 entries, **when** the detail page loads, **then** entries are paginated 25/page with filters for `case_type` and `label`.
2. **Given** a manual entry where `captured.user_input` is the only required field, **when** saved, **then** `captured.agent_output = null`, `captured.tool_trace = []`, `case_type = adversarial` by default.
3. **Given** a deleted entry, **when** the eval set is JSON-exported, **then** the deleted entry is excluded.

---

## Functional Requirements

- **FR-001 Judge v2 schema**: `JudgeReport` MUST include `overall_score`, `overall_rationale`, `tool_response_interpretation`, `trajectory_efficiency`, `robustness`, `rag_quality`. Each new dimension is `{status: 'pass'|'warn'|'fail', score: int|null, rationale: str}` or `null`.
- **FR-002 RAG conditional**: `rag_quality` MUST be `null` if and only if the trajectory contains no step whose name matches `^(retrieve|search|rag|vector|index|knowledge|kb)`.
- **FR-003 Expected Trajectory primitive**: `expected_trajectory` MUST be a list of `{name: str, status: 'required'|'forbidden'|'optional'|'not_necessary', order: int, args_constraint: str|null}`. `order` MUST be unique within an entry; deletes do not renumber.
- **FR-004 Back-compat for legacy lists**: `POST /api/eval-sets/entries` and `POST /api/datasets/entries` MUST accept the legacy `required: list[str]` / `forbidden: list[str]` shape and convert to `expected_trajectory` internally. Conversion: required first in submitted order, then forbidden, all `args_constraint=null`.
- **FR-005 Dropdown source**: `EvalSetSelector` MUST source its options from `GET /api/eval-sets`. Inline "Create new" creates a set on first entry save (no eager creation).
- **FR-006 Soft delete**: `DELETE /api/eval-sets/{name}/entries/{id}` MUST set `deleted_at`. Subsequent GETs MUST exclude soft-deleted entries unless `?include_deleted=true`.
- **FR-007 case_type field**: Every entry MUST have `case_type ∈ {'typical', 'edge', 'adversarial', 'nsfw'}`. Manual entries default to `'adversarial'`; session-derived entries default to `'typical'`.
- **FR-008 Route aliasing**: `/api/eval-sets/*` MUST return identical responses to `/api/datasets/*` for the lifetime of v2.x. Both routes MUST be exercised by tests.
- **FR-009 No DB migration**: All schema additions MUST be `ALTER TABLE … ADD COLUMN` with NULL defaults so existing rows remain valid.
- **FR-010 Token budget**: Judge v2 prompt MUST stay under 8k tokens for the typical SketchUp row (~3k trajectory). Verified by `tiktoken` count in tests.

## Success Criteria

- **SC-001**: After Phase A+B ships, opening LLM Judge on a 👎 SketchUp row returns all four new dimensions in <60s and the reviewer can save the entry with the new shape in <90s end-to-end.
- **SC-002**: Reviewers using the Expected Trajectory widget complete a 5-step trajectory edit (reorder + mark forbidden + add a step) in <30s.
- **SC-003**: 100% of existing 002-era entries are readable via the new `/api/eval-sets/{name}/entries` endpoint without backfill.
- **SC-004**: Zero "Dataset" references remain in user-facing UI strings (verified by a grep test in CI).
- **SC-005**: One-click NSFW manual-entry authoring works without a real session: new entry persists, exports correctly, includes `case_type=nsfw`.

## Key Entities

- **JudgeReport** — output of one LLM Judge call. New shape per FR-001.
- **ExpectedTrajectoryStep** — `{name, status, order, args_constraint}`. Replaces flat lists per FR-003.
- **EvalEntry v2.1** — adds `case_type`, `expected_trajectory`, deprecates `expected_tools.required` / `forbidden`. Back-compat per FR-004.
- **EvalSet** — unchanged conceptually; renamed in UI; new alias routes per FR-008.
