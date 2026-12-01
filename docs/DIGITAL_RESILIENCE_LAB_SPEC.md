# NEXVITA Digital Resilience Lab — Technical Specification

**Version:** 0.3.0  
**Status:** Local synthetic PoC with cohort evaluation and append-only GDM ledger  
**Owner / authorship:** ALY HUSSEIN ZOPAIR — علي حسين زبير

## 1. Purpose

Build a local, deterministic, zero-cost research laboratory that tests this foundational hypothesis:

> Can defensive experience be validated against evidence, recorded with integrity, inherited through explicit generation lineage, and later revoked without erasing its history?

The current slice is a small rule-based simulator. It is not machine learning, an endpoint security product, or a production defense.

## 2. Scope

### Included in v0.2
- Synthetic threat-case and defense-record models.
- Candidate validation against malicious examples and benign lookalikes.
- Admission only when configured evidence thresholds pass.
- Canonical SHA-256 integrity checks for defense records.
- In-memory generation inheritance.
- Seeded cohort generation with a SHA-256 scenario-manifest digest for known patterns, benign lookalikes, mutations, and unseen families.
- Bounded repeated experiments with cohort-level mean, minimum, and maximum metrics.
- Local JSONL append-only event ledger for acquisition, revocation, and generation creation.
- SHA-256 hash chaining, replay verification, generation-parent references, and defense snapshot digests.
- Tests for inheritance, revocation, tampering, duplicate IDs, and branch isolation.

### Explicitly deferred
- Cryptographic signatures, signer identity, trusted timestamps, and independent evidence attestations.
- Concurrent or distributed ledger writers.
- Statistical confidence intervals and large independently curated benchmark datasets.
- Generalized threat classification or ML-based detection.
- Digital Physician, treatment engine, and organ replacement.
- Browser dashboard and sponsor-facing report generator.
- Real-world system integration.

## 3. Architecture

Synthetic ThreatCase → Candidate Defense → Evidence Validator → GDM Memory → Append-only Event Ledger → Generation Snapshot / Inheritance → Cohort Evaluation

The validator is a deterministic rule. Memory accepts only validated records whose canonical content hash verifies. The ledger records acquisition and revocation as separate events. A child generation records its parent manifest hash, inherited defense IDs, and a digest of the inherited defense snapshot.

## 4. Data contracts

### ThreatCase
- case_id: unique scenario identifier.
- family: synthetic threat family.
- label: malicious or benign.
- signal: synthetic observable string.

### DefenseRecord
- defense_id
- threat_family
- indicator
- evidence_case_ids
- threat_cases
- false_positive_rate
- validated
- source_generation
- schema_version
- sha256

The record hash covers all fields except sha256, serialized as canonical JSON with sorted keys and compact separators.

### Ledger event
- sequence
- event_type
- payload
- previous_event_sha256
- event_sha256

The event hash covers the event fields except event_sha256. Each event links to the previous event hash. Supported event types are defense_acquired, defense_revoked, and generation_created.

### Generation lineage
A generation manifest records:
- generation
- parent_generation
- parent_generation_event_sha256
- inherited_defense_ids
- parent_state_sha256

Generation branches inherit the active snapshot of their selected parent. A defense acquired later in a sibling branch is not implicitly inherited.

## 5. Admission rules

A candidate is validated only if:
1. Required fields are non-empty.
2. Evidence case IDs are unique.
3. Labels are restricted to malicious and benign.
4. At least the configured minimum number of malicious cases match the declared family.
5. The indicator matches every malicious evidence case in that family.
6. The measured false-positive rate among supplied benign cases does not exceed the configured threshold.
7. The resulting record hash verifies.

A failed candidate remains untrusted and is not added to memory.

This is a demonstrator rule, not a statistically sufficient validation protocol. Real validation needs larger, diverse, independently curated datasets and predeclared test splits.

## 6. Ledger integrity and limitations

- The ledger uses the Python standard library and a local JSONL file.
- Events are appended; revocation does not erase the original acquisition.
- Replay verifies sequence numbers, previous-event links, event hashes, and acquired defense-record hashes.
- A defense ID cannot be reused after revocation.
- A child generation records a snapshot of its selected parent's active defenses.
- The implementation supports one writer only; concurrent writes are outside this PoC.
- SHA-256 chaining is tamper-evident only if a trusted expected chain head is retained independently.
- An attacker able to rewrite the entire file and recompute every hash can forge a new chain. No signature, signer identity, trusted timestamp, or external anchor exists yet.
- Evidence provenance is not independently authenticated.

## 7. Experiment cohorts

The current deterministic evaluator separates:
- Known exact patterns.
- Benign same-family lookalikes.
- Mutated variants.
- Unseen threat families.

The current substring rule intentionally exposes false positives on benign lookalikes and fails to generalize to simple mutations or unseen families. These are known limitations, not successful results.

## 8. Repeated experiment protocol

- A caller supplies an integer seed; the same seed reproduces the same synthetic cohort manifest.
- Repeated runs use consecutive seeds from a declared base seed.
- Repetition count is bounded from 1 to 100.
- Each run records its seed and SHA-256 digest of the scenario cohorts.
- The runner summarizes recall, precision, and false-positive rate by cohort and comparison group.
- Seed variation diversifies synthetic strings only. It does not create independent real-world evidence, statistically representative samples, or confidence intervals.

## 9. Safety model

- All cases are synthetic strings created for this test harness.
- No external network access is required.
- No host inspection, command execution, file repair, credential access, or real tool invocation occurs.
- Detection returns a boolean only; no automated containment or remediation is implemented.
- The simulator must not be described as protecting a real system.

## 10. Test plan

- Valid defense is admitted and inherited.
- Failed validation does not enter memory.
- Tampered defense records and ledger events are rejected.
- Duplicate evidence IDs and reused defense IDs are rejected.
- Benign lookalikes contribute to false-positive measurement.
- Revocation preserves history and removes a defense from the active snapshot.
- Sibling branches do not inherit each other's later acquisitions.
- Inherited and no-memory control runs use the same deterministic cases.

## 11. Success criteria for this implementation slice

- All unit tests pass in GitHub Actions.
- No runtime third-party dependencies.
- Reproducible output for identical inputs.
- No network or privileged operations.
- Documentation explicitly identifies limitations.

Passing tests proves only the implemented simulator behavior, not the scientific hypothesis or real-world effectiveness.

## 12. Next implementation increments

1. Obtain the current workflow result for the ledger implementation.
2. Improve lookalike resistance and validation evidence quality.
3. Add experiment manifests, deterministic seeded scenario generation, and repeated cohorts.
4. Add independently verifiable evidence provenance and external anchoring for ledger checkpoints.
5. Add bounded healthcare diagnosis and recovery simulations.
6. Build a compact browser-based lab interface after the experiment data contract stabilizes.

---

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
