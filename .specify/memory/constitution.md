<!--
Sync Impact Report
==================
Version change: 0.0.0 → 1.0.0 (initial ratification)
Modified principles: none (initial draft)
Added sections:
  - Core Principles I–V (Code Quality, Security, UX Consistency, Portability, Testing Standards)
  - Operational Constraints
  - Governance
Removed sections: none
Templates requiring updates:
  - .specify/templates/plan-template.md        ✅ consistent (Constitution Check section present)
  - .specify/templates/spec-template.md        ✅ consistent (no changes required)
  - .specify/templates/tasks-template.md       ✅ consistent (testing category supports test-first)
  - README.md                                  ✅ consistent (describes workflow only)
Follow-up TODOs: none
-->

# EvalKit Constitution

## Core Principles

### I. Code Quality (Adapter-First, Config-Driven)

All configuration that varies between deployments MUST live in a single YAML config file
(`evalkit.config.yaml`). No platform-specific logic may be hardcoded in the application.
The adapter pattern MUST be strictly respected: the core eval engine MUST NOT import
or reference platform-specific code directly. All outbound HTTP calls to external APIs
MUST include explicit timeout handling and MUST return error messages that identify the
exact configuration field responsible for a failure.

Rationale: EvalKit's value is portability across platforms. Hardcoded platform coupling
or opaque HTTP errors re-introduce the per-platform tooling cost the tool exists to
eliminate.

### II. Security (Secure by Default)

Credentials (API keys, passwords, bearer tokens) MUST NEVER be logged or returned in
API responses. The tool MUST ship with basic auth protecting all routes by default;
disabling auth MUST require an explicit, clearly named config flag whose value is
logged at startup. All incoming data at API boundaries MUST be validated. Implementation
MUST follow OWASP Top 10 mitigation guidance for injection, broken access control,
misconfiguration, and sensitive-data exposure.

Rationale: EvalKit is self-hosted and handles potentially sensitive conversation logs.
An accidental exposure of keys or an unauthenticated default would be a significant
incident for adopters.

### III. User Experience Consistency

The UI MUST function in human-only mode (no LLM configured) without errors or degraded
layouts. Every async action (auto-analyze, save eval, load session, export) MUST show a
loading state and MUST surface a clear success or error message. The setup config file
MUST be self-documenting: every field MUST have an inline comment explaining its
purpose and accepted values.

Rationale: Non-technical reviewers are a primary user segment. Silent failures,
missing affordances, or cryptic configs turn a workflow tool into a support burden.

### IV. Portability (Single-Command Deploy)

The entire stack MUST start with a single `docker-compose up` command. Default storage
MUST be SQLite with zero external dependencies; Postgres MUST be opt-in via config.
The tool MUST run on Linux, macOS, and Windows via Docker Desktop. Users MUST NOT be
required to install Python, Node, or any other runtime to operate the tool.

Rationale: Many target teams do not control their developer environments. Any install
step beyond Docker measurably suppresses adoption for the product manager and tech
lead personas.

### V. Testing Standards

Every API endpoint handler MUST have at least one unit test covering the happy path
and one covering a bad-config error. The schema mapper (platform field →
EvalKit normalized field) MUST be unit-tested with at least three distinct field
mapping configurations representing different platform shapes. Tests MUST run in CI
on every change to the backend package.

Rationale: The adapter layer is the component most likely to drift silently. The
mandated coverage keeps breakage at the surface where it is cheap to fix.

## Operational Constraints

- **Runtime targets**: Docker Desktop 4.x or newer; Docker Compose v2.
- **Backend runtime**: Python 3.11 or newer inside the container.
- **Frontend runtime**: Node 18+ build-time, served as static assets in production.
- **Default storage**: SQLite file stored on a named Docker volume.
- **Secrets handling**: Credentials are read from the mounted `evalkit.config.yaml`
  only; environment-variable overrides are permitted for the same keys but MUST NOT
  be logged at any level.
- **Write-back to source platforms**: Prohibited. EvalKit reads from platform APIs
  and MUST NOT mutate platform state.

## Governance

This constitution supersedes ad-hoc practice for the EvalKit project. Amendments
require:

1. A pull request that updates `.specify/memory/constitution.md` and any templates
   or docs affected by the change.
2. A version bump using semantic rules: MAJOR for backward-incompatible principle
   removal/redefinition, MINOR for newly added principles or materially expanded
   guidance, PATCH for clarifications and wording fixes.
3. Sign-off from at least one maintainer outside the PR author.

Every pull request and code review MUST verify compliance with the principles above.
Violations MUST be justified in the Complexity Tracking section of the active plan
or rejected.

**Version**: 1.0.0 | **Ratified**: 2026-05-12 | **Last Amended**: 2026-05-12
