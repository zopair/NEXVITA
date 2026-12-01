# Core

Contains cross-system coordination primitives only. System-specific domain logic stays in its owning subsystem.

## Current state
No executable shared core or orchestrator is implemented.

## Rules
- Keep the Unified Intelligence Orchestrator thin and policy-aware.
- It may route work and coordinate lifecycle events; it cannot bypass immune readiness, governance approvals, or module permissions.
- Do not put immune, healthcare, creativity, or evolution business logic in the orchestrator.
- Define contracts and tests before introducing cross-system dependencies.

See `docs/ARCHITECTURE.md` and `docs/MASTER_BLUEPRINT.md`.
