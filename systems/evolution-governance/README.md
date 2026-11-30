# Evolution & Governance System

**Status:** Design only; no executable generation manager or governance engine.

## Purpose
Control how ideas become capabilities, how capabilities are tested and promoted, what may be inherited by future generations, and how changes are approved, monitored, audited, and rolled back.

## Scope
- Capability Factory
- Evolution & Generation Manager
- Evidence & Governance Center
- Module/compatibility registry
- Approval and release gates
- Audit, lineage, revocation, and rollback

## Boundaries
No module may approve its own high-impact change, rewrite trust roots, disable immune controls, or grant itself unrestricted permissions. The orchestrator coordinates but does not replace this system's decision gates.

## Canonical references
- `docs/INTELLIGENCE_AND_EVOLUTION.md`
- `docs/ARCHITECTURE.md`
- `docs/MODULE_CONTRACT.md`
- `docs/DECISIONS_AND_GLOSSARY.md`
