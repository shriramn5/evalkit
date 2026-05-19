# Implementation Plan: Agent-Type-Aware Evaluation + Generated Insights

**Branch**: `005-agent-type-and-insights` · **Spec**: [spec.md](spec.md) · **Status**: Phases G–J implemented

## Constitution check

- ✅ Spec-driven: spec.md ships before code lands on main; this plan annotates after-the-fact phases (G–J) but each maps 1:1 to a spec FR.
- ✅ Single source of truth (SQLite). New fields are additive (`datasets.agent_type` column + JSON-document additions). New tables (`prompt_suggestions`) follow the same `CREATE TABLE IF NOT EXISTS` + idempotent ALTER pattern as 003/004.
- ✅ Operator-friendly: agent types declared in YAML, override per-entry from the UI; no DB schema decisions hidden behind code.
- ✅ Safe-by-default: prompt suggestions are persisted as `proposed`; backend has no path to push them to a live agent.
- ✅ Type-aware judge prompts are pure-additive — when `agent_type` is null/unknown, the judge falls back to the existing prompt verbatim.

## Phase plan

| Phase | Bundle | Touches |
|---|---|---|
| **G** | Backend: agent_types config + `agent_type` on entry + `pillar_scores` + type-aware judge prompts | `config/models.py`, `api/datasets.py`, `api/eval_sets.py`, `checks/judge/judge_v2.py`, `adapters/storage/sqlite_adapter.py` |
| **H** | Backend: `POST /api/insights/generate` + `prompt_suggestions` CRUD | `api/insights.py` (new), `adapters/storage/sqlite_adapter.py`, `main.py` |
| **I** | Frontend: AgentTypeSelector + PillarScorecard + Generate Insights button + InsightsPanel | `components/ReviewPanel/{AgentTypeSelector,PillarScorecard,InsightsPanel,MessageEvalCard}.jsx`, `api/client.js` |
| **J** | Frontend: Agents page + nav tab + eval-set roll-up header | `components/Agents/AgentsPage.jsx` (new), `components/EvalSets/EvalSetDetailPage.jsx`, `App.jsx` |

## Architectural decisions

### Where does `agent_type` live?

- **Config**: `platform.agent_types` is the source of truth for "what type is this agent".
- **Entry**: every persisted `datasets` row carries `agent_type` so we can filter without re-resolving against config (which may have changed since save).
- **Override**: the eval-card selector writes the override into the entry document. Reviewer wins — their override is what gets stored. There is no "auto-recompute" on PATCH; if config changes after save, old entries keep their declared type.

### Type-aware judge prompts

- Single concatenated string: `[type-guidance]\n\n[playbook-section]\n\n[base rubric]`.
- Type guidance is plain English — no schema change to the model's required JSON output. The base rubric stays the 5-dimension shape from spec 003.
- If `agent_type` is null/missing, no guidance line is added. Judge behavior is identical to spec 003.

### Generate Insights = one LLM call, three artifacts

- One round-trip is cheaper and produces consistent reasoning across the three sections.
- The endpoint takes UI-side context (already in the browser) instead of refetching from the platform — this keeps `POST /api/insights/generate` fast and avoids paging the messages API for a known message id.
- Server-side rule (FR-207) enforces the prompt-suggestion gate so a buggy/jailbroken model can't sneak prompt edits into a `label=good` row.

### Prompt suggestions never auto-ship

- New SQLite table; status state machine `proposed → accepted | rejected | archived`. No "deployed" state on purpose — deployment is out of scope.
- The Agents page is the triage UI. Accepted entries are exported by hand (e.g. copied into the agent's prompt file in a PR).
- This is the only spec where a backend feature is intentionally *less capable* than what the data model could support — see FR-210.

### Pillar scores

- Reviewer-editable always. LLM judge "Apply" only fills empty cells. This matches the user's stated preference: the four pillars are a reviewer-owned scorecard with optional AI assistance, not an AI-driven score.
- Scores live in the entry document (JSON) — no new column. Roll-up computation runs client-side over visible entries; cheap because page size is bounded at 500.

## Open questions deferred to a future spec

- **3D-geometry metrics** (Chamfer, IoU, SSIM): scoped out per the clarification. Multimodal types currently change *prompts*, not *metrics*.
- **Prompt-suggestion auto-export** (e.g. open a PR against the agent's prompt repo): out of scope. Today: copy + paste.
- **Per-pillar weighting by agent type** (e.g. weight Safety more for adversarial cases): not implemented. Current pillar averages are unweighted means.
