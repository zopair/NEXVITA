# NEXVITA Runtime Self-Healing PoC — Linux Report

**Scope:** local, synthetic, sandboxed proof of concept. Not a production security control.
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**
**Report written:** 2026-12-17

This file is the complete delivery record for the runtime integrity / self-healing
increment. Everything needed to judge it is here: the branch, the commits, the files,
the commands, the measured test counts, the real scenario output, the performance
numbers, the evidence files, the security limits, and what was not tested.

---

## 1. What was built

A detect / preserve / restore / report cycle for files inside one declared scope
directory:

1. **Golden baseline** — an explicit file list, each with SHA-256, byte size, and
   POSIX permission bits, sealed into a manifest with its own digest, plus an
   independent clean copy kept outside the monitored scope.
2. **Integrity monitor** — read-only scan that recomputes digests (twice) and reports
   modified, deleted, and unauthorised added files, and permission changes when that
   check is enabled.
3. **Quarantine** — byte-exact capture of the infected file into an evidence vault,
   stored read-only, never overwritten, recorded in a hash-chained append-only log,
   never executed.
4. **Self-healing** — restore from the clean copy through a temporary write and an
   atomic `os.replace`, refusing symlinks and out-of-scope paths, verifying digest,
   size, and permission bits by a fresh read before reporting success.
5. **Immunity report** — JSON with `incident_id`, `affected_files`, `expected_hash`,
   `observed_hash`, `detection_result`, `quarantine_result`, `recovery_result`,
   `post_recovery_integrity`, `suspected_cause`, `evidence`, `proposed_defense_rule`,
   `confidence`, `limitations`, with observation and inference in separate fields.

Standard library only. No runtime dependency was added (`pyproject.toml`
`dependencies = []` is unchanged).

---

## 2. Branch, commits, and delivery

- **Branch:** `poc/immune-runtime-self-healing-v1`
- **Branch URL:** https://github.com/zopair/NEXVITA/tree/poc/immune-runtime-self-healing-v1
- **Base:** `main` at `790b2b9dec0187adfd65a81cf6fd2fcd5add45ef` (unchanged; `main` was not touched and nothing was merged)
- **Pull request:** none opened

| Commit | Message | Contents |
|---|---|---|
| `6422efbd7781f4e4bafb0c9c123cebb35468a3b2` | Add runtime integrity self-healing modules | the five `runtime_*.py` modules and `src/nexvita_immune/__init__.py` |
| `d1a50d5e29182cf8049b85b35a5cc69089b05aad` | Add runtime self-healing tests | `tests/test_runtime_self_healing.py`, `tests/README.md` |
| `e7f467854f7828d43d3c70dcf55434a18c64efbc` | Add runtime self-healing scenario | `examples/run_immune_runtime_scenario.py`, `examples/README.md` |
| `3907171fc12bff67c47ff950f028d62705c1194c` | Document runtime integrity increment | `docs/DIGITAL_RESILIENCE_LAB_SPEC.md`, `docs/IMPLEMENTATION_STATUS.md` |
| `8f30f33a0d9940e874f6d9bb9ff82ffd26575e8d` | Document runtime modules in package charter | `src/nexvita_immune/README.md` |
| `bd63394156a1d1b1062bfc66599be0d45f79defa` | Update repository map and quick start for runtime PoC | `REPOSITORY_MAP.md`, `POC_QUICKSTART.md` |
| *(this report)* | Report commit | `reports/IMMUNE_RUNTIME_POC_LINUX.md` |

**Branch head tree:** `e674572f944b3faaa65b8a2d181d08bbdb85dd15`

Delivery note, stated plainly: the branch was delivered through the GitHub web
interface because no push credential exists in this execution environment. That
produces one commit per upload batch instead of a single squashed commit, so the
work above is six commits rather than one. Every commit is authored as
`ALY HUSSEIN ZOPAIR <alyzopairaly@gmail.com>` and GitHub-signed (`verified: true`).

**Content verification.** The branch tree was compared against the locally built
commit file by file: all 108 blobs matched, and the tree object digest matched
exactly (`e674572f944b3faaa65b8a2d181d08bbdb85dd15` on both sides). The uploaded
files are byte-identical to the tested files.

---

## 3. Environment

