# Step 1 — /speckit.constitution

Paste the text below (everything after the dashed line) into the agent chat
after running `/speckit.constitution`.

---

Create governing principles for EvalKit — a self-hosted, Docker-deployable
tool that helps product managers, tech leads, and ML teams create high-quality
evaluation datasets from conversational AI agent logs.

Principles to enforce:

**Code quality**
- All configuration that varies between deployments must live in a single
  YAML config file. No platform-specific logic may be hardcoded in the application.
- The adapter pattern must be strictly respected: the core eval engine must
  never import or reference platform-specific code directly.
- All HTTP calls to external APIs must include timeout handling and clear error
  messages that tell the user exactly what configuration field is wrong.

**Security**
- Credentials (API keys, passwords) must never be logged or returned in API
  responses.
- The tool ships with basic auth protecting all routes. Auth must be on by
  default; disabling it must require an explicit config flag.
- Follow OWASP Top 10 guidelines. Validate all incoming data at API boundaries.

**User experience consistency**
- The UI must work in human-only mode (no LLM configured) without errors or
  degraded layouts.
- Every async action (auto-analyze, save eval) must show a loading state and
  a clear success or error message.
- The setup config file must be self-documenting: every field must have an
  inline comment explaining its purpose and accepted values.

**Portability**
- The entire stack must start with a single `docker-compose up` command.
- Default storage is SQLite (zero external dependencies). Postgres is opt-in
  via config.
- The tool must run on Linux, macOS, and Windows (via Docker Desktop).

**Testing standards**
- All API endpoint handlers must have at least one unit test covering the
  happy path and one covering a bad-config error.
- The schema mapper (platform field → evalkit field) must be unit-tested with
  at least three different field mapping configurations.
