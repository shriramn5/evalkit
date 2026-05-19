# Tasks: Agent-Type-Aware Evaluation + Generated Insights

**Branch**: `005-agent-type-and-insights` · **Spec**: [spec.md](spec.md) · **Plan**: [plan.md](plan.md)

Status legend: ✅ done · 🟡 partial · ⏳ deferred to a future spec

## Phase G — Backend type awareness + pillar scorecard

- ✅ Add `AgentTypeLiteral`, `AgentTypeMapping`, `AgentTypesConfig` to `backend/config/models.py`. Hang `agent_types: AgentTypesConfig` off `PlatformConfig`.
- ✅ Add `AgentType`, `PillarScores` to `backend/api/datasets.py`. Extend `DatasetEntryCreate` and `DatasetEntryPatch` with `agent_type` + `pillar_scores`.
- ✅ POST handler resolves `agent_type` server-side when reviewer didn't override (FR-203).
- ✅ `list_entries_in_dataset` accepts `agent_type` filter; same on `/eval-sets/{name}/entries`.
- ✅ SQLite migration: `ALTER TABLE datasets ADD COLUMN agent_type TEXT` + index. Idempotent under `OperationalError`.
- ✅ `create_dataset_entry` and `update_dataset_entry` write the new column.
- ✅ `list_dataset_entries` filters on `agent_type`.
- ✅ `judge_v2.build_system_prompt` accepts `agent_type` and prepends `_TYPE_GUIDANCE[agent_type]` when non-empty (FR-205).
- ✅ Judge call site resolves `agent_type` from row override → `cfg.platform.agent_types.lookup(agent_name)`.

## Phase H — Insights endpoint + prompt_suggestions CRUD

- ✅ Create `backend/api/insights.py`:
  - ✅ `POST /insights/generate` (FR-206). 503 when `llm.enabled = false`.
  - ✅ Server-enforced FR-207 gate: `applicable = false` unless `label='bad'` OR any drafted pillar ≤ 2.
  - ✅ `GET/POST/PATCH /prompt-suggestions` (FR-209).
- ✅ SQLite: `CREATE TABLE IF NOT EXISTS prompt_suggestions` + indexes.
- ✅ Storage methods: `create_prompt_suggestion`, `list_prompt_suggestions`, `get_prompt_suggestion`, `update_prompt_suggestion`. No delete by design.
- ✅ Wire `insights_api.router` into `main.py` under `/api`. Inject `get_storage` shim.
- ✅ Smoke test: `curl -i POST /api/insights/generate` returns 401 without auth (router mounted).

## Phase I — Frontend: AgentTypeSelector + PillarScorecard + Generate Insights

- ✅ `components/ReviewPanel/AgentTypeSelector.jsx`: single dropdown over the 6 types.
- ✅ `components/ReviewPanel/PillarScorecard.jsx`: 4-row 1–5 scorecard with color-coded chips and an editable notes textarea.
- ✅ `components/ReviewPanel/InsightsPanel.jsx`: 3-section panel with per-section Apply buttons.
- ✅ `MessageEvalCard.jsx`:
  - ✅ Imports + state for agentType, pillarScores, insights, insightsLoading, insightsErr.
  - ✅ `generateInsights` handler calls `api.generateInsights(...)`.
  - ✅ `applyPlaybookSuggestion`: `POST /api/eval-playbook/entries`.
  - ✅ `applyPillarsDraft`: fills empty pillars only.
  - ✅ POST body now includes `agent_type` + `pillar_scores`.
  - ✅ JSX: agent-type selector next to case-type, pillar scorecard below trajectory, "✨ Generate Insights" button next to "Add to eval set", panel below actions.
- ✅ `api/client.js`: `generateInsights`, `listPromptSuggestions`, `createPromptSuggestion`, `patchPromptSuggestion`.

## Phase J — Frontend: Agents page + nav tab + eval-set roll-up

- ✅ `components/Agents/AgentsPage.jsx`: free-text agent name input → playbook list (top 10) + prompt-suggestion triage queue with Accept / Reject / Archive.
- ✅ `App.jsx`: `Agents` nav tab; routes to `<AgentsPage />`.
- ✅ `EvalSetDetailPage.jsx`:
  - ✅ Adds `AGENT_TYPE_OPTIONS`, `filterAgentType` state, threads through `listEvalSetEntries`.
  - ✅ Adds `agent_type` column to the table.
  - ✅ Adds page-level roll-up block: counts by agent type / case type / label, plus pillar averages over the visible page.

## Verification

- ✅ Backend boots clean (`/api/health` 200) after rebuild.
- ✅ SQLite shows the new `agent_type` column on `datasets` AND the new `prompt_suggestions` table.
- ✅ `POST /api/insights/generate` returns 401 without auth (route mounted; LLM not exercised in smoke test).
- ✅ Vite serves all four new frontend modules without rebuild after restart.
- ⏳ End-to-end UI validation (open SketchUp row → generate insights → apply each section → verify DB state) — manual reviewer pass.

## Refactor 2026-05-18 — pillar scoring moved into Judge

- ✅ `judge_v2`'s rubric prompt now also asks for a `pillar_scores` block; `last_side_effect` returns `pillar_scores_draft`.
- ✅ `/api/insights/generate` no longer returns `pillar_scores_draft`. Pillar gate uses `current_pillar_scores` from the request body.
- ✅ `MessageEvalCard.runJudge` auto-fills empty pillar cells from `last_side_effect.pillar_scores_draft`.
- ✅ `InsightsPanel` removed the third pillar section + Apply button.
- ✅ Spec + contracts updated to reflect the move.

**Why**: 3 of 4 pillars overlap with Judge's existing 5 dimensions; running Judge already produces the context. Splitting the LLM call across two endpoints was redundant.

## Out of scope / future spec candidates

- ⏳ 3D-geometry metrics (Chamfer, IoU) and image SSIM scoring — multimodal types currently change *prompts*, not *metrics*.
- ⏳ Auto-export of accepted prompt suggestions into agent prompt repos — today this is copy-paste only (FR-210).
- ⏳ Per-pillar weighting based on agent type or case type — current averages are unweighted means.
- ⏳ Audit log of who-flipped-what on a `prompt_suggestion` — current `updated_at` only records the latest change.
