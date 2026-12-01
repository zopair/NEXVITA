# Unified Intelligence Orchestrator

**Status:** Partial; deterministic workflow planner implemented, execution and runtime adapters remain planned.

## Purpose
Coordinate the four systems, route requests and evidence, manage workflow state, and enforce the required promotion sequence without becoming a privileged bypass.

## Inputs / outputs
Consumes module contracts, requests, health signals, experiment evidence, and policy decisions. Emits bounded work assignments, lifecycle transitions, and audit references.

## Non-negotiable boundaries
- Cannot override the Immune Core.
- Cannot approve its own or another module's high-impact promotion.
- Cannot expand permissions by itself.
- Cannot turn research or sandbox outputs into protected operations without required gates.

## Canonical references
- `docs/ARCHITECTURE.md`
- `docs/MODULE_CONTRACT.md`
- `docs/MASTER_BLUEPRINT.md`


## Current PoC implementation

`src/nexvita_orchestrator/planner.py` builds review-only plans for research, synthetic experiments, capability changes, and recovery. It requires the relevant gate reports, records missing/failed gates as blockers, binds report digests into the plan, and always returns `execution_permitted=false` and `permission_changes_permitted=false`. Report digests are caller-supplied references; this planner does not authenticate their source or independently rerun the underlying validators.
