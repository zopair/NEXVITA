# nexvita_immune Package

**Status:** Partial deterministic synthetic PoC; not production security software.

## Module ownership
- `memory.py`: threat cases, defense records, candidate validation, hashes, in-memory inheritance.
- `ledger.py`: append-only local JSONL GDM event log, revocation, generation lineage, replay integrity.
- `provenance.py`: content-addressed evidence provenance, local checkpoint snapshots, allowlisted GitHub checkpoint commit actors, and GitHub PR review attestations.
- `experiment.py`: seeded synthetic cohorts and bounded repeated summaries.
- `runtime_baseline.py`: scope-relative path safety, SHA-256 file hashing, sealed golden baseline manifest, independent clean copy.
- `runtime_monitor.py`: read-only integrity scan for modified, deleted, added, and permission-changed files, confirmed by a second hash pass.
- `runtime_quarantine.py`: evidence-preserving quarantine vault with a hash-chained append-only evidence log.
- `runtime_healing.py`: verified restore from the clean copy through a temporary write and an atomic replace.
- `runtime_immunity.py`: immunity report assembly/validation and the end-to-end detect/quarantine/restore/verify cycle.
- `__init__.py`: public package exports.

## Change rules
Extend the existing owner for related behavior. Do not create alternate memory, ledger, or experiment implementations in another package. Add tests to the matching suite in `tests/` and update `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` and `docs/IMPLEMENTATION_STATUS.md` when behavior or maturity changes.

The parent system charter is `systems/digital-immune/README.md`; the detailed specification is `docs/DIGITAL_RESILIENCE_LAB_SPEC.md`.


## Generation-scoped active defense projection

`AppendOnlyDefenseLedger.active_defenses_for_generation(generation)` verifies the complete ledger chain and returns only that generation's inherited/acquired defenses after applying global revocations. Replay also rechecks each active record's validated flag and defense digest. Sibling-generation defenses remain isolated. This remains a local, single-writer, unsigned PoC ledger; a recomputed full chain is not cryptographic authentication.


The ledger also exposes a verified `head_event_sha256` property. The healthcare receipt records this digest together with the selected generation, binding the inherited-defense snapshot to the exact local ledger head observed by the adapter. This is a content-integrity reference, not an authenticated timestamp or signer identity.


For callers that need both data and provenance from the same read, use `active_defense_snapshot_for_generation(generation)`. It reads the ledger once, verifies that exact event list, and returns the generation, active records, and ledger-head digest derived from the same snapshot. The simpler `active_defenses_for_generation` method returns only the active records.


- `experiment.py` also provides `build_synthetic_vaccine_batch(seed, threat_family)`: deterministic synthetic challenge generation with malicious positives, same-family benign hard negatives, ordinary benign controls, mutated variants, and unseen-family cases. It creates evidence inputs only; it does not validate or admit a defense.


- `maturity.py`: risk-tiered, evidence-based capability readiness assessment using a verified GDM generation snapshot. It checks required threat-family coverage and a supplied permission ceiling, binds the result to the ledger head, and always requires separate approval while explicitly prohibiting execution.


## Runtime integrity and self-healing increment

`runtime_baseline`, `runtime_monitor`, `runtime_quarantine`, `runtime_healing`, and
`runtime_immunity` implement the file-level detect/preserve/restore/report cycle
specified in `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` section 13. They act only on
paths inside a caller-supplied scope directory and only on files the caller lists
explicitly.

Rules that the code enforces and that a future change must not weaken:

- No path outside the declared scope, no absolute path, no `.`/`..` segment, and no symlink component. The restore path may replace a symlink at the final component with an atomic rename, but it never opens or writes through a link.
- The clean copy lives outside the monitored scope and is re-hashed before every restore.
- Evidence is written once, read-only, and never overwritten; the evidence log is append-only and hash-chained.
- A restore reports success only after a fresh read of the restored file matches the baseline digest, size, and permission bits.
- The proposed defence rule in the immunity report is always `status: "proposed"` and `activated: false`. Admission to GDM still goes through `memory.py` and `ledger.py` with evidence and review.

Trust limits: SHA-256 is integrity evidence, not authentication. An attacker who
controls the same account can rewrite the protected file, the baseline, and the
clean copy together, and read-only mode does not stop it. Nothing in this package
claims otherwise.
