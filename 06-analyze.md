# Step 6 — /speckit.analyze

**No input required.** Run `/speckit.analyze` with no arguments after
`/speckit.tasks` has produced `tasks.md`.

This command cross-checks the constitution, spec, plan, and task list
for inconsistencies before any code is written. It is cheap to run and
catches problems that are expensive to fix later.

## What to look for in the analyze output

- **Constitution violations.** Any task that would hardcode platform
  logic, skip auth, bypass the adapter pattern, or store credentials
  in responses should be flagged here.
- **Spec-plan drift.** Anything in `02-specify.md` that is not covered
  by a task in `tasks.md`, or anything in the plan that is not grounded
  in the spec.
- **Unresolved clarifications.** Questions raised in `03-clarify.md`
  that still have no concrete answer in the spec.
- **Test coverage gaps.** Endpoints or adapters without the required
  unit tests per the constitution.

If analyze reports issues, resolve them before running `/speckit.implement`.
Fix the upstream artifact (spec, plan, or tasks) rather than patching the
task list by hand.
