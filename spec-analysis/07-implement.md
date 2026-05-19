# Step 7 — /speckit.implement

**No input required.** Run `/speckit.implement` with no arguments once
`/speckit.analyze` reports a clean slate.

This command executes the task list, writing code and tests in the order
the plan prescribes. Expect it to run for a while; do not interrupt mid-task
unless something is clearly wrong.

## Before you run it

- Confirm `tasks.md` and `plan.md` exist at the repo root.
- Confirm `/speckit.analyze` surfaced no blocking issues.
- Commit the spec artifacts (`constitution.md`, `spec.md`, `plan.md`,
  `tasks.md`) so the implementation diff is easy to review.

## After it finishes

1. **Smoke test locally.**
   - Copy `evalkit.config.example.yaml` to `evalkit.config.yaml` and fill
     in real platform API values.
   - Run `docker-compose up --build`.
   - Open `http://localhost:3000`, log in with the basic-auth credentials
     from the config, and verify the sessions table loads.
   - Open a session, select a message, click Save (or Auto-Analyze if an
     LLM is configured).
   - Confirm the eval entry persists across a restart (`docker-compose down`
     then `up` again — the SQLite volume should survive).

2. **Run the test suite.**
   - Backend unit tests for every API route (happy path + bad-config error).
   - Schema mapper tests with 3+ field-mapping configurations.
   - Auth middleware tests (auth on, auth off via explicit flag).

3. **Verify the human-only path.**
   - Set `llm.enabled: false` in the config.
   - Restart. Confirm the Auto-Analyze button is hidden and the rest of
     the UI renders without errors or layout regressions.

4. **Review anything flagged during implementation.**
   - If the agent deviated from the plan, read the diff carefully and
     decide whether to keep or revert the change.
   - If tasks were skipped, re-run `/speckit.implement` pointing at the
     specific task IDs that remain.
