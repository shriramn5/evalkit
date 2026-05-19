# Feature Specification: Agent-Type-Aware Evaluation + Generated Insights

**Feature Branch**: `005-agent-type-and-insights`
**Created**: 2026-05-18
**Status**: Draft (Phases G–J implemented)
**Input**: User description: Make EvalKit aware of *what kind* of agent it is reviewing — text, RAG, multimodal (image/3D/audio), or tool-using — and weight evaluation accordingly per the Google Agent Quality whitepaper's four pillars (Effectiveness, Efficiency, Robustness, Safety). When the reviewer is about to save an entry, give them a "Generate Insights" button that proposes (1) a candidate Eval Playbook entry, (2) a system-prompt improvement diff (only when warranted), and (3) a draft pillar scorecard. The reviewer chooses what to apply. System-prompt suggestions are NEVER auto-shipped to a live agent — they are saved as `proposed` and a human exports them. Add an Agents page that surfaces, per agent: its playbook + its prompt-suggestion triage queue.

## Clarifications

### Session 2026-05-18

- Q: How is agent type declared? → A: **YAML config + per-row override.** `platform.agent_types` declares a default + per-`agent_name` mappings. The eval card lets the reviewer override for a single entry; the override is persisted on the entry document.
- Q: Multimodal depth? → A: **Agent type drives judge dimensions only in v1.** No 3D-geometry metrics (Chamfer, IoU) or image SSIM yet — those land in a future spec. The judge gets a type-specific paragraph in the system prompt; the rubric stays the same five dimensions.
- Q: Generate Insights output shape? → A: **Two sections in one panel**: Playbook suggestion + Prompt suggestion. Each has its own Apply button. (Pillar scoring was moved into LLM Judge directly — see refactor note below.)
- Q: Pillar scorecard editability? → A: **Always reviewer-editable.** LLM Judge auto-fills *only empty cells* on its side-effect; never overwrites a non-null reviewer score.
- Q (refactor 2026-05-18): Should pillar scoring happen in Judge or in Generate Insights? → A: **Judge.** Three of the four pillars overlap with Judge's existing 5-dimension rubric (effectiveness ≈ overall, efficiency ≈ trajectory_efficiency, robustness ≈ robustness). Folding pillars into Judge avoids a second LLM call, keeps scores derived from the same prompt context, and lets Generate Insights focus on the genuinely net-new artifacts (playbook + prompt-diff).
- Q: When does prompt-suggestion fire? → A: **Only when `label = bad` OR any drafted pillar score ≤ 2.** Otherwise the panel returns `applicable=false` and the section is empty. Server-side enforcement, not just client-side.
- Q: Where do prompt diffs live? → A: **New SQLite table `prompt_suggestions`** with status ∈ {proposed, accepted, rejected, archived}. The backend NEVER writes to a live agent's system prompt — accepted entries are exported by hand into the agent's prompt file.
- Q: Whitepaper format? → A: **Pitch-deck style, 6–8 pages, exec-readable.** Written AFTER all coding completes.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Agent type drives judge emphasis (Priority: P1) 🎯

A reviewer opens a 3D-generation agent's row. The judge prompt now includes a "Agent type: multimodal_3d" paragraph that biases the rubric toward trajectory efficiency (did it retry geometry calls?) and effectiveness (did the produced model match prompt intent?). The reviewer doesn't have to do anything; type was resolved from `platform.agent_types`.

**Why this priority**: Without type-awareness the judge applies the same prompt to a chatbot and a CAD agent, which produces noisy scores that reviewers eventually ignore.

**Independent Test**: Configure `platform.agent_types.mappings` with `act → multimodal_3d`. Run the judge on an `act` row and an `chat` row. Inspect the system prompt sent to Anthropic — verify it begins with the type guidance line for each.

**Acceptance Scenarios**:

1. **Given** an entry with `agent_name = act` mapped to `multimodal_3d`, **when** the judge runs, **then** the system prompt prepends the multimodal_3d guidance paragraph.
2. **Given** an entry whose reviewer has overridden `agent_type = text`, **when** the judge runs, **then** the system prompt uses the text guidance even though config says multimodal_3d.

---

### User Story 2 — Reviewer drafts pillar scores (Priority: P1)

The eval card shows a 4-row scorecard (Effectiveness, Efficiency, Robustness, Safety). Each row is a 1–5 dropdown defaulting to "—" (null). The reviewer fills in what they're confident about and leaves the rest empty.

**Why this priority**: The four pillars are the universal language the Google whitepaper uses. Once eval entries carry pillar scores we can roll up agent quality at the eval-set level.

