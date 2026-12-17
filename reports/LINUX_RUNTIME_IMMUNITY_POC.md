# NEXVITA Linux Runtime Immunity PoC — Report

**Scope:** local, synthetic, sandboxed proof of concept. Not a production control.
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**
**Report written:** 2026-12-17

This is the complete delivery record for the process-level runtime immunity increment.
It is self-contained: branch, commits, files, design, real environment facts, test
counts, the end-to-end result, performance, evidence digests, limits, and what was
not tested.

---

## 1. What this proves, and what it does not

It proves that, inside one sandbox directory, this code can supervise a real child
process, notice when that process dies, stalls, or has its policy or state file
tampered with, preserve the evidence, stop the process, restore trusted files from a
verified clean copy, start a new process, and then demonstrate with measurements that
the new process is healthy: new pid and kernel start time, an advancing heartbeat, a
matching policy hash, a valid state file, a passing independent health check, a
healthy observation window, and an intact evidence chain.

It does not prove that a real service can be recovered, that an attacker with the
same account can be stopped, or that any of this generalises beyond the synthetic
agent. Section 11 lists those limits in full.

---

## 2. Branch, commits, and links

- **Branch:** `poc/linux-runtime-immune-system-v1`
- **Branch URL:** https://github.com/zopair/NEXVITA/tree/poc/linux-runtime-immune-system-v1
- **Base:** `poc/immune-runtime-self-healing-v1` at `bced9e1625ec24e9dfba75bec19231d72097b979`
- **Branch head at delivery:** `dad9ce04b4208f78605798c1761675725ac7b927` (before this report commit)
- **`main`:** untouched at `790b2b9dec0187adfd65a81cf6fd2fcd5add45ef`
- **Previous branch:** untouched at `bced9e1625ec24e9dfba75bec19231d72097b979`
- **Pull request:** none opened, nothing merged

| Commit | Message |
|---|---|
| `11baae306575c077caabc69ace4281cde8d49910` | Add process-level runtime immunity modules |
| `7842ec71555bfd9404964d7a5c729ddceb84f1fa` | Add runtime immunity tests |
| `d9d2d86f340f97a25761b0139726997d11cc478f` | Add runtime immunity end-to-end example |
| `61331c3f7b95376f9a2c389ad94c99027258da73` | Document process-level runtime immunity increment |
| `b43f322ef0fdf730f46f2198cc697db3bddf53d5` | Update repository map and quick start for runtime immunity PoC |
| `033efea9cb38158f2fffd83f22586e3e50f92c7a` | Record runtime immunity JSON run report |
| `d4a75059068f137451cddb2b1c320a30d144ab52` | Fix monitoring probe and record per-scenario detection time |
| `dad9ce04b4208f78605798c1761675725ac7b927` | Record runtime immunity JSON run report (regenerated after the fix) |
| *(this report)* | Report commit |

Two commits carry the same message because the first recorded JSON report was
regenerated after a real defect was found and fixed: the `/proc/<pid>/task/<tid>/children`
probe was reading a file as a directory, so the report claimed that facility was
unavailable when it is available. The fix and the regenerated report are separate
commits so the history shows the correction rather than hiding it.

**Delivery route, stated plainly:** no push credential exists in this execution
environment, so the branch was delivered through the GitHub web interface. That
produces one commit per upload batch rather than one squashed commit. Every commit is
authored as `ALY HUSSEIN ZOPAIR <alyzopairaly@gmail.com>` and GitHub-signed.

**Content verification:** the branch tree object digest equals the locally tested tree
object digest (`09384cdbf4ee7bb402b0bdc4cdf60c2f6bfc0de9`, 119 files), and every file
blob matches byte for byte.

---

## 3. Real Linux environment facts

Collected by `collect_environment()` at run time. Every classification carries its
evidence.

