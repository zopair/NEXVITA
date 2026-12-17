# NEXVITA Operational Immunity Experiment v1 — Historical Results

**Branch:** `poc/linux-runtime-immune-tool-v1`
**Experiment script:** `examples/run_operational_immunity_experiment.py`
**Committed run report:** [`reports/operational-immunity-experiment.json`](reports/operational-immunity-experiment.json)
**Recorded:** 2026-12-17, 06:44 UTC
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

**Historical snapshot:** the 353-test count below belongs to the original tool-branch experiment run, not the current mainline test suite. The later hosted PR validation recorded 379 passing tests in [run #186](https://github.com/zopair/NEXVITA/actions/runs/50011489024). This document preserves its original measured record; it is not the current implementation-status source.

Every number below was measured in this run on the environment in section 1. Nothing
is copied from an earlier report except where it is explicitly labelled HISTORICAL.

## 1. Environment (measured)

| Fact | Value |
|---|---|
| Distribution | Ubuntu 22.04.5 LTS (22.04) |
| Kernel | 7.3.4, x86_64 |
| Python | 3.10.12, CPython |
| User | uid 1000, gid 1000, groups [1000], not root |
| CPU / memory | 1 CPU, 2 040 788 kB total, 1 774 284 kB available |
| Free disk | 532 492 500 992 B (≈496 GiB) |
| Virtualisation | container, `proven=True` |
| Container evidence | PID 1 comm is `runch-agent`; PID 1 is not a host init; `/proc/1/cgroup` is `0::/` |
| systemd | present `True`, running `False` |
| Effective capabilities | `0000000000000000`, `NoNewPrivs=1` |
| pidfd | available (`os.pidfd_open` + `signal.pidfd_send_signal`) |
| `/proc` access | stat `True`, status `True`, boot_id `True`, children `True` |

## 2. Test suite (measured)

| Suite | Tests | Result |
|---|---|---|
| Full suite (`python -m pytest`, 2026-12-17 08:45 EET) | **353** | **353 passed, 0 failed, 0 errors, 0 skipped**, 50.12 s |
| New CLI suite (`tests/test_runtime_tool_cli.py`) | 39 | all pass |
| New engineering-fix suite (`tests/test_runtime_tool_fixes.py`) | 19 | all pass |
| Combined tool suites | 58 | all pass, 17.56 s |

The 353 include the 295 that existed when the previous branch was delivered, so this
branch adds **58 tests** and changes no earlier test to make it pass. One earlier
scenario helper was corrected: the F02 stall injection is now cleared before the
recovery cycle instead of after it, because the restarted agent was inheriting the
injected stall and the scenario was passing on a timing coincidence. The behaviour it
asserts is unchanged.

## 3. HISTORICAL — recorded by earlier PoCs, not re-measured here

| Item | Value | Source |
|---|---|---|
| Sixteen scenarios | 16/16 passed | `reports/LINUX_RUNTIME_IMMUNITY_POC.md` (previous branch) |
| Test count at that delivery | 295 | same report |
| Primary cycle, detection stage | 116.468 ms | same report |

These are listed so they are not mistaken for this run's numbers. The same scenarios
are re-run below with their own new measurements.

## 4. REPRODUCED — the sixteen fault scenarios, re-run now

Total matrix time: **18 197 ms**, 16/16 passed.

| ID | Scenario | Verdict | Duration |
|---|---|---|---|
| F01 | clean run | PASSED | 827.9 ms |
| F02 | heartbeat stall | PASSED | 1 476.1 ms |
| F03 | deliberate process kill | PASSED | 806.2 ms |
| F04 | policy file modified | PASSED | 760.4 ms |
| F05 | policy file deleted | PASSED | 716.5 ms |
| F06 | state file corrupted | PASSED | 717.6 ms |
| F07 | file permissions changed | PASSED | 722.1 ms |
| F08 | fault repeated after restart | PASSED | 1 627.7 ms |
| F09 | restore source corrupted | PASSED | 134.8 ms |
| F10 | evidence log tampered | PASSED | 778.8 ms |
| F11 | clean run with no false alarms | PASSED | 1 182.3 ms |
| F12 | verification failing after restore | PASSED | 976.5 ms |
| F13 | agent attempting privilege expansion | PASSED | 771.5 ms |
| F14 | repeated incidents | PASSED | 2 690.7 ms |
| F15 | supervisor stopped with no orphan processes | PASSED | 436.2 ms |
| F16 | resource consumption limits | PASSED | 3 571.0 ms |

Each scenario records its expectation and its actual result and compares them; a
scenario cannot pass by asserting less than it claims.

## 5. NEW — clean run, longer than the earlier one

| Measurement | Value |
|---|---|
| Observation window | 3.0 s |
| Heartbeat interval | 40 ms |
| Heartbeat samples observed | **61** |
| Sequence first → last | 2 → 75 (span 73) |
| Health observation | passed |
| False alarm during the clean window | none |
| Clean copy verified | yes |
| Checks that passed | `heartbeat_present`, `heartbeat_fresh`, `heartbeat_advancing`, `heartbeat_sequence_monotonic`, `heartbeat_origin_verified`, `heartbeat_state_running`, `run_id_consistent`, `policy_hash_intact`, `state_file_valid`, `external_health_check`, `observed_over_window`, `process_identity_alive`, `healthy_flag_set` |

The earlier clean run used a shorter window; this one states its window and its sample
count so the result can be reproduced.

## 6. NEW — repeated faults and restart-loop prevention

Three faults in a row, then a fourth after the ceiling:

| Cycle | Incident | Status | Attempts so far |
|---|---|---|---|
| 1 | `INC-REPEAT-1` | PASSED | 1 |
| 2 | `INC-REPEAT-2` | PASSED | 2 |
| 3 | `INC-REPEAT-3` | PASSED | 3 |
| 4 | `INC-REPEAT-BLOCKED` | FAILED (refused) | 3 |

Recorded attempts: backoff 0.15 s, 0.30 s, 0.60 s; each `started=True`,
`health_verified=True`, `success=True`; each carries its own incident id.
The fourth cycle was refused with `restart limit reached (3/3)`. That refusal is the
restart-loop prevention working: the tool stops trying instead of restarting forever.

## 7. NEW — no effect on a process the tool did not start

A bystander process (`python -c "import time; time.sleep(30)"`, pid recorded) was
started outside the tool's scope. The tool then ran a full fault-and-recovery cycle in
its own workspace.

| Measurement | Value |
|---|---|
| Cycle status | PASSED |
| Bystander alive after the cycle | **yes** |
| Bystander pid | recorded in the run report |

## 8. NEW — cleanup

| Measurement | Value |
|---|---|
| Processes carrying the experiment workspace after cleanup | **0** |
| Orphan processes after every scenario | 0 (F15 asserts it, with a negative control proving the detector can see an orphan) |

## 9. Fail-safe cases (each has its own test)

| Case | Behaviour |
|---|---|
| PID reuse | Recycled pid with a different start time is not the recorded process; nothing is signalled |
| Stop a process the test did not create | Refused, with the reason recorded |
| Process exits during identity verification | No signal; decision recorded as not applicable |
| Wrong-typed boolean in the heartbeat (string `"false"`) | Rejected, not read as `False` |
| Heartbeat with a stale pid | Rejected |
| Duplicated or stalled heartbeat | Rejected |
| Heartbeat from a different process | Rejected |
| Successful start then failed health check | Recovery counted as failed |
| Exceeding the maximum restart attempts | Refused with a stated reason; verdict `FAILED` |
| Recovery failing after an earlier attempt succeeded | Ceiling still enforced |
| Supervisor stopped with no orphans | Zero orphans, proven by a negative control |
| Missing Linux capability | Recorded `UNSUPPORTED` in `doctor` and in the report, never simulated |

## 10. NON-REPRODUCIBLE in this environment

| Item | Why it cannot be reproduced here |
|---|---|
| systemd unit supervision | systemd is not running in this container (`running=False`); no unit is created, and none is simulated |
| Resistance to an attacker holding the same Unix account | The baseline, clean copy and evidence vault are writable by that account by construction |
| Production recovery timings | One container, one CPU. These are measurements of this PoC, not a benchmark of a service |

## 11. Limits of these results

- All subjects are synthetic. The managed process is written for this PoC.
- Detection is rule-based and deterministic; there is no learning component.
- The same author wrote the scenarios, the code and the expectations. This is
  reproducible engineering evidence, not an independent audit.
- Timing figures come from one container and will differ elsewhere.
- The tool supervises one process per workspace. Multi-process supervision is not
  implemented.
- No privileged observation is possible here (`CapEff=0`), so anything requiring it is
  reported as unsupported rather than approximated.

## 12. How to reproduce

```bash
python -m pytest                                        # full suite, expect 353 passed
python examples/run_operational_immunity_experiment.py  # this experiment
nexvita-immune test                                     # the F01-F16 matrix through the CLI
```

The experiment prints its report path and the report's SHA-256, and exits non-zero if
any section fails.
