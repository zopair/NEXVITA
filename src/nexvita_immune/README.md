# nexvita_immune Package

**Status:** Partial deterministic synthetic PoC; not production security software.

## Module ownership
- `memory.py`: threat cases, defense records, candidate validation, hashes, in-memory inheritance.
- `ledger.py`: append-only local JSONL GDM event log, revocation, generation lineage, replay integrity.
- `provenance.py`: content-addressed evidence provenance, local checkpoint snapshots, allowlisted GitHub checkpoint commit actors, and GitHub PR review attestations.
- `experiment.py`: seeded synthetic cohorts and bounded repeated summaries.
- `__init__.py`: public package exports.

## Change rules
Extend the existing owner for related behavior. Do not create alternate memory, ledger, or experiment implementations in another package. Add tests to the matching suite in `tests/` and update `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` and `docs/IMPLEMENTATION_STATUS.md` when behavior or maturity changes.

The parent system charter is `systems/digital-immune/README.md`; the detailed specification is `docs/DIGITAL_RESILIENCE_LAB_SPEC.md`.
