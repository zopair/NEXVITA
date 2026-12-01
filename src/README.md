# Source Code

**Status:** Synthetic immune, healthcare, governance, orchestration, and intelligence evidence-fusion slices exist.

## Ownership
`src/` contains canonical Python implementation packages. Domain logic belongs to its owning subsystem package, not to UI adapters, examples, or documentation folders.

## Current package
- `nexvita_immune/`: synthetic digital-immune, GDM, and evidence-provenance proof of concept.
- `nexvita_healthcare/`: synthetic operational health diagnostics, recovery, organ-replacement simulation, and hash-chained medical/recovery history snapshots.

## Rules
- Search for existing behavior before adding a module or public API.
- Keep modules small and independently testable.
- Avoid speculative packages for systems that have no approved implementation yet. The healthcare package is a narrow simulation slice, not a production healthcare or remediation system.
- Keep tests in `tests/`; examples in `examples/`.

- `nexvita_governance/`: capability proposal scaffolding, static NMC validation, successor generation planning, and review-backed promotion authorization; never authorizes execution.
- `nexvita_orchestrator/`: deterministic, non-executing workflow routing across creative, experiment, recovery, and protected-review zones.
- `nexvita_intelligence/`: provenance-preserving evidence fusion, claim-conflict classification, explicit-inventory self-discovery, and synthetic experiment protocol planning; no web crawling or autonomous fact verification.


The governance package includes static NMC manifest validation and promotion-review authorization. Neither capability executes or deploys modules.
