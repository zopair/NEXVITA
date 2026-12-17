# Scientific Validation

**Experiment:** NEXVITA Linux Host Operational Immunity Experiment v1
**Branch:** `research/linux-host-independent-validation-v1`
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

## 1. Research question

Can a local, unprivileged process supervisor detect that a process it owns has been
damaged, preserve evidence before repairing anything, restore a verified copy, restart
the process, and prove that the restarted process is genuinely healthy — without
affecting any process it does not own, and with evidence an independent reader can
verify after the run?

A second question follows from the environment: which parts of that claim can be
tested without a real Linux host, and which cannot?

## 2. Hypotheses

| # | Hypothesis | Falsified if |
|---|---|---|
| H-A | A supervised process's damage is detected on every fault type within the observation window | any trial reports no alarm on an injected fault |
| H-B | Evidence is written before repair and its chain detects later tampering | a tampered log is accepted, or evidence appears only after the repair |
| H-C | A restart is counted as recovery only when every post-restart health check passes | a trial reports success after a failed health check |
| H-D | The tool never signals a process it did not create and record | a bystander process is stopped, or an unregistered pid is signalled |
| H-E | Recovery leaves no orphan process | any trial leaves a process carrying the workspace marker |
| H-F | An independent verifier confirms valid bundles and rejects corrupted ones | a corrupted bundle verifies, or a valid bundle fails |
| H-G | The properties above hold on a real Linux host | cannot be tested here: the host campaign is NOT EXECUTED |

## 3. Method

- **Design:** within-subject, repeated trials. Each trial creates its own workspace,
  starts its own child process, injects one fault inside that workspace, and runs one
  full immunity cycle. Trials are independent: a new workspace, a new run id, a new
  process.
- **Independent variable:** the fault type (or none, for clean trials).
- **Dependent variables:** detection outcome and latency, recovery latency, restart
  attempts, heartbeat continuity, post-restart health verification, cleanup integrity,
  evidence integrity, report/evidence consistency.
- **Controls:** clean trials (H01, H17) measure false alarms; a bystander process
  (H15) measures scope; a corrupted clean copy (H13) and a tampered evidence log (H14)
  measure refusal; a stalled agent (H11) measures false success.
- **Blinding:** none. The author wrote the scenarios, the code and the expectations.
  This is a stated limitation, not a neutral property.
- **Environment:** one container, one CPU, unprivileged, kernel 7.3.4, Python 3.10.12.
  Classification LINUX_CONTAINER, high confidence.

## 4. Results

475 trials across 21 scenarios; 475 met their recorded expectation; 0 failures; 0
orphans; 0 false alarms on the 40 clean trials (H01 and H17).

| Measure | Result |
|---|---|
| Detection rate | **475 of 475 fault incidents** detected across **395 fault trials** (0 undetected) |
| Detection latency, trial level | mean **0.648 ms**, 95% CI 0.633–0.662, median 0.615 ms, range 0.481–1.692 ms, stdev 0.147 ms (n=395) |
| Detection latency, incident level | mean **0.676 ms**, cluster-bootstrap 95% CI 0.660–0.692, median 0.634 ms, range 0.481–2.091 ms, stdev 0.181 ms (n=475) |
| Recovery latency | ~360–400 ms per single-restart cycle; H18 (three incidents) 847 ms mean; H12 (ceiling reached) 50 ms because recovery is refused |
| Recovery success rate | 100% where recovery was expected; 0 false successes in H11 (25/25 correctly counted as failed recovery) |
| Restart attempts | 1 per single fault; 2 then refusal in H12; 3 in H18 |
| Heartbeat continuity | advancing after every verified restart (H10 25/25) |
| Cleanup integrity | 0 orphan processes in 475 trials |
| Evidence integrity | 4/4 bundles verified, 21/21 checks each |
| CPU/memory overhead | supervisor CPU per cycle recorded in H21; agent peak RSS recorded per trial |

Per-scenario detail, including the exact `n` for each scenario, is in
[PORTABLE_RUNTIME_VALIDATION.md](PORTABLE_RUNTIME_VALIDATION.md). The counts and the
latency statistics above were recomputed from the raw evidence and replace an earlier
figure that mixed trials with incidents; see
[reports/STATISTICAL_RECONCILIATION.md](reports/STATISTICAL_RECONCILIATION.md).

### Why the trial counts differ

H01–H16 ran 25 trials, H17–H21 ran 15. Thirty was the target. The measured cost is
0.5–0.9 s per trial on a single shared CPU and a single execution call is capped near
115 s, so 630 trials cannot be completed inside one run alongside verification and
delivery. The counts reported are the ones actually executed; nothing was padded.

## 5. Threats to validity

| Threat | Effect | Mitigation |
|---|---|---|
| Author wrote code, scenarios and expectations | expectations may encode the implementation's behaviour | expectations are recorded before the run and compared mechanically; an independent verifier checks report/evidence consistency; the author bias remains |
| Synthetic subject | the managed process is written for this PoC | stated everywhere; no claim about third-party services |
| Container only | no host properties tested | host campaign marked NOT EXECUTED with requirements |
| Single shared CPU | latency is indicative, not representative | CIs and ranges reported; no cross-environment comparison |
| Short observation windows (80 ms) | favours fast detection; long-run stability not covered | H21 measures cycle cost; long-duration stability is listed as untested |
| No privileged observation | cannot test other users' processes | recorded as UNSUPPORTED, tested only as fail-closed behaviour |

## 6. Conclusions

1. On this environment, the tool does what it claims for the properties in H-A to H-F,
   with no failures across 475 trials.
2. The strongest evidence is not the pass rate but the refusals: a corrupted restore
   source, a tampered evidence log, an unregistered process and a restart ceiling all
   produce a recorded refusal rather than a plausible success.
3. The independent verifier is a real check: it accepts valid bundles and rejects six
   distinct corruption classes, which is what makes the pass rate meaningful.
4. Nothing here establishes a host-level property. The host campaign is NOT EXECUTED,
   and the mapping in [CONTAINER_VS_HOST.md](CONTAINER_VS_HOST.md) says which host
   properties have no portable substitute at all.
