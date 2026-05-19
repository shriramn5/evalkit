# Feature Specification: EvalKit — Evaluation Dataset Creation for Conversational AI

**Feature Branch**: `001-evalkit`
**Created**: 2026-05-12
**Status**: Draft
**Input**: User description: Build EvalKit, a self-hosted evaluation dataset creation tool for conversational AI agent systems.

## Clarifications

### Session 2026-05-12

Resolved without interactive questioning by adopting the defaults below. Override any
item by editing this section and re-running `/speckit.clarify` if the default does not
match project intent.

- Q: What rubric dimensions apply per output type? → A: `text`: accuracy, helpfulness,
  tone (1–5 each). `image_2d`: prompt_fidelity, visual_quality, artifact_freedom
  (1–5 each). `model_3d`: geometric_fidelity, material_fidelity, usability (1–5 each).
- Q: DPO export — which side is `chosen` vs `rejected`? → A: `chosen` = the
  reviewer-confirmed or reviewer-edited ideal response; `rejected` = the original agent
  output from the platform.
- Q: What happens when two reviewers save for the same message concurrently? → A:
  Both entries persist; every `EvalEntry` carries a `reviewer_id` (the basic-auth
  username). No silent overwrite.
- Q: How are attachments fetched when platform auth is required? → A: The backend
  proxies attachment fetches using the configured platform auth; credentials never
  reach the browser.
- Q: What is the exact config flag that disables basic auth? → A: `auth.enabled: false`.
  When this is set, the backend logs a WARN line `[auth] Authentication disabled via
  config` on every startup and the frontend shows a persistent banner.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Connect a platform and browse sessions (Priority: P1)

A tech lead or product manager installs EvalKit on their workstation by editing a single
YAML config that points at their platform's messages API (endpoint, auth, pagination,
field mapping), runs `docker-compose up`, and opens the UI. Within minutes they see a
paginated, filterable table of real agent sessions loaded from their platform. They can
search by agent name, date range, user identifier, and free-text content.

**Why this priority**: Without a working ingest + browse loop, every subsequent story is
unusable. This story alone already delivers standalone value (a unified view of agent
logs across platforms without custom code).

**Independent Test**: Point the config at a test messages API that returns a small
paginated dataset. Start the stack. Verify the table renders rows, pagination works,
and each filter (agent, date, user, free-text) narrows results correctly.

**Acceptance Scenarios**:

1. **Given** a valid config pointing at a reachable messages API, **when** the user
   opens the sessions page, **then** the first page of messages renders within 3 seconds
   and shows rows mapped to EvalKit's normalized fields.
2. **Given** the config is missing or has an invalid field, **when** the backend starts,
   **then** the UI shows an actionable error identifying the exact offending config
   field and how to fix it, without crashing.
3. **Given** filters for agent name and date range, **when** the user applies them,
   **then** the table updates to show only matching rows and the active filter chips
   remain visible.

---

### User Story 2 — Review a session and annotate selected messages (Priority: P1)

A QA reviewer clicks a row in the sessions table. A full-screen review panel opens and
shows the complete conversation: every turn with user input, any attachments (images,
files), and the agent's final output (text, 2D image, or 3D model link). The reviewer
checks boxes next to the specific messages worth evaluating, fills in a rubric
(overall star rating, per-dimension scores, label, remarks, ideal response, eval sets),
and saves each annotated message.

**Why this priority**: This is the core value-producing workflow. Even without LLM
assistance or export, it produces the structured eval entries that the product exists
to generate.

**Independent Test**: Open a known session with mixed output types. Select two messages.
Fill the rubric for each (different dimensions for text vs image vs 3D output). Save.
Reload the session and confirm saved entries are returned with identical content.

**Acceptance Scenarios**:

1. **Given** a session with a text turn, an image turn, and a 3D model turn, **when**
   the reviewer opens the review panel, **then** each turn renders with the appropriate
   viewer (text block, image preview, 3D link) and attachments are visible.
2. **Given** the reviewer selects a message and fills the rubric, **when** they click
   Save, **then** the entry is persisted and a visible success indicator appears
   within 2 seconds; if the save fails, a clear error message explains why.
3. **Given** the reviewer saves annotations for one of two selected messages and then
   closes the panel, **when** they reopen the session, **then** the saved annotation
   is preserved and the unsaved one is not — partial progress is safe.

