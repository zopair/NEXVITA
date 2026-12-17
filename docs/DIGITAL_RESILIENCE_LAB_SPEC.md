# NEXVITA Digital Resilience Lab — Technical Specification

**Version:** 0.4.0  
**Status:** Local synthetic PoC with cohort evaluation, append-only GDM ledger, and a sandboxed runtime integrity / self-healing cycle  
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

### Included in v0.4 — runtime integrity and self-healing increment
- Golden baseline manifest over an explicit file list: SHA-256, byte size, and permission bits per file, sealed with a manifest digest.
- Independent clean copy of every protected file, kept outside the monitored scope.
- Integrity monitor that recomputes digests (twice) and reports modified, deleted, and unauthorised added files, plus permission changes when that check is enabled.
- Evidence-preserving quarantine vault with a hash-chained append-only evidence log.
- Verified restore from the clean copy through a temporary write and an atomic replace.
- Immunity report as JSON, with observation and inference in separate fields.
- A standalone end-to-end scenario and 16 sandboxed tests.

### Explicitly deferred
- Cryptographic signatures, signer identity, trusted timestamps, and independent evidence attestations.
- Operating-system hardening of the baseline itself: signed manifests, remote attestation, TPM-backed keys, privilege separation, or an out-of-band reference the monitored account cannot rewrite.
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

Implemented in v0.4: the runtime integrity and self-healing increment (section 13), which is the file-level analogue of the healthcare recovery path and the first increment that acts on real bytes inside a sandbox instead of pure data structures.

## 13. Runtime integrity and self-healing increment (v0.4.0)

This increment adds the first part of the Digital Immune System that acts on real
bytes. It runs only inside a sandbox directory that the caller supplies, and it
treats the threat as **synthetic data modification**: a file inside the scope is
rewritten between two baseline reads.

### 13.1 Modules and ownership

| Module | Responsibility |
|---|---|
| `src/nexvita_immune/runtime_baseline.py` | Scope-relative path safety, SHA-256 file hashing, golden manifest creation, sealing and validation, independent clean copy |
| `src/nexvita_immune/runtime_monitor.py` | Read-only integrity scan: modified, deleted, added, permission change |
| `src/nexvita_immune/runtime_quarantine.py` | Evidence capture, append-only hash-chained evidence log, evidence integrity verification |
| `src/nexvita_immune/runtime_healing.py` | Verified restore from the clean copy with a temporary write and an atomic replace |
| `src/nexvita_immune/runtime_immunity.py` | Immunity report assembly and validation, and the end-to-end cycle |

`examples/run_immune_runtime_scenario.py` is the standalone runnable scenario.
`tests/test_runtime_self_healing.py` owns the tests. No existing module was
duplicated: hashing, canonical JSON, and the GDM admission path are reused from
`memory.py`, `provenance.py`, and `ledger.py`.

### 13.2 Golden baseline

- The caller names the protected files explicitly. There is no directory-wide wildcard protection.
- Each entry records the scope-relative path, SHA-256, byte size, and POSIX permission bits.
- The manifest is sealed with a SHA-256 digest over `schema_version`, `created_at_utc`, and the entry list.
- Validation runs before every use: schema version, entry field set, digest format, integer ranges, duplicate paths, path syntax, and the manifest digest itself.
- Path rules: no absolute path, no empty, `.` or `..` segment, no NUL byte, and no symlink in any component. The resolved path must stay inside the declared scope.
- The clean copy lives **outside** the monitored scope. Each copy is re-hashed immediately after it is written and stored read-only.
- Manifest validation deliberately does not consult current file state: a manifest stays valid while the files it describes are being attacked, otherwise the attack would invalidate the very reference used to detect it.

### 13.3 Integrity monitor

- Detection is digest comparison. The monitor never subscribes to filesystem notifications and never trusts metadata alone.
- A difference found on the first read is re-hashed before it is reported. An unstable second read is reported as unconfirmed rather than as a change.
- Deletion is confirmed by two independent existence checks.
- Added files are found by walking the scope without following symlinks; a symlink where a protected file should be is reported as `symlink_rejected`.
- Permission changes are reported only when `check_permissions=True`.
- The monitor is read-only.

### 13.4 Quarantine

- The infected bytes are copied byte-for-byte into a vault directory, then re-read and re-hashed; a mismatch aborts the capture.
- Evidence files are created with `O_CREAT|O_EXCL` and stored read-only (`0o400`). Earlier evidence is never overwritten.
- Each capture appends a record to a hash-chained JSONL log: sequence, previous record digest, record digest, evidence digest, size, observed and expected digests, and the capture timestamp.
- `verify_chain()` re-checks record digests, chain links, and that every stored evidence file still hashes to its record.
- Quarantined bytes are never executed, imported, unpacked, or analysed. Quarantine does not repair or remove the live file; the restore step does that afterwards, and the evidence survives it.

