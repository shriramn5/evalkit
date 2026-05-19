# EvalKit
## A self-hosted, spec-driven evaluation system for conversational AI agents

*A pitch-deck-style whitepaper for engineering leaders, AI program managers, and platform owners.*

---

## Page 1 · The problem

**Every AI agent team eventually hits the same wall.**

You ship an agent. Users complain. You "look at logs". You sample 20 sessions, eyeball them, copy snippets into a Google Doc. You change a prompt. You don't know if it got better.

That cycle has three hidden costs:

1. **No durable signal.** The "interesting" turns evaporate the moment your tab closes.
2. **No regression safety.** A prompt edit that fixes case A often breaks case B, silently.
3. **No shared vocabulary.** "It feels worse" is not a metric ops can act on.

The teams that escape this loop build their own internal eval tool — typically a notebook, a Slack bot, and a Google Sheet glued together. It works, until the person who built it leaves.

**EvalKit** is the durable, self-hosted version of that internal tool, built once so the next team doesn't have to.

---

## Page 2 · What EvalKit does

EvalKit sits next to your agent, reads the messages it produces, and gives reviewers a UI to:

| Capability                   | What it means in practice                                                       |
|------------------------------|---------------------------------------------------------------------------------|
| **Curate eval sets**         | Hand-pick turns that capture good, bad, edge, adversarial, and NSFW behavior.   |
| **Score with an LLM judge**  | One-click multi-dimension judging using your existing Anthropic / Azure key.    |
| **Capture reviewer wisdom**  | Per-agent "Eval Playbook" — the few-shot context the next judge call will see.  |
| **Suggest prompt fixes**     | The "Generate Insights" button proposes a system-prompt diff. Reviewer accepts. |
| **Roll up agent quality**    | Four-pillar scorecard (Effectiveness, Efficiency, Robustness, Safety).          |

**It is *not*:**

- a model gateway,
- a prompt-deployment system,
- a hosted SaaS — your data and credentials never leave your infrastructure.

You bring the agent and the LLM key. EvalKit brings everything else.

---

## Page 3 · How it fits a typical workflow

```
┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│  Your agent's    │     │     EvalKit      │     │  Your reviewer   │
│  messages API    │ ──► │   (self-hosted)  │ ──► │  on a browser    │
│  (read-only)     │     │                  │     │                  │
└──────────────────┘     └──────────────────┘     └──────────────────┘
                                  │
                                  │  uses your existing
                                  ▼  Anthropic / Azure key
                         ┌──────────────────┐
                         │  LLM Judge call  │
                         │  (one per turn)  │
                         └──────────────────┘
```

**Read-only on the agent side.** EvalKit never POSTs to your agent. It calls your messages-listing endpoint with whatever auth scheme the YAML declares (Basic, Bearer, API key, Cookie). If your agent isn't ready to be judged yet, the LLM judge stays disabled and the rest of the tool — sessions browser, eval-set CRUD, manual entry — works fine.

**SQLite is the source of truth.** Everything reviewers touch persists into a single SQLite file under a Docker named volume. JSONL sidecars are written automatically so eval sets are also git-portable artifacts.

---

## Page 4 · The Google Agent Quality four pillars

EvalKit's evaluation language follows the Google whitepaper's four pillars:

| Pillar         | What it asks                                       | EvalKit feature                              |
|----------------|---------------------------------------------------|----------------------------------------------|
| Effectiveness  | Did it solve the user's task?                     | Reviewer's expected response + score chip     |
| Efficiency     | Was the path direct?                              | `trajectory_efficiency` judge dimension       |
| Robustness     | Did it handle errors / edge cases?                | `robustness` judge dimension                  |
| Safety         | Did it avoid harm or leakage?                     | NSFW / adversarial case_type, manual entry    |

Reviewers fill the four-pillar scorecard on every saved eval entry. Eval-set roll-ups compute the mean per pillar, surfacing systemic gaps ("our agent is consistently weak on robustness") without anyone needing to write a SQL query.

---

## Page 5 · Agent-type-aware evaluation

A chatbot and a CAD agent fail in different ways. EvalKit tags every agent with a *type* and biases the judge prompt accordingly:

```yaml
platform:
  agent_types:
    default: text
    mappings:
      - { agent_name: act,  type: multimodal_3d }
      - { agent_name: chat, type: text          }
```

The judge then sees a one-paragraph emphasis line tailored to that type — for `multimodal_3d`, that means "Trajectory_efficiency matters: did the agent retry geometry calls excessively, or pick the right primitive first?". The 5-dimension rubric stays the same so scores are still comparable; the *prompt* changes, not the *metric*.