---

### User Story 3 — Auto-analyze selected messages with an LLM (Priority: P2)

When an LLM is configured, the review panel shows an Auto-Analyze button. Clicking it
sends all selected messages to the LLM in a single request; the LLM returns a session
summary and a suggested ideal response for each selected message. Suggestions are
pre-filled into the rubric fields but remain fully editable.

**Why this priority**: Auto-analyze dramatically reduces annotation time but is not
required for correctness — the tool must remain fully usable in human-only mode.

**Independent Test**: With `llm.enabled: true` and a stub adapter returning a fixed
response, select messages and click Auto-Analyze. Confirm suggestions appear in the
rubric fields and that editing them overrides the suggestion.

**Acceptance Scenarios**:

1. **Given** `llm.enabled: false`, **when** the review panel opens, **then** the
   Auto-Analyze button is not rendered and no LLM-related controls appear.
2. **Given** `llm.enabled: true` and selected messages, **when** Auto-Analyze is
   clicked, **then** a loading state is shown, the request is sent once for all
   selected messages, and suggestions populate within the configured timeout.
3. **Given** the LLM request fails or times out, **when** the error surfaces, **then**
   the reviewer sees a clear message naming the failing adapter and can continue to
   annotate manually without page reload.

---

### User Story 4 — Manage eval sets and export for training (Priority: P2)

Reviewers create named eval sets (e.g., `regression-may-2026`, `act-agent-v1`). Each
saved entry can be assigned to one or more eval sets at save time. From an Eval Sets
page, users browse entries in a set, filter by label or agent, and export the set as
JSON (full structured documents) or CSV (flat table suitable for DPO-style training
pairs: user message, chosen response, rejected response).

**Why this priority**: Export is what turns a labeled corpus into a training artifact.
Exporting is only meaningful after stories 1 and 2 produce entries, so it trails them
in priority.

**Independent Test**: Create a set, add three saved entries to it, open the Eval Sets
page, filter by label, export as JSON and as CSV. Verify the exported files match the
documented schemas field-for-field.

**Acceptance Scenarios**:

1. **Given** saved entries assigned to a set, **when** the user exports as JSON,
   **then** the file contains one object per entry with all rubric fields and eval-set
   membership preserved.
2. **Given** the same set, **when** the user exports as CSV for DPO, **then** each
   row contains user message, chosen response (the reviewer-confirmed ideal), and
   rejected response (the original agent output) under documented column names.
3. **Given** an entry assigned to two eval sets, **when** it is removed from one,
   **then** it still appears in the other and remains in storage.

---

### Edge Cases

- A platform API returns zero messages: table renders an empty state with guidance, not
  an error.
- A platform API returns a message whose schema mapping produces a missing required
  field: the row is skipped and a visible warning explains the count and offending
  field, rather than crashing the page.
- An attachment URL requires platform auth to fetch: the review panel proxies the fetch
  through the backend using the configured auth, rather than leaking credentials to the
  browser.
- Two reviewers save an eval for the same message concurrently: both entries persist
  with reviewer identity attached; neither overwrite is silent.
- Auto-Analyze is clicked with zero selected messages: the UI prevents the request and
  explains why.
- The config disables auth explicitly: a prominent banner appears in the UI and a
  warning is logged on every startup.
- The Postgres provider is selected but unreachable: startup fails with an error naming
  the offending config key and the connection error from the driver.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST load a single YAML configuration file at startup and validate
  every required field, with clear field-specific error messages on failure.
- **FR-002**: System MUST expose a generic HTTP adapter for the platform's messages API
  that supports common auth styles (bearer, API key header, basic, cookie) and common
  pagination styles (offset/limit, page/page_size, cursor, next-URL in body), all
  selectable in the config.
- **FR-003**: System MUST apply a user-defined schema mapping to translate each raw
  platform message into EvalKit's normalized shape (id, session_id, user_id,
  agent_name, timestamp, user_input, agent_output, output_type, attachments, metadata
  passthrough).
- **FR-004**: System MUST render a paginated sessions table filterable by agent name,
  date range, user identifier, and free-text content, with filters pushed down to the
  platform API when supported and applied client-side otherwise.