### 13.5 Self-healing restore

- The clean copy is re-hashed before it is used; a corrupted clean copy aborts the restore with no write.
- The write goes to a temporary file in the same directory, is flushed and fsynced, gets the baseline permission bits, and is then moved into place with `os.replace` (atomic on POSIX).
- A symlink at the target path is allowed only as the final component, so the atomic rename replaces the link entry. Nothing ever opens or writes through the link.
- A symlink in any parent component is rejected, as is any path that resolves outside the scope.
- Verification is a fresh read of the restored path: digest, size, and permission bits are compared with the baseline.
- Success is reported only when every requested file verified. A partial restore, a failed replace, or a mismatch reports failure.

### 13.6 Immunity report

The report is JSON with these fields:

`incident_id`, `affected_files`, `expected_hash`, `observed_hash`, `detection_result`, `quarantine_result`, `recovery_result`, `post_recovery_integrity`, `suspected_cause`, `evidence`, `proposed_defense_rule`, `confidence`, `limitations`.

- `evidence` holds observations only: paths, digests, sizes, permission bits, timestamps, evidence records, and the baseline manifest digest.
- `suspected_cause`, `proposed_defense_rule`, and `confidence` are labelled `basis_type: "inference"`. Validation rejects an evidence block that contains an inference field.
- `proposed_defense_rule` is emitted with `status: "proposed"` and `activated: false`. It stays inert until it passes tests and review through the existing evidence-gated GDM path. This increment adds no automatic rule activation.
- `limitations` is always present and non-empty.

### 13.7 Trust boundary and known limits

This is the most important section for anyone reading a green test run.

- A hash reference is **integrity, not authentication**. An attacker who controls the same account can rewrite the protected file, the baseline manifest, and the clean copy together; the system will then verify a forged state consistently.
- Read-only mode on the clean copy is a speed bump, not a boundary. The same account can `chmod` it.
- The evidence log is hash-chained, not signed. An attacker who rewrites the log and every evidence file together defeats the chain.
- Detection is digest comparison, not behavioural detection. It cannot see a change that keeps the recorded digest, and it cannot attribute a change to a person or a process.
- The restore path cannot undo changes outside the baseline scope, and it does not delete unauthorised added files: an added file is quarantined and reported, and the cycle deliberately reports failure until a human decides.
- Nothing here stops an attacker who already has account-level control. What it does is make a change visible, preserve the changed bytes as evidence, restore the known-good content, and record what happened in a form that a reviewer can check.

### 13.8 Performance measurement

The scenario records baseline, detection, quarantine, restore, and verification time with `time.perf_counter()`, evidence size from the vault records, and Python heap peak per phase with `tracemalloc`. Measured values are environment-specific and are recorded in `reports/IMMUNE_RUNTIME_POC_LINUX.md`. Load testing is bounded: the scenario caps at 200 files and 1024 KB per file.

## 14. Runtime integrity test plan

| Test | Covers |
|---|---|
| TEST 01 | Baseline creation: digest, size, permissions, manifest round trip, independent clean copy |
| TEST 02 | Unauthorised modification detected, including a same-size change |
| TEST 03 | File deletion detected |
| TEST 04 | Unauthorised added file detected, and not silently deleted |
| TEST 05 | Quarantine preserves the infected bytes, stores them read-only, never executable |
| TEST 06 | Self-healing restores the original content and permissions |
| TEST 07 | Integrity verified after restore, by a fresh scan |
| TEST 08 | Symlink attack rejected; nothing written outside the sandbox |
| TEST 09 | Baseline tampering detected, including a re-hashed forged manifest |
| TEST 10 | Recovery failure never reports a false success |
| TEST 11 | Repeated incident keeps earlier evidence and detects a rewritten log |
| TEST 12 | Immunity report JSON valid and complete, evidence and inference separate |
| TEST 13 | Clean system raises no alarm |
| TEST 14 | Path traversal rejected for build, manifest, restore, and clean copy lookup |
| TEST 15 | Permission change detected only when the check is enabled, and repaired |
| TEST 16 | Full cycle measured, evidence chain verified, no temporary file left behind |

## 15. Threat model of this increment

In scope: a local, same-account modification, deletion, addition, permission change, or symlink substitution inside one declared directory, performed between two baseline reads.

Out of scope: kernel-level or rootkit attacks, memory tampering, supply-chain compromise of the interpreter, tampering with the baseline by the same account, remote attackers, network intrusion, malware analysis, and any incident outside the declared scope. All cases in the tests are synthetic.

## 16. What this increment does not claim

It does not claim endpoint protection, anti-malware capability, tamper-proof storage, attribution, or resistance to an attacker with account-level control. It demonstrates a detect, preserve, restore, and report cycle that verifies its own work and refuses to report success it cannot prove.

---

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