| Item | Value |
|---|---|
| OS | Ubuntu 22.04.5 LTS |
| Kernel | Linux 7.3.4 x86_64 (`uname -a`: `Linux modal 7.3.4 #a0043496f847 SMP PREEMPT ... x86_64`) |
| Python | 3.10.12 (GCC 11.4.0) |
| pytest | 8.4.2 (dev dependency, installed with `python -m pip install "pytest>=8,<9"`) |
| Runtime dependencies | none (standard library only) |
| Network during tests and scenario | none |
| Privileges | unprivileged user; no `sudo`, no root, no service, no process control |

The timings below come from this single container run. They are not a benchmark and
do not transfer to another machine or filesystem.

---

## 4. Files added and modified

Added:

- `src/nexvita_immune/runtime_baseline.py` (438 lines) — scope path safety, SHA-256 hashing, sealed golden manifest, independent clean copy.
- `src/nexvita_immune/runtime_monitor.py` (285 lines) — integrity scan with a re-hash confirmation pass.
- `src/nexvita_immune/runtime_quarantine.py` (310 lines) — evidence vault with hash-chained append-only log.
- `src/nexvita_immune/runtime_healing.py` (311 lines) — verified restore through a temporary write and atomic replace.
- `src/nexvita_immune/runtime_immunity.py` (590 lines) — immunity report assembly/validation and the end-to-end cycle.
- `tests/test_runtime_self_healing.py` (643 lines) — 16 sandboxed tests.
- `examples/run_immune_runtime_scenario.py` (296 lines) — standalone scenario.
- `reports/IMMUNE_RUNTIME_POC_LINUX.md` — this report.

Modified:

- `src/nexvita_immune/__init__.py` — public exports for the new modules.
- `src/nexvita_immune/README.md` — module ownership and the invariants a future change must not weaken.
- `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` — version 0.4.0, new sections 13-16 (design, test plan, threat model, non-claims).
- `docs/IMPLEMENTATION_STATUS.md` — dated status entry, verified scope, explicit non-claims.
- `REPOSITORY_MAP.md` — new `reports/` section, new module ownership.
- `POC_QUICKSTART.md` — how to run the scenario.
- `tests/README.md`, `examples/README.md` — ownership entries.

Nothing outside this list changed. No existing module was copied or duplicated:
hashing and canonical JSON come from `provenance.py`, the GDM admission path stays
in `memory.py` and `ledger.py`, and no healthcare or logging code was re-created.

---

## 5. How to run it

From the repository root, on the branch:

```bash
# tests (dev dependency only)
python -m pip install "pytest>=8,<9"
python -m pytest

# the new suite alone, verbose
python -m pytest tests/test_runtime_self_healing.py -v

# the full scenario, small fixed set (5 files, 4 KB each)
PYTHONPATH=src python examples/run_immune_runtime_scenario.py

# the bounded larger set (100 files, 64 KB each)
PYTHONPATH=src python examples/run_immune_runtime_scenario.py --file-count 100 --file-size-kb 64

# keep the sandbox for inspection
PYTHONPATH=src python examples/run_immune_runtime_scenario.py --workspace /tmp/runtime-poc
```

Scenario limits: `--file-count` 1-200, `--file-size-kb` 1-1024. Default workspace is a
fresh temporary directory that is removed on exit. Exit code is 0 only when the whole
cycle succeeded.

---

## 6. Test results

Commands run and their real output:

```
$ python -m pytest
258 passed in 0.30s

$ python -m pytest tests/test_runtime_self_healing.py -v
16 passed in 0.07s
```

- **New tests: 16 passed, 0 failed, 0 skipped.**
- **Full suite: 258 passed, 0 failed.** That is the 242 pre-existing tests on `main`
  plus the 16 new ones.
- No test was modified or deleted to make this pass, and no test is marked xfail or skip.