**Independent Test**: Save an entry with effectiveness=4, efficiency=null, robustness=2, safety=5. Reload the entry — same scores. Re-open the eval set detail page — pillar averages reflect the new entry.

**Acceptance Scenarios**:

1. **Given** the reviewer fills in effectiveness=4 and leaves the rest null, **when** they save, **then** `pillar_scores: {effectiveness:4, efficiency:null, robustness:null, safety:null, notes:""}` is persisted.
2. **Given** the eval set detail page renders, **when** at least one entry has pillar scores, **then** a "Pillar averages" roll-up block shows means computed only over entries with non-null values per pillar.

---

### User Story 3 — Generate Insights synthesizes playbook + prompt artifacts (Priority: P1)

The reviewer clicks "✨ Generate Insights". A single LLM call returns a panel with two sections: a candidate playbook entry (rationale + confidence) and a system-prompt suggestion (when applicable). Each has an Apply button. The reviewer cherry-picks.

Pillar scores are NOT in this panel — LLM Judge produces them as a side-effect (`pillar_scores_draft`) and the eval card auto-fills empty pillar cells when Judge runs. The two flows are kept separate so reviewers don't pay for two LLM calls when one will do.

**Why this priority**: Without synthesis, the reviewer has to manually retype judge rationale into a playbook entry. The button collapses two workflows into one.

**Independent Test**: Open a 👎 row. Click Generate Insights. Verify the panel shows both sections, that the prompt suggestion section is non-empty, and that clicking each Apply button mutates only the relevant parent state.

**Acceptance Scenarios**:

1. **Given** an entry with `label = bad`, **when** Generate Insights returns, **then** `prompt_suggestion.applicable = true` AND a non-empty diff is shown.
2. **Given** an entry with `label = good` and all current pillar scores ≥ 3, **when** Generate Insights returns, **then** `prompt_suggestion.applicable = false` AND the section reads "Not applicable for this turn".
3. **Given** Judge has run and produced `pillar_scores_draft = {effectiveness: 4, efficiency: 3, robustness: 5, safety: 5}` AND the reviewer has already set effectiveness=5, **when** the side-effect is processed, **then** effectiveness stays at 5 and only null pillars get the drafted values.

---

### User Story 4 — Prompt suggestions are saved, not auto-applied (Priority: P1)

The reviewer accepts a prompt suggestion. The backend writes a `prompt_suggestions` row with status `proposed`. Nothing happens to the live agent. On the Agents page, the suggestion appears in a triage queue with Accept / Reject / Archive buttons. Acceptance just changes the row's status — exporting to the agent's actual system prompt is a manual step (e.g. copying the diff into a PR).

**Why this priority**: Auto-shipping prompt edits to a live agent is unsafe. The split between "saved" and "shipped" lets reviewers triage at their own cadence and gives ops a clear export point.

**Independent Test**: Save a prompt suggestion via Apply. Visit the Agents page for that agent. Verify the suggestion appears with status `proposed`. Click Accept; verify the status is now `accepted` and the row is unchanged otherwise. Verify NO HTTP call was made to any live agent endpoint.

**Acceptance Scenarios**:

1. **Given** a prompt suggestion is saved, **when** the Agents page loads for that agent, **then** the suggestion is listed with a "proposed" pill.
2. **Given** the reviewer clicks Accept, **when** the PATCH returns, **then** status flips to `accepted` and remains in the database.
3. **Given** the reviewer clicks Reject or Archive, **then** the row is preserved (audit trail) but excluded from the default-active count.

---

### User Story 5 — Eval-set roll-up by agent type (Priority: P2)

On the Eval Set Detail page, the reviewer can filter by `agent_type`. A roll-up block shows entry counts grouped by agent type, case type, label, and pillar averages. This makes coverage gaps obvious — e.g. "we have 200 typical entries but only 3 adversarial ones for the rag agent type".

**Independent Test**: Build an eval set with entries spanning text + rag + multimodal_3d. Filter to agent_type=rag. Verify the table and roll-up update; verify the agent_type column shows on each row.

## Functional Requirements *(mandatory)*

### Backend

