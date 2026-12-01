# Unified Intelligence Orchestrator

**Status:** Planned; architecture only.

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
