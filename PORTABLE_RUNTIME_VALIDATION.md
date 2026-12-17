# Portable Runtime Validation

**Branch:** `research/linux-host-independent-validation-v1`
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This document reports what was actually executed. The host validation could not run
(see [LINUX_HOST_RESULTS.md](LINUX_HOST_RESULTS.md)); this suite runs the same
properties on the environment that is available, with no claim to be a host test.

## 1. Real environment (measured, not assumed)

Classification: **LINUX_CONTAINER**, confidence **high**, 5 container indicators,
0 host indicators. The evidence is in every bundle's `environment.json`.

| Indicator | Observed | Points to |
|---|---|---|
| PID 1 identity | `runch-agent` | container |
| PID 1 cgroup | `0::/` | container |
| `/run/systemd/system` | absent | container |
| `systemctl is-system-running` | `offline` | container |
| Kernel build string | contains `runch@modal.com` | container |
| Root mount | `ext4 /dev/root`, no overlay | neutral |
| `/proc/self/status NSpid` | single namespace | neutral |
| `CapEff` | `0000000000000000` | neutral (no privileged observation possible) |

Kernel 7.3.4 x86_64, Ubuntu 22.04.5, Python 3.10.12, uid 1000, 1 CPU, no root.
The classification rule is written in `src/nexvita_immune/host_evidence.py`: a host
verdict needs at least two positive host indicators **and** zero container indicators.

## 2. What the suite does

`experiments/linux-host/run_experiment.py` runs scenarios H01–H21 as repeated trials.
Each trial starts a real child process it owns, records its identity, builds a
baseline, injects a real fault inside its own workspace, runs the real immunity
cycle, and writes raw events into a hash chain. Nothing outside the workspace is
signalled, and every process the trial starts is stopped before it ends.

## 3. Executed scenarios and results

475 trials, 21 scenarios, 475 met their recorded expectation (100%), 0 failures,
0 orphan processes after any trial, 0 false alarms on 40 clean trials. The 475 trials hold
**515 incidents** (395 fault trials, 475 fault incidents, 40 clean incidents); the two
units are counted separately in
[reports/STATISTICAL_RECONCILIATION.md](reports/STATISTICAL_RECONCILIATION.md).

| ID | Scenario | Trials | Met | Detection ms (mean / median / min–max) | Recovery ms (mean) | Restarts (mean) |
|---|---|---|---|---|---|---|
| H01 | start and monitor a test process | 25 | 25 | 0.733 / 0.692 / 0.639–1.488 | 147.2 | 0 |
| H02 | detect unexpected exit | 25 | 25 | 0.858 / 0.830 / 0.732–1.241 | 362.2 | 1 |
| H03 | detect a heartbeat stall | 25 | 25 | 0.932 / 0.909 / 0.771–1.430 | 394.9 | 1 |
| H04 | detect policy modification | 25 | 25 | 0.751 / 0.703 / 0.625–1.832 | 398.6 | 1 |
| H05 | detect deletion of a monitored file | 25 | 25 | 0.720 / 0.710 / 0.637–1.004 | 399.3 | 1 |
| H06 | detect state corruption | 25 | 25 | 0.805 / 0.756 / 0.678–1.365 | 398.8 | 1 |
| H07 | restore a trusted copy | 25 | 25 | 0.683 / 0.681 / 0.564–1.044 | 398.7 | 1 |
| H08 | restart the process | 25 | 25 | 0.713 / 0.707 / 0.573–0.949 | 395.7 | 1 |
| H09 | verify the new PID and identity | 25 | 25 | 0.719 / 0.690 / 0.632–0.978 | 396.8 | 1 |
| H10 | verify heartbeat advance after recovery | 25 | 25 | 0.709 / 0.712 / 0.595–0.839 | 399.7 | 1 |
| H11 | failed health check after restart | 25 | 25 | 0.766 / 0.672 / 0.584–1.619 | 395.6 | 1 (none counted successful) |
| H12 | prevent restart loops | 25 | 25 | 1.026 / 0.899 / 0.811–1.752 | 50.4 | 2, then refused |
| H13 | refuse an unsound restore source | 25 | 25 | 0.730 / 0.711 / 0.636–0.865 | 44.7 | 0 (refused) |
| H14 | detect evidence log tampering | 25 | 25 | 0.866 / 0.781 / 0.656–1.801 | 47.4 | 1 |
| H15 | protect a process outside the test scope | 25 | 25 | 0.762 / 0.694 / 0.651–1.217 | 396.6 | 1 |
| H16 | stop and clean up | 25 | 25 | not applicable | not applicable | 0 |
| H17 | clean run with no false alarms | 15 | 15 | 0.622 / 0.602 / 0.537–0.764 | 147.1 | 0 |
| H18 | repeated incidents | 15 | 15 | 0.984 / 0.836 / 0.747–2.225 | 847.4 | 3 |
| H19 | capability failure, fail closed | 15 | 15 | not applicable | not applicable | 0 |
| H20 | resource consumption limits | 15 | 15 | 0.741 / 0.684 / 0.632–1.270 | 360.2 | 1 |
| H21 | load, latency and stability | 15 | 15 | 0.666 / 0.623 / 0.570–1.265 | 391.2 | 1 |