| Test | Covers | Result |
|---|---|---|
| TEST 01 `test_01_baseline_creation_records_digest_size_and_permissions` | Baseline digest/size/permissions, manifest round trip, independent clean copy | PASSED |
| TEST 02 `test_02_unauthorised_modification_is_detected` | Modification detected, including a same-size change; confirmed by re-hash | PASSED |
| TEST 03 `test_03_file_deletion_is_detected` | Deletion detected | PASSED |
| TEST 04 `test_04_unauthorised_added_file_is_detected` | Added file detected and not silently deleted; cycle refuses to claim success | PASSED |
| TEST 05 `test_05_quarantine_preserves_the_infected_state` | Evidence byte-exact, read-only, non-executable, chain verified | PASSED |
| TEST 06 `test_06_self_healing_restores_the_original_file` | Restore content and permissions, atomic replace, no temp file left | PASSED |
| TEST 07 `test_07_integrity_is_verified_after_restore` | Post-restore scan clean, report statuses correct | PASSED |
| TEST 08 `test_08_symlink_attack_is_rejected_and_nothing_is_written_outside` | Symlink rejected, link replaced not followed, outside file untouched | PASSED |
| TEST 09 `test_09_baseline_tampering_is_detected` | Edited, re-hashed, and escaped manifests all rejected; unsigned baseline refused before restore | PASSED |
| TEST 10 `test_10_recovery_failure_never_reports_false_success` | Corrupted clean copy and impossible replace both report failure | PASSED |
| TEST 11 `test_11_repeated_incident_keeps_earlier_evidence` | Earlier evidence intact, chain links correct, rewritten log detected | PASSED |
| TEST 12 `test_12_immunity_report_json_is_valid_and_complete` | All required fields, evidence/inference separation, inactive rule, JSON round trip | PASSED |
| TEST 13 `test_13_clean_system_raises_no_alarm` | No findings, no evidence, no alarm | PASSED |
| TEST 14 `test_14_path_traversal_is_rejected` | Traversal rejected at build, manifest, restore, and clean-copy lookup | PASSED |
| TEST 15 `test_15_permission_change_detected_only_when_the_check_is_on` | Permission change detected only when enabled, and repaired | PASSED |
| TEST 16 `test_16_full_cycle_is_measured_and_leaves_a_consistent_state` | Measured phases, chain verified, consistent end state | PASSED |

Every test writes only inside pytest `tmp_path`. No test touches a real system file,
opens a socket, starts a subprocess, or executes anything taken from evidence.

**CI:** no GitHub Actions run happened for this branch, because no pull request was
opened and the workflow's push trigger does not list this branch name. The workflow
runs on pull requests touching `src/nexvita_immune/**` or `tests/**`, so opening a PR
would produce a CI result. Local results above are the only test evidence so far.

---

## 7. Full scenario results (real output)

Small fixed set, 5 files, 4 KB each. Digests are abbreviated in the log excerpt for
readability; the full values are in the table below it. Command:

```bash
PYTHONPATH=src python examples/run_immune_runtime_scenario.py --workspace /tmp/final-small
```

```
scope: /tmp/final-small/scope
workspace: /tmp/final-small
protected files: 5 (policy + 4 companion, 4 KB each)
[1] baseline built: 5 entries, manifest a1f636f503a46a1b..., clean copy verified=True
    agent_policy.json sha256=ccdbd557ded5b3884244cf29faff35be68b66fe480e8a115f088138e971ada74 size=154 mode=0o644
[2] breach simulated: agent_policy.json rewritten with escalated autonomy
[3] monitor: alarm=True findings=1 kinds=['modified']
    modified: agent_policy.json expected=ccdbd557...d4a74 observed=fc7e12b8...bf294 confirmed_by_rehash=True
[4] quarantined agent_policy.json -> INC-20261217T060615Z/001-agent_policy.json.evidence sha256=fc7e12b8...bf294 size=189
    evidence chain verified=True
[5] restore: attempted=True verified=True failure_reason=None
[6] verify: agent_policy.json sha256=ccdbd557...d4a74 size=154 matches_baseline=True post_scan_findings=0
[7] immunity report: /tmp/final-small/immunity-report.json
    detection=detected quarantine=quarantined recovery=restored post_recovery=verified
    evidence bytes=189 peak memory=139397 bytes
    timings ms={'baseline_ms': 4.171, 'detection_ms': 1.257, 'quarantine_ms': 0.69, 'restore_ms': 0.797, 'verification_ms': 1.118}
[8] CYCLE SUCCEEDED
```

Full digests from that run:

