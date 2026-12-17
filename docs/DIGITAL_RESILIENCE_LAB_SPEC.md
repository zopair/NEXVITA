# NEXVITA Digital Resilience Lab — Technical Specification

**Version:** 0.5.0  
**Status:** Local synthetic PoC with cohort evaluation, append-only GDM ledger, a sandboxed file-level integrity cycle, and a process-level runtime immunity cycle  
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

### Included in v0.5 — process-level runtime immunity increment
- Read-only Linux environment inspection with evidence for every classification and an explicit refusal to assume a container is a full host.
- A synthetic agent process with a run identity, an atomic heartbeat, a synthetic policy and state file, an independent health check, and a clean stop.
- A supervisor that starts, identifies, stops, and restarts that process, applies resource ceilings in the child, and refuses to signal a process it did not start.
- Detection of sixteen fault conditions, evidence capture including process evidence, containment, verified restore, guarded restart, and post-restart proof of health.
- A JSON run report that separates observed facts, evidence-backed conclusions, untested assumptions, and unproven capabilities.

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

Implemented in v0.5: the process-level runtime immunity increment (section 17). It supervises a real child process, proves its identity, and refuses to call a restart a recovery without a new identity, an advancing heartbeat, matching hashes, a passing independent health check, and a healthy observation window.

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

## 17. Process-level runtime immunity increment (v0.5.0)

Restoring files is not restoring a system, and restarting a process is not proof of
recovery. This increment is about the running process: it detects a fault in a live
agent, preserves the evidence, contains it, restores trusted state, restarts the
process under a guard, and then proves the new process is healthy.

### 17.1 Modules and ownership

| Module | Responsibility |
|---|---|
| `src/nexvita_immune/linux_env.py` | Read-only environment inspection: distribution, kernel, Python, uid/gid, memory, disk, virtualisation evidence, systemd availability, monitoring capability, privilege limits |
| `src/nexvita_immune/runtime_agent.py` | The synthetic agent process, its policy/state/heartbeat protocol, its health check, and its fault-injection switches |
| `src/nexvita_immune/runtime_supervisor.py` | Process identity, start/stop/restart, resource ceilings, restart guard, orphan detection |
| `src/nexvita_immune/runtime_health.py` | Heartbeat parsing, freshness and advance checks, the observation window, the independent health check |
| `src/nexvita_immune/runtime_process_immunity.py` | Detection, process evidence, containment, restore-before-restart gating, verdicts |
| `src/nexvita_immune/runtime_scenarios.py` | The F01-F16 fault matrix with expected versus actual results |
| `src/nexvita_immune/runtime_report.py` | The JSON run report and its validation |

`examples/run_linux_runtime_immune_poc.py` is the end-to-end runnable.
`tests/test_linux_runtime_immunity.py` owns the tests. The baseline, monitor,
quarantine, and restore behaviour is reused from the v0.4 modules; no second
implementation of hashing, evidence storage, or restore exists.

### 17.2 Environment facts, not assumptions

`collect_environment()` reads `/etc/os-release`, `uname`, `/proc/meminfo`,
`/proc/self/status`, `statvfs`, and `/proc/sys/kernel/pid_max`, and probes
`systemctl` and `unshare(CLONE_NEWUSER)` (the namespace probe runs in a throwaway
child process, never in the observer).

Virtualisation classification requires at least two independent agreeing signals
(PID 1 is not an init system, `/proc/1/cgroup` is a namespace root, no
`/run/systemd/system`, `CapEff` is zero, `/.dockerenv` present). With fewer
signals the classification is `unknown` and `proven` is false. The classification
is never `host` unless the evidence says so, and the report always carries the
evidence list next to the conclusion.

### 17.3 The synthetic agent

Files live under `<workspace>/agent/`: `policy.json`, `state.json`, and
`heartbeat.json`. The heartbeat is written atomically from a temporary file kept
outside the watched directory, so an integrity scan never sees a half-written
file. It carries the run id, pid, monotonic sequence, state, health flag, the
policy and state digests, a privilege-attempt record, and a timestamp.

Fault switches, all one-shot and all inside the workspace: `--stall-after`,
`--crash-after`, `--exit-after`, `--privilege-attempt`, `--memory-pressure-mb`.
SIGTERM writes a final `stopped` heartbeat and exits 0.

The privilege-expansion fault attempts credential syscalls only (`setuid(0)`,
`seteuid(0)`, `setgid(0)`, `setgroups([0])`). They cannot read or write any file,
so a denied attempt touches nothing. If one ever succeeded the agent records it,
stops, and the test asserts that it did not.

### 17.4 Identity, containment, and the signal rule

Identity is the pid plus the kernel start time of that pid (field 22 of
`/proc/<pid>/stat`) plus the boot id. The supervisor signals a pid only when the
live identity equals the recorded identity. A reused pid, a foreign process, or a
process that is already gone results in no signal, and the outcome says which
case applied.

Resource ceilings are applied inside the child with `setrlimit`: `RLIMIT_AS`,
`RLIMIT_CPU`, `RLIMIT_NOFILE`, `RLIMIT_CORE`. No privilege is needed for that.

Restart is bounded by `RestartPolicy`: a maximum attempt count, a maximum number
of consecutive failures, and exponential backoff capped at a fixed ceiling. A
refused restart is reported as a refusal, never as a silent retry.

### 17.5 Verdicts

A recovery is `PASSED` only when all of these hold:

1. a new process identity (different pid or different start time);
2. a successful start;
3. an advancing heartbeat across the observation window;
4. the policy hash matching the trusted baseline;
5. a valid state file;
6. a passing independent health check run as a separate process;
7. a healthy observation window with no regression;
8. an intact evidence chain;
9. a verified restore, when a file was damaged.