Detection over the whole campaign, recomputed from the raw evidence: at **trial level**
395 fault trials, mean **0.648 ms**, 95% CI 0.633–0.662, median 0.615 ms, range
0.481–1.692 ms, stdev 0.147 ms; at **incident level** 475 fault incidents, mean
**0.676 ms**, cluster-bootstrap 95% CI 0.660–0.692, median 0.634 ms, range
0.481–2.091 ms, stdev 0.181 ms. Recovery is dominated by the observation window and the
restart, not by detection. Trials and incidents are different units: H12 and H18 each run
three incidents per trial. See
[reports/STATISTICAL_RECONCILIATION.md](reports/STATISTICAL_RECONCILIATION.md).

### Trial counts, and why they are not all 30

H01–H16 ran **25** trials and H17–H21 ran **15**. The target was 30. Measured cost is
0.5–0.9 s per trial on this single shared CPU, and a single execution call is capped
at about 115 seconds, so a 30-trial campaign for 21 scenarios (630 trials) needs
several sequential calls inside a 35-minute run that must also cover verification,
documentation and delivery. Rather than invent numbers or drop scenarios, the counts
above are the ones that were really executed, and every per-scenario statistic is
reported with its own `n`. Rates are quoted with Wilson 95% intervals; a 25/25 result
has a lower bound of 0.867, not 1.0.

## 4. Expected refusals (a refusal is the passing result)

| Scenario | What was refused | How it is proven |
|---|---|---|
| H13 | restore from a corrupted clean copy | `restore_verified` is `false`, status `FAILED`, no restart attempted |
| H14 | trusting a tampered evidence log | `evidence_log_tampered` detected, chain broken, restart blocked |
| H19 | signalling a process the tool did not create, and pretending a missing privilege exists | the capability list records `privileged observation` as unavailable; the registered-process path returns no kills and the bystander survives |
| H12 | restarting past the ceiling | attempt 3 refused with `restart limit reached (2/2)` |

## 5. Evidence

Four verified bundles are committed under `research/evidence/`:

| Bundle | Trials | Scenarios | Verifier |
|---|---|---|---|
| `20261217T074049Z-0ece6d1d` | 150 | H01–H06 | verified, 21/21 checks |
| `20261217T074211Z-62ff0f5e` | 125 | H07–H11 | verified, 21/21 checks |
| `20261217T074315Z-1c518570` | 125 | H12–H16 | verified, 21/21 checks |
| `20261217T074600Z-c4b568c9` | 75 | H17–H21 | verified, 21/21 checks |

Each bundle holds `environment.json`, `experiment-config.json`, `raw-events.jsonl`,
`process-identities.json`, `incident-records.json`, `heartbeat-records.json`,
`recovery-records.json`, `metrics.json`, `evidence-manifest.json` and
`verification-report.json`. Format and reproduction: [EVIDENCE_AND_REPRODUCIBILITY.md](EVIDENCE_AND_REPRODUCIBILITY.md).

## 6. What this proves, and what it does not

**Proven on this environment:** the tool detects a stopped process, a stalled
heartbeat, a modified, deleted or corrupted monitored file, and a tampered evidence
log; it writes evidence before repair; it restores byte-identical content from a
verified clean copy; it refuses an unsound restore source; it restarts and proves a
new process identity and an advancing heartbeat; it counts a started-but-unhealthy
restart as a failure; it enforces a restart ceiling; it leaves no orphan; it does not
touch a bystander process; and its reports are internally consistent enough for an
independent verifier to confirm them, and inconsistent enough to be caught when
corrupted.

**Not proven here:** any host-level property (systemd integration, kernel-level
protection, host-wide process control, observation of other users' processes), and
protection against an attacker holding the same Unix account. Those are not
weakened versions of what was tested; they are different properties that need the
environment listed in [LINUX_HOST_RESULTS.md](LINUX_HOST_RESULTS.md).