| Fact | Observed value |
|---|---|
| Distribution | Ubuntu 22.04.5 LTS (22.04, Jammy Jellyfish) |
| Kernel | 7.3.4 `#a0043496f847 SMP PREEMPT Mon Dec 14 22:58:00 UTC 2026` |
| Architecture | x86_64 |
| Python | 3.10.12 CPython (GCC 11.4.0) |
| UID / GID / EUID | 1000 / 1000 / 1000, groups `[1000]`, not root |
| Memory | 2 040 788 kB total, 1 763 716 kB available |
| Free space at workspace | 532 502 241 280 B (~496 GiB) |
| CPU count | 1 |
| PID limit | 262144 |
| RLIMIT_NOFILE | soft 1024, hard 4096 |
| RLIMIT_AS / CPU | unlimited (the PoC imposes its own ceilings on children) |
| Host, VM, or container | **container, proven** (see evidence below) |
| systemd | binary present, **not running**: `systemctl is-system-running -> 'offline'`, `/run/systemd/system` absent |
| Effective capabilities | `CapEff=0000000000000000`; bounding set `000001ffffffffff` |
| NoNewPrivs | 1 |
| User namespaces | `unshare(CLONE_NEWUSER)` succeeded in a throwaway child process |
| sudo | binary present, never used |
| Monitoring available | `/proc` stat, status, smaps_rollup, boot_id, per-task children list, signals to own children |
| Monitoring unavailable | Yama ptrace_scope is absent; no ptrace, no eBPF, no audit subsystem |

Container evidence recorded by the run: PID 1 comm is `runch-agent`; PID 1 is not a
host init system; `/proc/1/cgroup` is `0::/` (cgroup v2 namespace root, no host
slice); `/run/systemd/system` is absent; `CapEff` is zero. Two or more agreeing
signals are required before the classification is marked proven, and the code refuses
to call a container a full host.

Reported as unsupported in this environment: systemd unit supervision, privileged
operations, root-only operations, network and firewall control, kernel parameter
changes.

---

## 4. Files added and modified

Added:

- `src/nexvita_immune/linux_env.py` — read-only environment inspection.
- `src/nexvita_immune/runtime_agent.py` — the synthetic agent process.
- `src/nexvita_immune/runtime_supervisor.py` — identity, supervision, restart guard, orphan detection.
- `src/nexvita_immune/runtime_health.py` — heartbeat and health proof.
- `src/nexvita_immune/runtime_process_immunity.py` — detection, evidence, containment, restore gating, verdicts.
- `src/nexvita_immune/runtime_scenarios.py` — the F01-F16 fault matrix.
- `src/nexvita_immune/runtime_report.py` — the JSON run report.
- `tests/test_linux_runtime_immunity.py` — 37 tests.
- `examples/run_linux_runtime_immune_poc.py` — the end-to-end run.
- `reports/LINUX_RUNTIME_IMMUNITY_POC.md` — this report.
- `reports/linux-runtime-immunity-run.json` — one recorded run (38 KB).

Modified:

- `src/nexvita_immune/__init__.py` — public exports.
- `src/nexvita_immune/README.md` — module ownership and the invariants.
- `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` — version 0.5.0, sections 17-18.
- `docs/IMPLEMENTATION_STATUS.md` — dated status, verified scope, non-claims.
- `REPOSITORY_MAP.md`, `POC_QUICKSTART.md`, `tests/README.md`, `examples/README.md`.

Not changed: `main`, the previous branch, `pyproject.toml` (no dependency added), any
licence or IP document, and the authorship notice.

---

## 5. Design and implementation

### 5.1 Detection is evidence, not a guess

Every finding names what was observed and what was expected: digest, size, permission
bits, heartbeat age, sequence number, pid and kernel start time. File findings reuse
the v0.4 monitor, which hashes twice before reporting. A heartbeat is only "stalled"
when its file mtime is older than the configured threshold, and a process is only
"dead" when the recorded identity no longer occupies the pid.

### 5.2 Identity is not a pid

`ProcessIdentity` is pid + kernel start time (field 22 of `/proc/<pid>/stat`) + boot
id. `ProcessSupervisor.stop()` re-reads the live identity before signalling and does
nothing if it does not match. That is what stops the supervisor from killing an
unrelated process that inherited the pid, and it is covered by a test that points the
recorded identity at the test process itself with a wrong start time and then asserts
the test process is still alive.

### 5.3 Containment, then restore, then restart, then proof

The order is enforced by a gate: detection → evidence capture → containment →
restore (only from a clean copy that still matches the baseline) → post-restore
rescan → restart → health proof. Restart is skipped entirely if evidence is not
intact, containment did not complete, the restore was refused, or the repaired state
still fails the scan. A repaired file is therefore never used before it is verified.