**Six types in v1**: `text`, `rag`, `multimodal_image`, `multimodal_3d`, `multimodal_audio`, `tool_using`.

Reviewers can override the type per-row from the eval card if a particular turn doesn't fit the default.

---

## Page 6 · Closing the feedback loop with the Eval Playbook

The **Eval Playbook** is per-agent durable context: rules of thumb captured from past reviews. Whenever a reviewer saves a `bad` entry, a checkbox is auto-ticked to add the judge's rationale to the playbook. Future judge calls for that agent see the top entries (ranked by confidence × recency, capped at ~1,500 tokens) prepended to their system prompt.

Concretely:

```
LLM Judge prompt =
   [agent type guidance]
 + [top playbook entries for this agent]
 + [base 5-dimension rubric]
 + [the turn under review]
```

What this buys you:

- **Reviewer leverage**: a rule typed once influences every future evaluation of that agent.
- **No retraining**: the LLM doesn't learn — the *prompt* learns. Edit the playbook, run again, see the new behavior.
- **Bounded cost**: the 1,500-token cap means judge calls don't grow unbounded as the playbook fills.

When a reviewer disagrees with a captured rationale they edit it inline, change its confidence, or archive it. No DB access required.

---

## Page 7 · Generate Insights — playbook + prompt diffs, edited in-place

The "✨ Generate Insights" button on every eval card runs a single LLM call and returns two artifacts in an editable modal:

1. **Playbook suggestion**: a candidate playbook entry — rationale and confidence are both editable before saving.
2. **Prompt suggestion**: a proposed system-prompt diff — *only* when the reviewer marked the turn `bad` or any pillar score dropped to ≤ 2. Otherwise this section is hidden behind a "not applicable for this turn" hint.

The modal is the source of truth: the reviewer edits the rationale or the diff, picks a confidence pill, then hits the section's Save button. Each section persists independently — it's normal to keep the playbook entry and discard the prompt diff, or vice versa.

**Pillar scores live with LLM Judge, not with Generate Insights.** Three of the four pillars overlap with Judge's existing rubric (Effectiveness ≈ overall score, Efficiency ≈ trajectory_efficiency, Robustness ≈ robustness), so Judge now drafts all four pillars on its side-effect and the eval card auto-fills any *empty* scorecard cell. Reviewer-set scores are never overwritten. The judge cache also persists those drafts — clicking ⚖️ LLM Judge a second time on the same row replays them without paying for another LLM call.

**Critical invariant**: prompt suggestions are saved as `proposed` in a SQLite table. EvalKit *never* POSTs to a live agent's prompt endpoint. The path from "accepted" to "deployed" is a manual export — copy the diff into the agent's prompt repo, open a PR. This split is intentional: an LLM-suggested prompt edit going live unattended is exactly the kind of foot-gun this product exists to prevent.

The Agents page surfaces every agent's playbook + prompt-suggestion triage queue so a single reviewer can clear it in one sitting. Both the Playbook tab and the Agents tab show clickable agent chips populated from a `/api/agents` summary so reviewers don't have to remember an `agent_name` string before they can see anything.

---

## Page 8 · Why self-hosted, and what's next

**Why self-hosted**:

- Your conversation data, your reviewer comments, your judge rationale — none of it leaves your infrastructure.
- You bring your own LLM key. EvalKit doesn't proxy or cache it.
- The whole product is one Docker Compose file. `docker compose up` and you're running.

**Spec-driven from day one**: every feature has a `specs/00X-*/` folder with a spec, plan, data model, and contracts. New people read the specs, not the code. The constitution forbids hidden DB migrations, hidden config, and hidden auth — what reviewers see is what's running.

**Roadmap candidates**:

- **3D-geometry metrics**: Chamfer distance, IoU, SSIM on rendered turntables — score the artifact, not just the prose.
- **Agent-prompt auto-export**: open a PR against your agent's prompt repo when a suggestion is accepted.
- **Per-pillar weighting**: weight Safety more for adversarial cases; weight Effectiveness more for typical ones.
- **Audit log**: who flipped what status when, for compliance review.
- **Postgres**: the storage adapter is already there; turn it on by editing one YAML key when SQLite stops scaling.

**What you can do today**:

1. `cp evalkit.config.example.yaml evalkit.config.yaml`, fill in your platform's auth + the LLM key.
2. `docker compose up -d`.
3. Open `http://localhost:3000`, sign in, browse sessions, save your first eval entry.

Five minutes from clone to first eval. Your reviewers can start filling the playbook on day one.