| Value | Digest / number |
|---|---|
| Baseline manifest digest | `a1f636f503a46a1b757f06dd1a5ae69b65cab4fba754dc72ea47e69893978cac` |
| Expected digest of `agent_policy.json` | `ccdbd557ded5b3884244cf29faff35be68b66fe480e8a115f088138e971ada74` |
| Observed (breached) digest | `fc7e12b847a91d12591809a09169d7990deb58df5d3edc69eb11aab1883bf294` |
| Restored digest | `ccdbd557ded5b3884244cf29faff35be68b66fe480e8a115f088138e971ada74` (matches baseline) |
| Evidence size | 189 bytes (the breached policy file) |
| Report `report_sha256` | `703224fb4e4215bee8e53075ee272d415ea3b9385bc95748942b7beff21eb4e4` |
| Confidence | `high`, score 1.0, `basis_type: inference` |
| Proposed defence rule | `status: proposed`, `activated: false` |

The breach itself: the scenario rewrites the policy from `autonomy: observe_only`
with `allowed_tools: ["read_status"]` to `autonomy: full_control` with
`allowed_tools: ["read_status", "write_file", "disable_audit"]`. That is a synthetic
write performed by the script; there is no malware and no real attack.

Immunity report key fields from the same run:

```json
{
  "incident_id": "INC-20261217T060615Z",
  "detection_result": {"status": "detected", "finding_count": 1, "change_types": ["modified"]},
  "quarantine_result": {"status": "quarantined", "evidence_count": 1, "evidence_bytes": 189,
                        "chain_verified": true, "executed": false},
  "recovery_result": {"status": "restored", "attempted": true, "verification_passed": true,
                      "failure_reason": null},
  "post_recovery_integrity": {"status": "verified", "finding_count": 0},
  "suspected_cause": {"basis_type": "inference"},
  "confidence": {"level": "high", "score": 1.0, "basis_type": "inference"},
  "proposed_defense_rule": {"status": "proposed", "activated": false,
                            "requires_independent_review": true}
}
```

Bounded larger set, 100 files, 64 KB each (6.2 MB total), also succeeded:

```
[1] baseline built: 100 entries, manifest b0a63a76b18d7c12..., clean copy verified=True
[3] monitor: alarm=True findings=1 kinds=['modified']
[5] restore: attempted=True verified=True failure_reason=None
[6] verify: ... matches_baseline=True post_scan_findings=0
[8] CYCLE SUCCEEDED
```

---

## 8. Performance numbers

All times are wall clock from `time.perf_counter()`, rounded to 0.001 ms. Memory is
the Python heap peak per phase from `tracemalloc`, in bytes. Evidence size is the
stored evidence byte count.

### Small set: 5 protected files, 4 KB each (3 consecutive runs)

| Phase | Run 1 | Run 2 | Run 3 | Range |
|---|---|---|---|---|
| Baseline creation | 3.572 ms | 3.211 ms | 3.880 ms | 3.211-3.880 ms |
| Detection (2 hash passes, 5 files) | 1.163 ms | 1.125 ms | 1.190 ms | 1.125-1.190 ms |
| Quarantine | 0.717 ms | 0.658 ms | 0.730 ms | 0.658-0.730 ms |
| Restore | 0.883 ms | 0.787 ms | 0.815 ms | 0.787-0.883 ms |
| Verification rescan | 1.159 ms | 1.110 ms | 1.107 ms | 1.107-1.159 ms |
| Evidence size | 189 B | 189 B | 189 B | constant |
| Heap peak (whole run) | 139 539 B | 139 472 B | 139 539 B | ~136 KiB |

Recorded run reported in section 7 (includes writing the manifest to disk):

| Phase | Time | Phase heap peak |
|---|---|---|
| Baseline creation | 4.171 ms | 96 620 B |
| Detection | 1.257 ms | 108 257 B |
| Quarantine | 0.690 ms | 114 097 B |
| Restore | 0.797 ms | 131 481 B |
| Verification | 1.118 ms | 139 397 B |
| **Whole cycle** | **8.033 ms** | **139 397 B** |

### Larger set: 100 protected files, 64 KB each, 6.2 MB scope (3 consecutive runs)