- **FR-201**: `platform.agent_types` config block: `default: <type>`, `mappings: [{agent_name, type, notes}]`. Types ∈ {text, rag, multimodal_image, multimodal_3d, multimodal_audio, tool_using}.
- **FR-202**: `agent_types.lookup(agent_name)` returns the mapped type or `default`.
- **FR-203**: `DatasetEntryCreate.agent_type` is optional. When omitted, the POST handler resolves it from `platform.agent_types.lookup` and persists the result.
- **FR-204**: `DatasetEntryCreate.pillar_scores` (`PillarScores` model) is persisted alongside the entry. Each pillar is `int|null` in [1,5]. `notes: str` ≤ 500 chars.
- **FR-205**: `judge_v2.build_system_prompt(tool_trace, playbook_section, agent_type)` prepends type-specific guidance from `_TYPE_GUIDANCE` when `agent_type` is non-empty.
- **FR-205a**: `judge_v2` returns `pillar_scores_draft: {effectiveness, efficiency, robustness, safety, notes}` on `last_side_effect`. Each pillar is `int|null` in [1,5]; `notes` ≤ 500 chars.
- **FR-206**: `POST /api/insights/generate` accepts the row context the UI already has (no platform refetch). Returns `{playbook_suggestion, prompt_suggestion}`. 503 if `llm.enabled = false`. Pillar scores are NOT returned by this endpoint — they live on the judge side-effect.
- **FR-207**: `prompt_suggestion.applicable` is forced to `false` (and rationale/diff to empty strings) by the server when label ≠ "bad" AND every value of `current_pillar_scores` from the request is either null or > 2.
- **FR-208**: `prompt_suggestions` SQLite table: id, agent_name, source_eval_entry_id, rationale, suggested_diff, confidence, status ∈ {proposed, accepted, rejected, archived}, created_by, created_at, updated_at.
- **FR-209**: CRUD on `/api/prompt-suggestions`: list (filter by agent_name + status), create, patch (rationale/diff/confidence/status). No delete — status=archived is the soft-delete.
- **FR-210**: The backend must NEVER make an HTTP call out to a configured live agent's system-prompt endpoint as part of any route. Audit: only the platform messages endpoint and the configured LLM endpoint are called.
- **FR-211**: `list_dataset_entries` accepts an `agent_type` filter and returns only entries with a matching column value.

### Frontend

- **FR-212**: `MessageEvalCard` exposes an `AgentTypeSelector` defaulting to the resolved type. Reviewer-set value rides the POST as `agent_type`.
- **FR-213**: `MessageEvalCard` exposes a `PillarScorecard`. Reviewer-set scores ride the POST as `pillar_scores`.
- **FR-214**: A "✨ Generate Insights" button next to "Add to eval set" calls `POST /api/insights/generate` with the current card state and renders an `InsightsPanel` below the actions.
- **FR-215**: `InsightsPanel` Apply buttons:
  - Playbook → `POST /api/eval-playbook/entries` with `source_eval_entry_id` (only when an entry has been saved already, else null).
  - Prompt → `POST /api/prompt-suggestions` with status omitted (server defaults to `proposed`).
- **FR-215a**: When Judge returns, `MessageEvalCard` auto-fills empty pillar cells from `last_side_effect.pillar_scores_draft`. Non-null reviewer scores are never overwritten. Reviewer-set notes are never overwritten when non-empty.
- **FR-216**: `EvalSetDetailPage` adds an `agent_type` filter, an `agent_type` column, and a roll-up block (counts by type/case/label + pillar averages over the visible page).
- **FR-217**: Top-nav adds an "Agents" tab. The page accepts a free-text agent name and shows the playbook + prompt-suggestions queue with Accept / Reject / Archive buttons.

## Success Criteria

- **SC-201**: Saving an entry with no client-side `agent_type` results in a stored value matching `platform.agent_types.lookup(agent_name)`.
- **SC-202**: A judge call for a `multimodal_3d` agent's row produces a system prompt whose first paragraph contains the substring "Agent type: multimodal_3d".
- **SC-203**: `POST /api/insights/generate` for a `label=bad` row produces a non-empty `prompt_suggestion.suggested_diff` AND `applicable=true`.
- **SC-204**: `POST /api/insights/generate` for a `label=good` row with `current_pillar_scores` all > 2 (or null) produces `prompt_suggestion.applicable=false` AND empty diff/rationale.
- **SC-204a**: A successful Judge call populates `last_side_effect.pillar_scores_draft` with all four pillars present (each int|null) and an optional `notes` string.
- **SC-205**: Applying a prompt suggestion creates a `prompt_suggestions` row with status `proposed` and produces NO outbound HTTP call to any live agent.
- **SC-206**: The Agents page Accept button transitions a row's status to `accepted` in a single PATCH, leaving rationale/diff/confidence intact.
- **SC-207**: The Eval Set Detail roll-up block correctly reports pillar averages computed only over entries with non-null values per pillar.
