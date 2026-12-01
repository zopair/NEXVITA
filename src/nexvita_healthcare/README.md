# nexvita_healthcare Package

**Status:** Partial deterministic synthetic simulation; not a medical system or production remediation tool.

## Module ownership
- `simulation.py`: synthetic health observation validation, differential fault hypotheses, snapshot-bound recovery proposals, simulated postconditions/rollback, and organ replacement receipts.
- `history.py`: immutable chronological healthcare event snapshots, per-event SHA-256 chain, and previous-snapshot linkage.

## Boundaries
- No real medical diagnosis, patient data, host inspection, process control, package installation, filesystem mutation, or network operation.
- Rule thresholds and confidence values are PoC heuristics, not calibrated accuracy.
- Recovery requires an explicit authorization input and has no live side effects.
- Organ replacement requires isolation, evidence preservation, verified replacement integrity/compatibility/tests, and a permission set that does not expand.
- Failed cutover leaves the service safely degraded and the compromised organ's trust revoked.
- History snapshots are synthetic metadata projections, not a patient record store or externally durable database.

## Canonical references
- `docs/HEALTHCARE_AND_REGENERATION.md`
- `docs/MODULE_CONTRACT.md`
- `docs/IMPLEMENTATION_STATUS.md`

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.


- `immune_recovery.py`: integration adapter that gates the existing transplant simulation on validated, integrity-checked GDM records and appends a receipt-linked event through the existing medical-history owner.

Additional integration boundaries:
- GDM remains canonically owned by `src/nexvita_immune/`; this adapter consumes records and does not implement or persist a second defense memory.
- Required threat-family coverage is explicit and fail-closed.
- The caller must provide the active, non-revoked defense projection; the adapter cannot authenticate the caller or prove revocation completeness.
- Receipt and history digests provide integrity checks, not identity authentication.


- `immune_recovery.py` now also exposes `simulate_immune_governed_transplant_from_ledger(...)`, which obtains its defense set directly from the canonical generation-scoped GDM ledger projection. It fails closed on ledger integrity errors, unknown generations, and revoked defenses that leave required threat-family coverage incomplete.
- The earlier record-list adapter remains available for controlled tests/integration, but callers using it remain responsible for supplying a complete active set. Prefer the ledger-backed entry point when a canonical local ledger is available.


The ledger-backed transplant receipt records both the selected GDM generation and the verified ledger-head SHA-256 digest. The receipt digest is then referenced by the immutable healthcare history event.