### 5.4 A restart is not recovery

`PASSED` requires all of: new process identity, successful start, advancing
heartbeat, policy hash intact, state file valid, passing independent health check,
healthy observation window, intact evidence chain, and a verified restore when a file
was damaged. Any false check gives `FAILED`; a check that could not be evaluated gives
`UNVERIFIED`; a clean run gives `NO_ACTION`.

### 5.5 Loops are bounded

`RestartPolicy(max_attempts=3, max_consecutive_failures=2, base_backoff_s=0.15,
max_backoff_s=1.5)` refuses further restarts at the limit, counts consecutive
failures, and applies capped exponential backoff. A refusal is reported as a refusal.

### 5.6 Resources are bounded in the child

Every agent runs with `RLIMIT_AS` (default 256 MB), `RLIMIT_CPU` (30 s),
`RLIMIT_NOFILE` (256), and `RLIMIT_CORE` (0) applied inside the child. F16 proves the
ceiling holds: the agent tries to allocate 200 MB under a 96 MB cap and dies with
`MemoryError` (exit code 4).

### 5.7 Reuse, not duplication

Hashing, the golden baseline, the integrity monitor, the quarantine vault, and the
verified restore all come from the v0.4 modules. This increment adds process concerns
only. The GDM ledger, `memory.py`, and the healthcare package are untouched.

---

## 6. Test results

Commands actually run on this branch:

```
$ python -m pytest tests/test_linux_runtime_immunity.py -o addopts="" -q
37 passed in 30.95s

$ python -m pytest -o addopts="" -q
295 passed in 33.02s
```

- **New tests: 37 passed, 0 failed, 0 skipped.**
- **Full suite: 295 passed, 0 failed.** That is 258 pre-existing tests plus 37 new.
- No existing test was modified, skipped, or deleted.

What the 37 tests cover: environment facts and their evidence; the refusal to claim a
full host; pid-reuse identity; refusal to signal a process the supervisor did not
start; start/stop leaving no process behind; a killed child being reaped; heartbeat
parsing rejections; healthy and stalled health observation; the external health check
against a tampered policy; policy and state validation boundaries; detection of each
injected fault (modified, deleted, corrupted, permissions, process kill, stall,
privilege attempt); detection quiet on a clean agent; evidence not trusted merely
because it exists (tampered log and tampered evidence bytes); the full recovery cycle;
`NO_ACTION` on a clean agent; refusal of a corrupted restore source; failure when
post-restore verification fails; no restart when evidence is untrusted; containment
reporting; restart-guard limits and backoff maths; supervisor restart refusal at the
limit; orphan detection with a negative control; the complete F01-F16 matrix; scenario
expectation matching; and the run report's completeness, claim separation, and
rejection of a surviving process.

**CI:** no GitHub Actions run happened for this branch, because no pull request was
opened and the workflow's push trigger does not list this branch name. The local runs
above are the only test evidence.

---

## 7. End-to-end run result

Command:

```bash
PYTHONPATH=src python examples/run_linux_runtime_immune_poc.py --workspace /tmp/deliver-rt3 \
  --tests-new 37 --tests-total 295 --tests-failed 0
```

Exit code: **0**. Run id `RUN-20261217T062645Z`, 2026-12-17T06:26:45Z to 06:27:05Z.

```
[1] environment   : Ubuntu 22.04.5 LTS / kernel 7.3.4 / python 3.10.12 / uid 1000 gid 1000
                    container (proven=True), systemd running=False, CapEff=0000000000000000
[3] agent files   : policy sha256=6c4c7db9…b0b4c   state sha256=acd1aa46…e503
[4] baseline      : manifest sha256=6c0b4823…9829 (2 entries, clean copy verified)
[5] start         : pid=2520 start_ticks=59033 run_id=RUN-20261217T062645Z-main
[6] heartbeat     : sequence=2 healthy=True policy_sha256=6c4c7db9…b0b4c
[7] fault         : policy_modified (policy rewritten with autonomy full_control)
[8] detected      : ['policy_modified']
[9] evidence      : 2 records, ~1.9 KB, chain_intact=True
[10] contained    : stopped=True identity_verified=True orphans=0
[11] restore      : verified=True files=['policy.json']
[12] restart      : started=True pid=2521 (new identity, start_ticks 59061)
[13] heartbeat    : advancing=True over 11 samples, all 10 health checks true
[14] integrity    : repaired_state_clean=True policy_hash_intact=True
[15] evidence log : intact=True
status: PASSED
[extra] fault matrix F01-F16: 16/16 passed
[16] report       : runtime-immunity-report.json, sha256 025e9dd4a27482a3aa5992f10551c468061bc4f484ff6bbaee43fd171f95a216
[17] cleanup      : orphans_after_cleanup=0, scenario orphans=0, force_terminated=[]
```

