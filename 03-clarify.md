# Step 3 — /speckit.clarify

Run `/speckit.clarify` **twice**, pasting a different focus block each time.
The goal of this step is to surface and resolve ambiguities in the spec
before a technical plan is written. Each round concentrates on one slice of
the spec so answers stay specific.

---

## Round 1 — paste this first

Focus this clarification pass on **platform integration and data ingestion**.
For each of the items below, ask me the minimum set of questions needed to
resolve ambiguity, and update the spec with the agreed answers.

1. **Auth styles for the platform messages API.** Which auth schemes must the
   generic HTTP adapter support on day one (bearer token, API key header,
   basic auth, cookie, signed request)? What is the failure behavior when
   auth is misconfigured?
2. **Pagination shapes.** What pagination styles must the adapter handle
   (offset/limit, page/page_size, cursor, next-URL in response body)? How is
   the choice expressed in the YAML config?
3. **Schema mapping semantics.** Exactly which normalized fields does EvalKit
   require per message (id, session_id, user_id, agent_name, timestamp,
   user_input, agent_output, attachments, output_type, metadata passthrough)?
   What are the accepted types and required/optional status for each?
4. **Output-type detection.** How does the adapter decide whether an agent
   response is `text`, `image_2d`, or `model_3d` — is this a field in the
   mapping, an inference rule, or both?
5. **Attachments.** Are attachments loaded inline from the platform API, or
   fetched lazily by URL when the review panel opens? What happens when an
   attachment URL requires platform auth to fetch?
6. **Enrichment joins.** What is the contract for secondary enrichment APIs
   (token usage, analytics)? How are they keyed to messages, when are they
   fetched, and what happens on enrichment failure — block the row, show it
   without enrichment, or surface a warning?
7. **Filtering guarantees.** Are filters (agent, date, user, free-text)
   applied client-side on the loaded page, pushed down to the platform API,
   or both? If pushed down, how is that expressed in the config?

---

## Round 2 — paste this second

Focus this clarification pass on **the evaluation workflow, rubric schema,
LLM analysis, and export formats**. Ask me the minimum set of questions
needed, and update the spec with agreed answers.

1. **Rubric dimensions per output type.** Exactly which per-dimension rubric
   fields exist for `text`, `image_2d`, and `model_3d` outputs? What is the
   scoring scale for each (1–5, boolean, free-text)?
2. **Eval entry JSON schema.** Define the canonical saved eval-entry
   document: required fields, optional fields, versioning strategy, and
   which fields are immutable once saved vs editable.
3. **Auto-Analyze prompt contract.** What system prompt does the LLM
   adapter use? What is the exact input shape (selected messages, session
   context, output_type) and the exact expected JSON output shape (session
   summary + per-message suggested ideal response)? How are LLM failures
   surfaced in the UI?
4. **Eval set membership.** Can one eval entry belong to multiple eval sets?
   Can an entry be moved or removed from a set after save? Is deletion soft
   or hard?
5. **Export formats.** Define the exact JSON shape and CSV column list for
   export. For DPO export specifically, how is the "rejected" response
   chosen when the platform only logged one agent output — is the current
   agent output the `rejected` and the human-edited ideal response the
   `chosen`, or is it the other way?
6. **Auth enabling/disabling.** Confirm the exact config flag name and
   default that disables basic auth, and what the startup log message is
   when auth is disabled so operators cannot miss it.
7. **Concurrency and conflicts.** If two reviewers open the same session
   and both save an eval for the same message, what happens — last-write
   wins, conflict error, or per-reviewer entries? Does an eval entry
   carry a reviewer identity?
