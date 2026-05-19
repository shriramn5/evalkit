# Step 5 — /speckit.tasks

**No input required.** Run `/speckit.tasks` with no arguments after
`/speckit.plan` has completed.

Spec-Kit will read the spec, the clarifications, and the plan, and
generate a dependency-ordered task list in `tasks.md` inside the repo.

## What to check after it finishes

- Every major backend module in `04-plan.md` has at least one task
  (config_loader, message_adapter, schema_mapper, storage adapters,
  LLM adapters, each API route, auth middleware).
- Every frontend feature in `02-specify.md` has at least one task
  (sessions table with filters, review panel, eval sidebar, eval set
  management, export).
- Testing tasks exist for the constitution's required coverage:
  per-endpoint happy-path + bad-config test, schema mapper unit tests
  with 3+ field-mapping configurations.
- Docker/compose tasks exist (Dockerfile.backend, Dockerfile.frontend,
  docker-compose.yml, example config with inline comments).

If any of these are missing, re-run `/speckit.tasks` with a short
"also cover X, Y, Z" prompt.
