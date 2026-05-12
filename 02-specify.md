# Step 2 — /speckit.specify

Paste the text below (everything after the dashed line) into the agent chat
after running `/speckit.specify`. Focus is on WHAT and WHY, not the tech stack.

---

Build EvalKit: a self-hosted evaluation dataset creation tool for conversational
AI agent systems.

## The problem it solves

Teams building AI agents (chatbots, 3D modelling assistants, code agents, etc.)
accumulate large numbers of logged conversations in various backend databases.
Turning those raw logs into a high-quality evaluation dataset today requires
significant manual effort, custom tooling per platform, and domain expertise.
There is no generic, reusable tool for this. EvalKit fills that gap.

## Who uses it

- Product managers and tech leads who want to identify good and bad agent
  responses from real user sessions without writing code.
- ML engineers who need labelled datasets for fine-tuning (DPO/SFT pairs) and
  regression testing when model versions or system prompts change.
- QA reviewers who annotate sessions on a rolling basis.

## What users can do

**Connect any platform in minutes**
A user fills in a single YAML configuration file describing their platform's
messages API (endpoint, auth, pagination style, and a field mapping from their
schema to EvalKit's normalized schema). No code changes are needed. After
saving the config and running `docker-compose up`, EvalKit is ready.

**Browse and filter agent sessions**
Users see a paginated, searchable table of messages loaded from their platform's
API. They can filter by agent name, date range, user identifier, or free-text
content. Optionally, secondary enrichment APIs (e.g. token usage, analytics)
are joined to the messages automatically.

**Open a session review panel**
Clicking a session opens a full-screen review panel that shows the complete
conversation: every turn rendered with the user message, any image or file
attachments, and the agent's final response (text, 2D image, or 3D model link).

**Select specific messages for evaluation**
Reviewers check boxes next to individual messages within a session. Not every
message needs to be evaluated — they choose only the turns that are interesting.

**Auto-analyze with an LLM (optional)**
If an LLM is configured, a single "Auto-Analyze" button sends all selected
messages to the LLM simultaneously. The LLM returns a session summary and a
suggested ideal response for each selected message. These are pre-filled into
the annotation form but the human can edit them freely.

**Annotate each selected message**
For each selected message the reviewer provides:
- An overall star rating (1–5)
- Per-dimension rubric scores (dimensions differ by output type: text vs 2D
  image vs 3D model)
- A categorical label (good example, bad example, needs improvement, edge case)
- Free-text remarks
- An edited or confirmed "expected/ideal response" (human-written or AI-suggested)
- Selection of which eval sets this entry belongs to

**Save eval entries**
Each annotated message is saved as a structured JSON document to a storage
backend (SQLite by default, Postgres optional). One document per selected
message. Saving is per-message so partial progress is preserved.

**Manage eval sets**
Users can create named eval sets (e.g. "regression-may-2026", "act-agent-v1").
Each eval set is a named collection of saved eval entries. Eval sets can be
browsed, filtered, and exported as JSON or CSV for use in fine-tuning pipelines
(DPO pairs: user message + chosen response + rejected response).

## What EvalKit explicitly does NOT do

- It does not run eval sets against live agents (regression testing is a future
  phase, not part of the initial build).
- It does not replace the platform's own admin UI. It reads from the platform's
  API but never writes back to it.
- It does not require users to install Python, Node, or any other runtime —
  only Docker.