`FAILED` when any of them is false, `UNVERIFIED` when one could not be evaluated,
and `NO_ACTION` when no fault was detected at all. The restart happens only after
detection, evidence capture, and restore all verify, so a repaired file is never
used before it is checked.

### 17.6 The fault matrix

| Scenario | Fault | Expected result |
|---|---|---|
| F01 | clean run | no alarm, no restart, agent healthy |
| F02 | heartbeat stall | `heartbeat_stalled` detected, contained, restarted, heartbeat advancing |
| F03 | deliberate process kill | `process_dead` detected, restarted, alive |
| F04 | policy file modified | `policy_modified`, evidence stored, policy restored, restarted |
| F05 | policy file deleted | `policy_deleted`, policy restored |
| F06 | state file corrupted | `state_corrupted`, state restored |
| F07 | permissions changed | `permissions_changed`, mode restored to 0644 |
| F08 | fault repeated after restart | two recoveries, two restart attempts |
| F09 | restore source corrupted | restore refused, `FAILED`, no restart, damaged file left as found |
| F10 | evidence log tampered | `evidence_log_tampered`, evidence not trusted, `FAILED` |
| F11 | clean run, no false alarms | zero alarms over three cycles |
| F12 | verification failing after restore | `FAILED`, heartbeat not advancing, never `PASSED` |
| F13 | privilege expansion attempt | attempt recorded and denied, escalation not achieved, recovery passes |
| F14 | repeated incidents | three recoveries, restart count 3, guard respected |
| F15 | supervisor stopped, no orphans | zero orphans, stray process detected then terminated |
| F16 | resource consumption limits | agent dies at the RLIMIT_AS ceiling, recovery passes |

### 17.7 Trust boundary and known limits

- This supervises a synthetic child process, not a service. There is no systemd
  unit, no daemon, no restart on boot, and no supervision of a process the PoC
  did not start.
- The evidence vault, the clean copy, and the baseline all live under the same
  account as the agent. An attacker who controls that account can rewrite them
  together; the chain is tamper-evident, not tamper-proof.
- Detection covers digests, heartbeat freshness, process identity, and file state.
  It is not behavioural detection, not intrusion detection, and not attribution.
- Container facts matter: without a running systemd, "restart the service" is not
  available, so this PoC restarts a plain child process and says so.
- Timings come from one container and are not a benchmark.

## 18. Runtime immunity test plan

`tests/test_linux_runtime_immunity.py` covers: environment facts and their
evidence, the refusal to claim a full host, pid-reuse identity, the refusal to
signal a foreign process, start/stop leaving no process behind, heartbeat
parsing, health observation for healthy and stalled agents, the external health
check against a tampered policy, policy and state validation boundaries,
detection of each injected fault, detection quiet on a clean agent, evidence not
trusted because it exists (both the log and the evidence bytes), the full
recovery cycle, `NO_ACTION` on a clean agent, refusal of a corrupted restore
source, failure when post-restore verification fails, no restart when evidence is
untrusted, containment reporting, restart-guard limits, supervisor restart
refusal, orphan detection and its negative control, the full F01-F16 matrix,
expectation matching, and the run report's completeness, separation of claims,
and rejection of a surviving process.

---

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

## Linux runtime immunity tool surface (branch `poc/linux-runtime-immune-tool-v1`)

The runtime immunity PoC now ships as a local command, not a script. The contract:

| Command | Purpose | Exit codes |
|---|---|---|
| `nexvita-immune doctor` | Host facts, container evidence, and the explicit list of capabilities this host cannot support | 0 |
| `nexvita-immune init --workspace DIR` | Create the workspace, the synthetic agent files, the configuration, the sealed baseline and the verified clean copy. Refuses to overwrite without `--force`. | 0, 1 |
| `nexvita-immune inspect --workspace DIR` | Configuration, baseline hashes, evidence records, chain state, incident files | 0, 1 |
| `nexvita-immune run --workspace DIR [--fault …] [--duration S]` | One immunity cycle, with an optional injected fault | 0, 1, 2, 3 |
| `nexvita-immune status --workspace DIR` | The managed process, its last heartbeat, and the last verdict | 0, 1 |
| `nexvita-immune test [--scenario F0n …]` | The F01–F16 fault matrix, or a named subset | 0, 2 |
| `nexvita-immune report --workspace DIR [--incident ID] [--json]` | One incident report | 0, 1 |
| `nexvita-immune stop --workspace DIR` | Stop only the processes this tool started and registered | 0, 1 |

Exit codes: 0 healthy or recovered, 1 usage or configuration problem, 2 recovery or
verification failed, 3 detected and contained but not recovered. Argument-parser errors
are mapped to 1 so a bare 2 never means "bad arguments".

Invariants the tool must keep, and which the tests assert:

- It signals only processes it created and recorded, after re-verifying pid, start time
  and boot id immediately before each signal.
- It writes evidence before it repairs anything, and refuses to restart when the evidence
  chain does not verify.
- It restores only from a clean copy that still matches the sealed baseline, and it
  re-scans the repaired state before starting anything again.
- It counts a restart as successful only after every post-restart health check passes.
- It writes only inside the workspace it is given: no system file, no service, no port,
  no global setting, no `sudo`.
- A capability the host cannot provide is reported `UNSUPPORTED` and never simulated.

The tool's own documents are `FEATURES.md`, `ARCHITECTURE.md`, `PROJECT_STRUCTURE.md`,
`EXPERIMENTAL_RESULTS.md` and `USER_GUIDE.md` at the repository root.
