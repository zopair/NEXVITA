# NEXVITA Linux Runtime Immunity Tool — Delivery Report

**Branch:** [`poc/linux-runtime-immune-tool-v1`](https://github.com/zopair/NEXVITA/tree/poc/linux-runtime-immune-tool-v1)
**Base:** `poc/linux-runtime-immune-system-v1`
**Tool:** `nexvita-immune` 1.0.0
**Date:** 2026-12-17
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This report is committed inside the branch it describes. The branch head SHA and the
total commit count are given in the delivery message and can be verified with:

```bash
git log --oneline poc/linux-runtime-immune-tool-v1
git rev-parse poc/linux-runtime-immune-tool-v1
```

`main` and every earlier branch are untouched by this work.

---

## 1. Commits on this branch

| SHA | Message | Scope |
|---|---|---|
| `9dfe33c` | Harden process identity, heartbeat validation and restart accounting | The three engineering fixes (A) plus 19 regression tests |
| `99bc87b` | Add nexvita-immune CLI and console entry point | The eight-command tool and `pyproject.toml` entry point |
| `f61931f` | Wire containment policy through the cycle and cover the CLI with tests | Containment policy made real, 39 CLI tests, experiment runner |
| `41292a8` | Record an incident timeline and final process state in the report | Timeline, restart attempt list, final process state in every incident report |
| final commit | Documentation and this report | `FEATURES.md`, `ARCHITECTURE.md`, `PROJECT_STRUCTURE.md`, `EXPERIMENTAL_RESULTS.md`, `USER_GUIDE.md`, rewritten `README.md`, this report, the committed run report, and the updated repository docs |

## 2. Files added or changed

**Added**

| Path | Purpose |
|---|---|
| `src/nexvita_immune/cli.py` | The `nexvita-immune` command surface: `doctor`, `init`, `inspect`, `run`, `status`, `test`, `report`, `stop`; documented exit codes |
| `tests/test_runtime_tool_fixes.py` | 19 regression tests for the three engineering fixes |
| `tests/test_runtime_tool_cli.py` | 39 tests covering every command, exit code, the report contents and the containment policy |
| `examples/run_operational_immunity_experiment.py` | NEXVITA Operational Immunity Experiment v1 |
| `reports/operational-immunity-experiment.json` | The committed run report of that experiment |
| `reports/LINUX_RUNTIME_IMMUNITY_TOOL.md` | This report |
| `FEATURES.md` | Feature register with classification, evidence and limits |
| `ARCHITECTURE.md` | Components, data flow, fault cycle, recovery sequence, diagrams |
| `PROJECT_STRUCTURE.md` | File map for the tool and the layout it creates |
| `EXPERIMENTAL_RESULTS.md` | Measured test, scenario and experiment results |
| `USER_GUIDE.md` | Install, first workspace, experiment, tool use, reading evidence, stopping, troubleshooting |

**Changed**

| Path | Change |
|---|---|
| `src/nexvita_immune/runtime_supervisor.py` | Process identity registry, pidfd signalling, identity re-verification before each signal, `StopDecision` log, `confirm_restart()`, `terminate_registered_processes()`, `RestartAttempt.health_verified`/`.success`/`.incident_id`, `RestartGuard.begin_incident()` |
| `src/nexvita_immune/runtime_health.py` | Strict field validators (a string `"false"` is rejected), heartbeat `start_ticks`/`boot_id`, origin proof, sequence monotonicity, state and policy checks each cycle |
| `src/nexvita_immune/runtime_agent.py` | Heartbeat now carries its own pid, start time and boot id |
| `src/nexvita_immune/runtime_process_immunity.py` | Incident-scoped restart accounting, `confirm_restart(health_verified=…)`, containment policy (`stop_and_restore` / `report_only`), report of the policy in the result |
| `src/nexvita_immune/runtime_report.py` | `timeline`, `restart_attempts` added to every incident report |
| `src/nexvita_immune/runtime_scenarios.py` | One real bug fixed: F02 cleared its stall injection after the cycle instead of before, so the restarted agent inherited the fault and the scenario passed on a timing coincidence |
| `pyproject.toml` | `[project.scripts] nexvita-immune = "nexvita_immune.cli:main"` |
| `README.md` | Rewritten: Part I is the tool (problem, solution, features, architecture, quick start, results, proven limits, status, PoC and enterprise readiness, IP); Part II keeps the existing architecture blueprint |
| `REPOSITORY_MAP.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/DIGITAL_RESILIENCE_LAB_SPEC.md`, `POC_QUICKSTART.md`, `tests/README.md`, `examples/README.md` | Updated to point at the tool, its tests and its documents |

No earlier test was edited to make it pass. No licence, IP or authorship statement was
changed. `main` was not touched.

## 3. The three engineering fixes

### 3.1 Process identity and safe termination

- Every process the tool creates is recorded as `ProcessIdentity(pid, start_ticks, boot_id, run_id, cmdline_sha256)`. `start_ticks` is field 22 of `/proc/<pid>/stat`; `boot_id` separates two boots; `run_id` is assigned by the supervisor.
- `ProcessSupervisor._signal()` re-reads the live identity immediately before each signal and compares it with the recorded one. Every decision is stored as a `StopDecision` with the recorded identity, the live identity, whether a pidfd was used, and a reason.
- Signals go through a pidfd where the kernel supports it (`os.pidfd_open` + `signal.pidfd_send_signal`), with a verified-pid fallback where it does not.
- `SIGTERM` first; `SIGKILL` only after a second identity verification and a timeout, recorded as an escalation.
- A process found by name, path or workspace marker but absent from the identity registry is reported and never signalled.
- PID reuse, exit during verification, and a foreign process are all handled and tested.

### 3.2 Heartbeat validation

- Strict validators: wrong type is rejected, and a string `"false"` is not read as a boolean.
- The heartbeat carries the writer's pid, start time and boot id; the pid is verified in every sample, and the identity is compared with the restarted process identity.
- Sequence numbers must advance; duplicate and stale samples are rejected.
- Stalled and stopped heartbeats are distinguished and both detected.
- State and policy hash are re-validated every cycle; the independent health check runs as a separate process.
- A sample whose origin cannot be proven fails the observation instead of counting as healthy.

### 3.3 Restart accounting and loop prevention

- A restart is recorded as successful only after every post-restart health check passes; a started process with a failing health check is a failed recovery cycle.
- The attempt ceiling is enforced; further faults are refused with a stated reason.
- Backoff is bounded and recorded per attempt (measured: 0.15 s, 0.30 s, 0.60 s).
- Each incident gets its own id, and attempts are attributed to the incident that caused them.

## 4. Regression tests for the required cases

`tests/test_runtime_tool_fixes.py`, 19 tests, all passing. Each required case is covered:

| Required case | Test |
|---|---|
| PID reuse | yes |
| Attempt to stop a process outside the test | yes |
| Process exiting during identity verification | yes |
| Wrong-typed boolean heartbeat | yes |
| Heartbeat with a stale pid | yes |
| Duplicated or stalled heartbeat | yes |
| Heartbeat from a different process | yes |
| Successful start then failed health check | yes |
| Exceeding maximum restart attempts | yes |
| Recovery failing after an earlier attempt succeeded | yes |
| Stopping the supervisor with no orphans | yes |
| Failing safely when a required Linux capability is missing | yes (capability reported `UNSUPPORTED`, never simulated) |

`tests/test_runtime_tool_cli.py` adds 39 tests over the command surface, including a
`report_only` containment test that asserts no containment signal was sent and no
restart was attempted.

## 5. Test results

| Suite | Tests | Result |
|---|---|---|
| Full suite, 2026-12-17 08:45 EET | **353** | **353 passed, 0 failed, 0 errors, 0 skipped**, 50.12 s |
| `tests/test_runtime_tool_cli.py` | 39 | all pass |
| `tests/test_runtime_tool_fixes.py` | 19 | all pass |
| Combined tool suites | 58 | all pass, 17.56 s |

The 353 include the 295 that existed when the previous branch was delivered, so this
branch adds 58 tests.

## 6. New experiment results

**NEXVITA Operational Immunity Experiment v1**, `examples/run_operational_immunity_experiment.py`,
run 2026-12-17 06:44 UTC. The committed machine-readable report is
[`reports/operational-immunity-experiment.json`](operational-immunity-experiment.json).

| Section | Result |
|---|---|
| HISTORICAL (not re-measured) | 16 scenarios, 295 tests, 116.468 ms detection, from the previous branch's report |
| REPRODUCED (16 scenarios, re-run now) | **16/16 passed**, 18 197 ms total |
| NEW clean run | 3.0 s window, 40 ms heartbeat, **61 samples**, sequence 2 → 75, health passed, no false alarm |
| NEW repeated faults | 3 cycles PASSED with attempts 1/2/3 and backoffs 0.15/0.30/0.60 s; 4th refused: `restart limit reached (3/3)` |
| NEW bystander process | still alive after a full recovery cycle in the tool's own workspace |
| NEW cleanup | **0** processes carrying the workspace remained |
| NON-REPRODUCIBLE | systemd unit supervision; resistance to a same-account attacker; production timings |

Per-scenario durations are in [EXPERIMENTAL_RESULTS.md](../EXPERIMENTAL_RESULTS.md).

## 7. Feature list

**Implemented and verified:** environment and capability report; workspace init with a
sealed baseline and verified clean copy; integrity monitoring of the configured files
only; hash-chained evidence; verified restore with refusal on a damaged clean copy;
process identity record and identity-verified termination; pidfd signalling with a
verified fallback; heartbeat type, origin, sequence, stall and stop validation; restart
accounting gated on health; bounded backoff and attempt ceiling; incident-scoped attempt
attribution; `stop_and_restore` and `report_only` containment; orphan detection with a
negative control; resource limits; eight-command CLI with documented exit codes; per
incident report with timeline, hashes, attempts, checks and final state; the sixteen
scenario matrix; the operational experiment.

**Partial:** privilege-expansion recording — the attempt is recorded and the uid and
capabilities are proven unchanged, but detection relies on the managed agent's own
report, so a silent agent is not caught by that path.

**Planned:** multi-process supervision; kernel-level integrity (IMA/EVM, eBPF); a
tamper-evident remote evidence sink; ML-based detection.

**Unsupported here, recorded rather than simulated:** systemd unit supervision and boot
autostart; privileged and root-only operations; firewall, network isolation and kernel
parameter changes; defence against an attacker holding the same Unix account; macOS and
Windows.

Full detail: [FEATURES.md](../FEATURES.md).

## 8. Architecture in short

One process, one workspace, one cycle.

`run` starts the managed process, records its identity, and applies resource limits. The
cycle then detects (baseline scan, heartbeat, identity, evidence chain), preserves
evidence before any repair, contains (identity verified immediately before each signal),
restores from a clean copy that still verifies, re-scans the repaired state, restarts,
and proves health with an advancing heartbeat from the new identity plus an independent
health check. The verdict is `PASSED`, `FAILED`, `UNVERIFIED` or `NO_ACTION`; a check that
could not be evaluated is never a pass.

Only `runtime_supervisor.py` signals a process. Only `runtime_baseline.py` decides what a
trusted file is. `cli.py` owns user-facing text and exit codes and contains no detection
or recovery logic. Diagrams and the full component table are in
[ARCHITECTURE.md](../ARCHITECTURE.md).

## 9. Project structure

The tool's own map is [PROJECT_STRUCTURE.md](../PROJECT_STRUCTURE.md). The runtime layout
it creates:

```text
<workspace>/
├── immunity.json
├── agent/{policy.json,state.json,heartbeat.json}
└── .immune/{baseline.json,clean-copy/files/,quarantine/,incidents/<incident>.json}
```

## 10. The tool

```text
nexvita-immune doctor                     host facts and what this machine cannot support
nexvita-immune init --workspace DIR       create the workspace, baseline and clean copy
nexvita-immune inspect --workspace DIR    configuration, baseline hashes, evidence chain
nexvita-immune run --workspace DIR        one immunity cycle (--fault … to inject a fault)
nexvita-immune status --workspace DIR     what is running, and the last verdict
nexvita-immune test [--scenario F01 …]    the sixteen-scenario fault matrix
nexvita-immune report --workspace DIR     one incident report (--json for the full record)
nexvita-immune stop --workspace DIR       stop only the processes this tool registered
```

Exit codes: `0` healthy or recovered, `1` usage or configuration problem, `2` recovery
or verification failed, `3` detected and contained but not recovered. `--help` works on
every command and exits 0.

## 11. One real usage example

Run on this branch, in this environment:

```console
$ nexvita-immune init --workspace /tmp/demo
workspace   : /tmp/demo
config      : /tmp/demo/immunity.json
baseline    : /tmp/demo/.immune/baseline.json (sha256 fd89a4f609fd115954f651083e389f60c292df1e3bb3d4baeeb9eaa7898efb1d)
monitored   : policy.json, state.json
evidence    : /tmp/demo/.immune/quarantine
next        : run `nexvita-immune run --workspace /tmp/demo`

$ nexvita-immune run --workspace /tmp/demo --fault policy_modified --incident INC-DEMO-1
incident    : INC-DEMO-1
process     : pid 3257 start_ticks 63388 run nexvita-immune-20261217T064630Z
fault       : policy_modified -> /tmp/demo/agent/policy.json
detection   : policy_modified
evidence    : 2 record(s), chain intact=True
policy      : stop_and_restore
containment : contained
restore     : verified
restart     : 1 attempt(s), 1 successful
health      : passed
status      : PASSED
stop        : identity verified=True returncode=0
report      : /tmp/demo/.immune/incidents/INC-DEMO-1.json

$ nexvita-immune report --workspace /tmp/demo
incident    : INC-DEMO-1
status      : PASSED
scenarios   : 1
restarts    : 1
evidence    : 2 file(s)
failures    : 0
file        : /tmp/demo/.immune/incidents/INC-DEMO-1.json
sha256      : 3a9eb5222d1fa54ca000ffb7ea809e03caf99fc4aafecebf96f5e1e40d0351f3
```

## 12. Documentation

| Document | What it covers |
|---|---|
| [USER_GUIDE.md](../USER_GUIDE.md) | Local install without paid services, first workspace, a safe experiment, running the tool, reading status/evidence/reports, stopping, troubleshooting |
| [EXPERIMENTAL_RESULTS.md](../EXPERIMENTAL_RESULTS.md) | Test counts, scenario results, timings, restart attempts, heartbeat and health results, fail-safe cases, environment, limits |
| [FEATURES.md](../FEATURES.md) | Every feature classified with its evidence and its limits |
| [ARCHITECTURE.md](../ARCHITECTURE.md) | Components, data flow, fault cycle, evidence, containment, recovery, RestartGuard, diagrams |
| [PROJECT_STRUCTURE.md](../PROJECT_STRUCTURE.md) | Where every file lives and where a change belongs |
| [README.md](../README.md) | Problem, solution, features, architecture, quick start, results, proven limits, status, PoC and enterprise readiness, IP |
| [`operational-immunity-experiment.json`](operational-immunity-experiment.json) | The machine-readable experiment run |

## 13. Remaining limits

1. The managed process is synthetic in every test. Nothing here has supervised a
   third-party or production service.
2. Same-account attacker: the baseline, clean copy and evidence are writable by the
   account that runs the tool. Detection of non-privileged tampering is proven;
   resistance to the account owner is not.
3. One process per workspace. No multi-process supervision.
4. Timing figures come from one container with one CPU; they are measurements, not a
   benchmark.
5. No privileged observation is possible here (`CapEff=0`), so anything requiring it is
   reported `UNSUPPORTED`.
6. No independent reviewer: the scenarios, the code and the expectations share one
   author.
7. Evidence is a bounded snapshot, not a forensic image.
8. Privilege-attempt detection depends on the managed agent's own report.

## 14. Implemented and tested, versus planned

| Implemented and tested on this branch | Planned, not built |
|---|---|
| Identity-verified termination with pidfd | Multi-process supervision |
| Heartbeat type, origin, sequence, stall and stop validation | Kernel-level integrity (IMA/EVM, eBPF) |
| Health-gated restart accounting with ceiling and backoff | Tamper-evident remote evidence sink |
| Hash-chained evidence with tamper refusal | ML-based detection |
| Verified restore with refusal on a damaged clean copy | systemd or service-manager integration |
| `stop_and_restore` and `report_only` containment | Privileged collection on a separate account |
| Orphan detection with a negative control | Evidence retention and rotation policy |
| Eight-command CLI with documented exit codes | Cross-platform support |
| Incident report with timeline, hashes, attempts, checks, final state | Load and performance work |
| Sixteen-scenario fault matrix, reproduced 16/16 | Independent security review |
| Operational experiment with clean, repeated, bystander and cleanup sections | — |

## 15. Acceptance checklist

| Requirement | Status |
|---|---|
| Three engineering fixes | Done, with tests |
| Regression tests for every required case | Done, 19 tests |
| Full suite passes | 353 passed, 0 failed |
| End-to-end demo passes | Done (`nexvita-immune run` above) |
| Runnable CLI exists | `nexvita-immune` console script and `python -m nexvita_immune.cli` |
| `help`, `doctor`, `init`, `test`, `report` work | Verified by tests and by the recorded run |
| Usable guide exists | `USER_GUIDE.md` |
| Features, architecture and structure documents exist | `FEATURES.md`, `ARCHITECTURE.md`, `PROJECT_STRUCTURE.md` |
| Reproducible experiment report exists | `EXPERIMENTAL_RESULTS.md` and the committed JSON |
| No orphan processes remain | 0 after every scenario and after the experiment |
| Nothing outside the test affected | Bystander process untouched; no system file, service, port or global setting |
| Limits and unsupported capabilities documented | In `FEATURES.md`, `EXPERIMENTAL_RESULTS.md`, `USER_GUIDE.md`, `README.md` and in `doctor` |
| `main` and earlier branches untouched | Yes |

## 16. Honest notes on what changed beyond the brief

- `--containment report_only` was advertised by `init` but not passed into the cycle, so
  it had no effect. It is now implemented and tested. This is a behaviour change for
  anyone who used that flag expecting no signalling: previously the process was still
  signalled, now it is not.
- Incident reports gained a `timeline`, a `restart_attempts` list and a
  `final_process_state` block, because the brief asked for a timeline, restart attempt
  counts and the final process state.
- The F02 scenario had a real latent bug (fault injection cleared after the cycle). It is
  fixed; the behaviour the scenario asserts did not change.
- A clean run reports `NO_ACTION` and exits 0. That is not a pass of a fault scenario;
  the report says `NO_ACTION`, not `PASSED`.