- **FR-005**: System MUST allow optional enrichment joins from secondary APIs (e.g.,
  token usage, analytics) keyed to messages, and MUST degrade gracefully (row visible
  with a warning) when an enrichment call fails.
- **FR-006**: System MUST provide a review panel that renders the entire session,
  including text, 2D image, and 3D model outputs, and MUST let reviewers select
  individual messages within a session for evaluation.
- **FR-007**: System MUST let reviewers annotate each selected message with an overall
  star rating (1–5), per-dimension rubric scores whose dimensions vary by output type,
  a categorical label (good / bad / needs_improvement / edge_case), free-text remarks,
  an ideal response, and assignment to one or more eval sets.
- **FR-008**: System MUST save each annotated message as a structured JSON document,
  one document per message, to the configured storage backend (SQLite default,
  Postgres optional), preserving partial progress across restarts.
- **FR-009**: System MUST allow creating, listing, filtering, and exporting eval sets
  in JSON and CSV formats, with the CSV format suitable for DPO-style training pairs.
- **FR-010**: When an LLM is enabled, System MUST expose an Auto-Analyze action that
  sends all currently selected messages in a single request to the configured LLM
  adapter and returns a session summary plus per-message suggested ideal responses.
- **FR-011**: System MUST hide the Auto-Analyze action entirely when `llm.enabled` is
  false; no LLM-related controls or empty placeholders may be visible.
- **FR-012**: System MUST protect every route with basic auth by default; disabling
  auth MUST require an explicit config flag and MUST emit a visible UI banner plus a
  startup log warning whenever auth is disabled.
- **FR-013**: System MUST never log or return API keys, passwords, or bearer tokens in
  any response body or log stream.
- **FR-014**: System MUST start the entire stack with `docker-compose up` and require
  no other runtime installation on the host.
- **FR-015**: System MUST NOT write back to the platform API under any circumstance;
  all platform interactions are read-only.

### Key Entities *(include if feature involves data)*

- **Config**: the user-edited YAML; holds platform API description, schema mapping,
  enrichment joins, storage provider, LLM settings, and auth settings.
- **Message**: normalized view of one platform turn (id, session_id, user_id,
  agent_name, timestamp, user_input, agent_output, output_type, attachments, metadata).
- **Session**: the ordered collection of messages sharing one session_id.
- **EvalEntry**: one annotated message — references message_id and session_id, carries
  rubric (overall rating, per-dimension scores, label, remarks, ideal_response),
  reviewer identity, eval_sets membership, timestamps, schema version.
- **EvalSet**: a named, filterable collection of EvalEntry records; exportable as JSON
  and CSV.
- **LLMAdapter**: abstract provider contract implemented by Azure Anthropic, OpenAI,
  and Ollama adapters; exposes a single `analyze(messages, system_prompt)` method.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A new user can go from an unconfigured clone to a working session table
  (with real data) in under 15 minutes, editing only the YAML config.
- **SC-002**: A reviewer can save a fully annotated eval entry in under 90 seconds from
  opening the session review panel, with no page reloads.
- **SC-003**: In human-only mode (`llm.enabled: false`), 100% of UI interactions
  complete without LLM-related errors, empty placeholders, or broken layouts.
- **SC-004**: Schema-mapper correctly normalizes messages for at least 3 distinct
  platform configurations (different auth styles, different pagination styles,
  different field names) with no code changes beyond the YAML config.
- **SC-005**: Exported eval sets load losslessly into a DPO-style training pipeline
  (every exported row is parseable and has the documented fields populated).
- **SC-006**: Auth is enforced on 100% of non-health-check routes by default; any
  deployment that disables auth shows a banner and logs a startup warning on every
  start.

## Assumptions

- Reviewers use modern evergreen browsers (current Chrome, Edge, Firefox, Safari).
- The target platform exposes an HTTP messages API that returns JSON and supports at
  least one of the listed auth and pagination styles.
- Docker Desktop or a compatible Docker + Compose runtime is available on the host.
- For v1, a single-tenant deployment is sufficient — multi-user RBAC is out of scope.
- Attachment URLs returned by the platform API are either public or fetchable using
  the same auth as the messages API.
- Reviewer identity is provided via the basic-auth username; a fuller identity system
  is out of scope for v1.