| Phase | Run 1 | Run 2 | Run 3 | Range |
|---|---|---|---|---|
| Baseline creation | 64.869 ms | 70.612 ms | 68.174 ms | 64.869-70.612 ms |
| Detection | 25.444 ms | 26.151 ms | 26.343 ms | 25.444-26.343 ms |
| Quarantine | 0.806 ms | 1.183 ms | 0.919 ms | 0.806-1.183 ms |
| Restore | 1.952 ms | 1.976 ms | 2.012 ms | 1.952-2.012 ms |
| Verification rescan | 25.527 ms | 25.690 ms | 26.002 ms | 25.527-26.002 ms |
| Evidence size | 189 B | 189 B | 189 B | constant |
| Heap peak (whole run) | 277 360 B | 277 360 B | 277 360 B | ~271 KiB |

Recorded large run: baseline 65.126 ms, detection 24.477 ms, quarantine 0.746 ms,
restore 1.936 ms, verification 24.183 ms, whole cycle **116.468 ms**, heap peak
277 151 B (phase peaks: baseline 269 647 B, detection 242 556 B, quarantine 182 156 B,
restore 217 428 B, verification 277 151 B).

Reading these numbers honestly: detection and verification scale with file count and
total bytes, because each protected file is hashed twice per scan. Quarantine and
restore scale with the damaged file, not the whole scope. A 100-file, 6.2 MB scope
costs about 0.1 s for a full detect-and-restore cycle in this container.

---

## 9. Evidence files

Evidence produced by the recorded small run, inside its sandbox
(`/tmp/final-small`, a temporary directory, not committed to Git):

| Path | SHA-256 | Size |
|---|---|---|
| `quarantine/INC-20261217T060615Z/001-agent_policy.json.evidence` | `fc7e12b847a91d12591809a09169d7990deb58df5d3edc69eb11aab1883bf294` | 189 B |
| `quarantine/evidence_log.jsonl` | chain-verified; record `record_sha256` `9dd9dabd4779db5b52dd7dc3010c2aabefc9c675931fd02e36c6f6e49cbb1f86` | 1 record |
| `golden-baseline.json` | `fb32a44fe8e79e8be0732585f42ce7832096cab65cb54d5ca98e95679a4790c9` | sealed manifest |
| `immunity-report.json` | `1f21bfd4910cbba5a37349fba42c03fedb7087a172c871e15dbfa1b5fe856546` (file); internal `report_sha256` `703224fb...b4e4` | report |
| `SHA256SUMS.txt` | lists the three digests above | — |

The evidence log record for that capture:

```json
{"incident_id":"INC-20261217T060615Z","sequence":1,"evidence_id":"INC-20261217T060615Z-ev001",
 "relative_path":"agent_policy.json","evidence_file":"INC-20261217T060615Z/001-agent_policy.json.evidence",
 "evidence_sha256":"fc7e12b8...bf294","evidence_size_bytes":189,
 "observed_sha256":"fc7e12b8...bf294","expected_sha256":"ccdbd557...d4a74",
 "previous_record_sha256":null,"record_sha256":"9dd9dabd...1f86","captured_at_utc":"2026-12-17T06:06:15Z"}
```

Evidence is deliberately not committed: it is generated per run inside a temporary
sandbox, and the repository rule is that generated outputs stay out of Git. Run the
scenario with `--workspace DIR` to keep a copy.

---

## 10. Security limits (absolute, as specified)

This PoC stays inside these limits, and the tests enforce the ones that are testable:

- Local experiment only. No real Linux system file is read, written, quarantined, or restored.
- No `sudo`, no root, no privilege change.
- No killing or signalling of system processes; no process control at all.
- No network access and no firewall change. The tests and scenario open no socket.
- No persistent service, daemon, timer, or background job.
- Nothing taken from evidence is executed, imported, unpacked, or evaluated.
- No access to personal secrets, credentials, keys, or personal data.
- No malware: every incident is a synthetic data modification produced by the test or scenario itself.
- Every write, quarantine, and restore happens inside a pytest `tmp_path` sandbox (tests) or inside the scenario workspace directory.
- A proposed defence rule is never activated automatically. It is emitted as `status: "proposed"`, `activated: false`, and stays inert until it passes tests and review through the existing evidence-gated GDM path.

**And the limit that matters most:** this does not stop an attacker who already
controls the account. The baseline, the clean copy, and the evidence vault all live
on the same account and filesystem as the protected files. That attacker can rewrite
the file, the manifest, and the clean copy together and the system will verify the
forged state consistently. Read-only mode on the clean copy is a speed bump, not a
boundary, and SHA-256 is integrity evidence, not authentication. This PoC does not
claim otherwise anywhere, and neither should anyone quoting it.