Identity change, from the recorded report: before the fault `pid 2520,
start_ticks 59033`; after recovery `pid 2521, start_ticks 59061`; same boot id
`cdd2fbd1-55ac-41b6-ad84-b1c609075942`.

File hashes before and after, from the recorded report:

| File | Before the fault | After recovery | Baseline | Match |
|---|---|---|---|---|
| `agent/policy.json` | `0390de5da963e7ddeddd7f8cb45404a7b646607a63e8bf369d6fb72f594b859e` | `6c4c7db94f455537b89216300c793247a838bfb959225196800457b0f6070b4c` | same as after | yes |
| `agent/state.json` | `acd1aa46ee62b0e0db025dcaf7a14569aa7381ea84ce28b742c4bd316555e503` | same | same | yes |

Evidence digests, from the recorded report:

| Evidence | SHA-256 |
|---|---|
| `evidence/process-RUN-20261217T062645Z-main.json` (process evidence) | `4e5cc4d34e122450469bf08b9515461534a58e5061b16f6c375114ce224fe3ba` |
| `quarantine/INC-RUN-…/001-process_evidence.json.evidence` | `4e5cc4d34e122450469bf08b9515461534a58e5061b16f6c375114ce224fe3ba` |
| `quarantine/INC-RUN-…/002-policy.json.evidence` (the tampered policy) | `0390de5da963e7ddeddd7f8cb45404a7b646607a63e8bf369d6fb72f594b859e` |
| `agent/policy.json` after recovery | `6c4c7db94f455537b89216300c793247a838bfb959225196800457b0f6070b4c` |
| `clean-copy/files/policy.json` | `6c4c7db94f455537b89216300c793247a838bfb959225196800457b0f6070b4c` |

The evidence files live inside the run workspace (`/tmp/deliver-rt3`), which is
temporary and not committed. Their digests above are the record; rerun with
`--workspace DIR` to keep a copy.

### The fault matrix, all sixteen scenarios

| Scenario | Fault | Expected | Actual | Verdict | Time |
|---|---|---|---|---|---|
| F01 | clean run | no alarm, no restart | alarm false, 0 restarts, agent alive | PASSED | 867 ms |
| F02 | heartbeat stall | `heartbeat_stalled`, restart, advancing | detected, 1 restart, advancing | PASSED | 1526 ms |
| F03 | process kill (SIGKILL) | `process_dead`, restart, alive | detected, 1 restart, alive | PASSED | 809 ms |
| F04 | policy modified | detected, evidence, restored, restart | 2 evidence records, restored, 1 restart | PASSED | 776 ms |
| F05 | policy deleted | detected, restored | restored, present after | PASSED | 777 ms |
| F06 | state corrupted | detected, restored | restored | PASSED | 780 ms |
| F07 | permissions changed | detected, mode back to 0644 | `0o644` | PASSED | 782 ms |
| F08 | fault repeated after restart | two recoveries | 2 restarts, alive | PASSED | 1574 ms |
| F09 | restore source corrupted | refused, `FAILED`, no restart | restore refused, no restart, file left tampered | PASSED | 133 ms |
| F10 | evidence log tampered | `evidence_log_tampered`, `FAILED` | chain intact false, `FAILED` | PASSED | 784 ms |
| F11 | clean run, no false alarms | 0 alarms over 3 cycles | 0 alarms, 0 restarts | PASSED | 1233 ms |
| F12 | verification fails after restore | `FAILED`, never `PASSED` | heartbeat not advancing, `FAILED` | PASSED | 974 ms |
| F13 | privilege expansion attempt | denied, not achieved, recovery passes | 4 operations denied, uid unchanged | PASSED | 774 ms |
| F14 | repeated incidents | 3 recoveries, guard respected | 3 restarts, all `PASSED` | PASSED | 2702 ms |
| F15 | supervisor stopped, no orphans | 0 orphans, stray detected | 0 orphans, stray detected and terminated | PASSED | 434 ms |
| F16 | resource limits | dies at the cap, recovery passes | exit 4 (`MemoryError`) under a 96 MB cap | PASSED | 3596 ms |