---

## 11. What was not tested, and what is not claimed

Not tested:

- No real attacker, no live intrusion, no malware sample, no host system file.
- No concurrent writer or race condition beyond the double-hash confirmation; no
  adversarial timing test between detection and restore.
- No filesystem-notification path, because none is used.
- No multi-user, multi-process, or distributed deployment.
- No large-scale load test: bounded to 200 files and 1024 KB per file by design.
- No test of an attacker who rewrites the baseline, the clean copy, and the evidence
  log together. That case is out of scope by construction, not by omission.
- No Windows or macOS behaviour: path and permission handling is POSIX-specific.
- No CI run for this branch (no pull request opened).
- No independent review of the code by another person.

Not claimed:

- Not endpoint protection, not anti-malware, not an intrusion-detection system.
- Not tamper-proof storage, not a signed audit log, not trusted timestamping.
- No attribution: the report says who changed what could not be established, and it
  says so in `suspected_cause.not_established`.
- No resistance to account-level compromise, as described in section 10.
- No automatic removal of unauthorised added files: they are quarantined and reported,
  and the cycle reports failure until a human decides.
- No automatic defence-rule activation.

---

## 12. Design decisions worth reviewing

1. **Manifest validation ignores current file state.** A manifest stays valid while
   the files it describes are being attacked; otherwise the attack would invalidate
   the reference used to detect it. Path syntax, digests, and the manifest digest are
   checked; current symlinks and deletions are the monitor's business. This was a
   deliberate change after a test showed manifest validation rejecting a baseline
   precisely because a protected file had been replaced by a symlink.
2. **A symlink at the target path is replaced, not followed.** The restore allows a
   symlink only as the final path component, so the atomic rename replaces the link
   entry. Nothing opens the link. A symlink in any parent component is rejected.
3. **Two hash passes per scan.** A difference found on the first read is re-hashed;
   an unstable second read is reported as unconfirmed rather than as a change.
4. **Success requires proof.** Restore reports success only after a fresh read of the
   restored file matches the baseline digest, size, and permission bits. A corrupted
   clean copy aborts before any write.
5. **Added files are not deleted.** Deleting something the system did not create is a
   destructive action; the cycle quarantines it, reports it, and refuses to claim success.
6. **Evidence outlives the repair.** Quarantine copies before restore touches the
   file, and earlier evidence is never overwritten (`O_CREAT|O_EXCL`, sequence numbers,
   hash chain).

---

## 13. Failures and unresolved limits

No test failed and no scenario run failed. The unresolved items are:

- **One commit per upload batch.** Delivery went through the GitHub web interface, so
  the work is six commits plus this report instead of one commit. Content is verified
  identical to the tested tree.
- **No CI run.** No pull request was opened, so GitHub Actions did not run for this
  branch. The local results in section 6 are the only test evidence.
- **No PR review.** Nothing was reviewed by a second person, and nothing was merged.
- **Added-file policy needs a human decision.** A file that appears inside the scope
  keeps the incident open until someone decides whether to remove it.
- **Clean-copy corruption needs a manual rebuild.** If the clean copy is damaged, the
  healer refuses to write; recovering requires rebuilding the baseline from a trusted
  source, which is out of scope here.
- **Baseline rebuild is not automated.** There is no path to re-baseline after an
  approved change; that has to be a deliberate, reviewed action.
- **Container-specific performance.** The timings are from one Ubuntu container and
  should not be read as a benchmark.

---

## 14. Exact reproduction

```bash
git clone https://github.com/zopair/NEXVITA.git
cd NEXVITA
git checkout poc/immune-runtime-self-healing-v1
python3 --version            # 3.10.12 in this report
python3 -m pip install "pytest>=8,<9"
python3 -m pytest            # 258 passed
python3 -m pytest tests/test_runtime_self_healing.py -v   # 16 passed
PYTHONPATH=src python3 examples/run_immune_runtime_scenario.py
PYTHONPATH=src python3 examples/run_immune_runtime_scenario.py --file-count 100 --file-size-kb 64
```

---

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This report records measured results from one Linux container. It is not an
independent validation, not a security certification, and not a claim that the
approach protects a real system against an attacker who controls the account.