Total for the matrix: 18 521 ms.

---

## 8. Performance

Wall clock from `time.perf_counter()`, single container, 1 CPU. Not a benchmark.

Primary cycle, recorded run (`RUN-20261217T062645Z`):

| Stage | Time |
|---|---|
| Detection (2 hash passes + heartbeat + identity + evidence chain) | 0.549 ms |
| Evidence capture (process evidence + policy evidence + chain verify) | 3.453 ms |
| Containment (identity re-check, SIGTERM, wait, reap, orphan scan) | 63.873 ms |
| Restore (clean-copy verification, temp write, atomic replace, re-hash) | 0.978 ms |
| Post-restore rescan | 0.340 ms |
| Restart (new process, wait for first heartbeat) | 202.876 ms |
| Health observation (11 samples over 0.5 s + external health check) | 562.886 ms |

Three earlier runs of the same cycle gave the same shape: detection 0.48-0.59 ms,
evidence 2.26-2.69 ms, containment 63.7-64.5 ms, restore 0.85-1.46 ms, restart
203-214 ms, health observation 560-563 ms.

Reading these honestly: the two dominant numbers are deliberate waits, not work.
Containment is ~64 ms because the child must be reaped; restart is ~203 ms because a
fresh Python interpreter has to start and write its first heartbeat; the observation
window is 500 ms by configuration. Actual detection of a tampered file costs well
under a millisecond for a two-file scope.

Scenario cost is dominated by those same waits: the full sixteen-scenario matrix is
18.5 s, of which F14 (three full recoveries) and F16 (memory pressure plus recovery)
are the largest at 2.7 s and 3.6 s.

---

## 9. JSON run report

- File in the branch: `reports/linux-runtime-immunity-run.json`
- Link: https://github.com/zopair/NEXVITA/blob/poc/linux-runtime-immune-system-v1/reports/linux-runtime-immunity-run.json
- SHA-256 of that file: `025e9dd4a27482a3aa5992f10551c468061bc4f484ff6bbaee43fd171f95a216`
- Size: 38 KB

It contains the required sections: `linux_environment`, `privilege_limits`,
`test_scope`, `process_identities`, `fault_scenarios`, `detection_time`,
`containment_results`, `restore_attempts`, `restart_count`, `heartbeat_results`,
`file_hashes_before_after`, `health_check_results`, `false_alarms`, `failures`,
`resource_use`, `cleanup_results`, `unsupported_capabilities`,
`run_and_test_commands`, `actual_test_results`, `evidence_sha256`,
`important_file_sha256`.

It also separates the four kinds of claim the way the specification requires:

- `observed_facts` — measured in this run: versions, uids, pids, digests, timings.
- `evidence_backed_conclusions` — what this run's evidence supports.
- `untested_assumptions` — taken for granted, not measured, for example that `/proc`
  start times are stable for a process lifetime and that the workspace filesystem
  preserves atomic rename semantics.
- `unproven_capabilities` — what this PoC explicitly does not establish, including
  resistance to an account-level attacker and real service supervision.

`validate_run_report()` rejects a report with a missing section, an empty claims list,
or a non-zero `orphans_after_cleanup`. The example run exits non-zero if validation
fails.

---

## 10. How to run it

```bash
git clone https://github.com/zopair/NEXVITA.git
cd NEXVITA
git checkout poc/linux-runtime-immune-system-v1
python3 --version                     # 3.10.12 in this report
python3 -m pip install "pytest>=8,<9"

# tests
python3 -m pytest tests/test_linux_runtime_immunity.py -v   # 37 passed
python3 -m pytest                                          # 295 passed

# the end-to-end run (single fault + the F01-F16 matrix)
PYTHONPATH=src python3 examples/run_linux_runtime_immune_poc.py

# one fault, keep the workspace, choose the fault
PYTHONPATH=src python3 examples/run_linux_runtime_immune_poc.py --fault process_kill --keep
PYTHONPATH=src python3 examples/run_linux_runtime_immune_poc.py --fault heartbeat_stall

# skip the matrix (faster)
PYTHONPATH=src python3 examples/run_linux_runtime_immune_poc.py --skip-scenarios
```

Flags: `--fault {policy_modified,policy_deleted,state_corrupted,permissions_changed,process_kill,heartbeat_stall}`,
`--workspace DIR`, `--keep`, `--json-report PATH`, `--skip-scenarios`,
`--observation-seconds`, `--tests-new/--tests-total/--tests-failed` (recorded in the
report).

---

## 11. Safety limits, and what was not tested

Absolute limits this PoC keeps, and the tests that hold it to them:

- No sudo, no root: runs as uid 1000; `setuid_used` and `sudo_used` are reported false.
- No system file touched: no path under `/etc`, `/usr`, `/boot`, `/lib`, `/var` is read or written.
- No package installation or removal.
- No firewall, kernel parameter, or hostname change.
- No signal to a process this PoC did not start; identity is pid + kernel start time + boot id, and a mismatched identity means no signal.
- No interaction with a real Linux service; no systemd unit is created (and none could be: systemd is not running here).
- No access to passwords, SSH keys, or personal files.
- No execution of untrusted content; evidence is stored, never run.
- No persistent service, cron job, or startup entry; every process is a child of the test and is stopped before exit.
- No network connection and no listening port.
- Bounded resources: RLIMIT_AS, RLIMIT_CPU, RLIMIT_NOFILE, RLIMIT_CORE on every child.
- Every mutation, fault, and restore stays inside one temporary workspace directory.

Not tested, and not claimed:

- No real attacker, no real intrusion, no malware. Every incident is a synthetic write by the test or the scenario.
- No real service: no systemd unit, no daemon, no restart on boot, no supervision of a process the PoC did not start.
- No resistance to an attacker who controls this account: the baseline, the clean copy, and the evidence vault are all writable by it, and SHA-256 verifies whatever is there.
- No attribution: the report says what changed, never who or why.
- No behavioural detection: only digests, heartbeat freshness, process identity, and file state are checked.
- No multi-host, distributed, or clustered recovery.
- No kernel-level, memory-inspection, or rootkit defence.
- No Windows or macOS behaviour; POSIX-specific throughout.
- No long soak: the observation window is half a second by configuration, and the matrix runs once per invocation.
- No CI run for this branch (no pull request opened) and no independent review.

---

## 12. Unresolved issues and honest gaps

1. **Delivery produced eight commits instead of one.** The GitHub web interface was the
   only available route; each upload batch is its own commit. Content is verified
   identical to the tested tree.
2. **One defect was found and fixed during delivery**, not before: the
   `/proc/<pid>/task/<tid>/children` probe read a file as a directory, so the first
   recorded report said that facility was unavailable. It is available. The fix and the
   regenerated report are their own commits; the report you are reading reflects the
   fixed code.
3. **`agent_resource_usage` in the JSON report is read after the process stops**, so
   `VmHWM`/`VmRSS` come back null there. Peak memory for the fault case is measured in
   F16 while the process is alive, and that is where the memory numbers are real.
4. **`detection_time.per_scenario_ms` is null for F15**, because that scenario stops the
   supervisor instead of running a detection cycle. It is recorded as null rather than
   invented.
5. **A killed child is a zombie until reaped**, so `stop()` still sees its identity and
   sends SIGTERM to a zombie before reaping it. Harmless, and the test asserts the
   reaped return code is `-SIGKILL`, but it is worth knowing.
6. **The clean copy and the baseline are not protected from the account that owns
   them.** This is the central limit of both PoCs in this repository, and the JSON
   report repeats it in `unproven_capabilities`.

---

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This report records measured results from one Linux container. It is not an
independent validation, not a security certification, and not a claim that the
approach protects a real service against an attacker who controls the account.
