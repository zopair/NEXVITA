# Statistical Reconciliation

**Branch:** `research/linux-host-independent-validation-v1`
**Commit the reconciliation ran on:** `4259ee5426421c6ea17a97a4430d052d30b6c4df`
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This is a **derived document**. Every number below was recomputed from the raw evidence
inside `research/evidence/portable-runtime-validation-2026-12-17.tar.gz`. No number was
read out of a Markdown report, and no raw evidence file was modified.

| Check | Value |
|---|---|
| Archive SHA-256 before extraction | `37930d5f36a70c80954b7f98e78cbe97e21e536ee2d4143798bedf1d663713f6` |
| Archive SHA-256 after all work | `37930d5f36a70c80954b7f98e78cbe97e21e536ee2d4143798bedf1d663713f6` |
| Original files changed | **no** (identical digest) |
| Machine-readable companion | [`research/evidence/statistical-reconciliation-2026-12-17.json`](research/evidence/statistical-reconciliation-2026-12-17.json) |

## 1. Definitions used here

- **Trial**: one independent run of one scenario, with its own workspace, its own child
  process and its own Run ID.
- **Incident**: one immunity cycle with its own Incident ID. A trial can contain more
  than one incident: H12 injects three faults per trial and H18 runs three incidents per
  trial.

These are different units, and the earlier documents used them interchangeably. That is
the defect this reconciliation corrects.

## 2. Counts, recomputed from the evidence

| Quantity | Value | Source |
|---|---|---|
| Total trials | **475** | unique `trial_start` event trial ids |
| Trials per scenario | H01–H16: 25 each, H17–H21: 15 each | same |
| Clean trials (H01, H17) | **40** | scenario ids |
| Cleanup trials (H16) | **25** | scenario ids |
| Capability-refusal trials (H19) | **15** | scenario ids |
| **Fault trials** | **395** | 475 − 40 − 25 − 15 |
| Clean incidents | 40 | one per clean trial |
| **Fault incidents** | **475** | incident ids under fault trials |
| Total incidents | 515 | all unique incident ids |
| Detected incidents | 475 | `detect` events with `alarm: true` |
| Undetected incidents | **0** | same |
| False alarms on clean trials | **0** | clean incidents with an alarm |
| Duplicate incident ids | **0** | 515 ids, 515 unique |
| Incidents per trial | 0 → 40 trials, 1 → 395 trials, 3 → 40 trials | `verdict` events grouped by trial |
| H12 incidents per trial | 3 in all 25 trials | same |
| H18 incidents per trial | 3 in all 15 trials | same |

H01 and H17 produced no alarm at all (40 incidents, 0 alarms), and H16 and H19 produced
no incident records because neither runs a detection cycle. Neither is counted as a
fault trial above.

## 3. The 395 / 425 hypothesis

| Part of the hypothesis | Predicted | Actual | Held? |
|---|---|---|---|
| Fault trials = 475 − 40 − 25 − 15 | 395 | 395 | **yes** |
| Fault incidents = 395 + 15 × 2 | 425 | **475** | **no** |

The hypothesis counted H18's extra two incidents per trial but not H12's. H12 injects
three faults in each of its 25 trials to reach the restart ceiling, so it contributes 75
incidents for 25 trials, 50 more than a single-incident trial. 395 + 50 (H12) + 30 (H18)
= **475** fault incidents.

Consequence: the published sentence "detection rate on fault trials 425/425" mixed the
two units. The correct statements are **395 fault trials** and **475 fault incidents**,
with 475 of 475 fault incidents detected.

## 4. Detection latency, recomputed twice

### 4.1 Trial-level (independent samples)

Definition: the detection time of the **first** fault incident in each fault trial. One
value per trial, so the samples are independent. H01 and H17 are excluded as clean, and
H16 and H19 are excluded because they do not measure detection.

| n eligible | n with a value | missing |
|---|---|---|
| 395 | **395** | 0 |

| Statistic | Value |
|---|---|
| mean | **0.648 ms** |
| 95% CI (normal approximation) | **0.633 – 0.662 ms** |
| median | 0.615 ms |
| min | 0.481 ms |
| max | 1.692 ms |
| sample standard deviation | 0.147 ms |

### 4.2 Incident-level (clustered)

Definition: every fault incident's own detection time, taken from that incident's
`detect` event. All three incidents of every H12 and H18 trial are included, not only
the last one.

| n eligible | n with a value | missing |
|---|---|---|
| 475 | **475** | 0 |

| Statistic | Value |
|---|---|
| mean | **0.676 ms** |
| 95% CI, normal approximation | 0.660 – 0.693 ms |
| 95% CI, **cluster bootstrap over Trial IDs** (10 000 resamples, seed 20261217) | **0.660 – 0.692 ms** |
| median | 0.634 ms |
| min | 0.481 ms |
| max | 2.091 ms |
| sample standard deviation | 0.181 ms |

Incidents inside one trial are not independent, so the cluster bootstrap is the interval
to quote at incident level; the normal-approximation interval is shown only for
comparison. Missing values were never treated as zero: had a detection time been absent,
the incident would have been counted as MISSING and reported as such. None were missing.

### 4.3 The previously published figure

| Published | Value |
|---|---|
| mean | 0.813 ms |
| 95% CI | 0.783 – 0.844 ms |
| median | 0.771 ms |
| range | 0.625 – 1.832 ms |
| stdev | 0.175 ms |
| n | 425 |

**It does not reproduce.** Recomputed from the raw records:

| Comparison | Result |
|---|---|
| Mean matches either set? | no (0.648 trial-level, 0.676 incident-level) |
| Interval matches either set? | no |
| n matches either set? | no (395 or 475) |

Cause: the figure was taken from the `metrics.json` of the **first bundle only**
(scenarios H01–H06, 125 fault trials), and then labelled as the whole campaign with
n = 425. The label was wrong twice: the sample was one bundle, and 425 was neither the
trial count nor the incident count.

**Corrected statement to use everywhere:** detection latency over the whole campaign is
**0.648 ms mean at trial level (n = 395, 95% CI 0.633–0.662, median 0.615, range
0.481–1.692, stdev 0.147)** and **0.676 ms mean at incident level (n = 475, cluster
bootstrap 95% CI 0.660–0.692, median 0.634, range 0.481–2.091, stdev 0.181)**.

## 5. Other published numbers checked

| Published | Recomputed | Verdict |
|---|---|---|
| 475 trials | 475 | correct |
| 25 trials for H01–H16, 15 for H17–H21 | same | correct |
| 0 false alarms on 40 clean trials | 0 of 40 | correct |
| 4 bundles verified 21/21 | 4 of 4, 21/21 each | correct |
| 0 orphans | cleanup records report 0; no trial left a marked process | correct |
| "detection rate 425/425 on fault trials" | 475/475 fault incidents, 395 fault trials | **corrected** (unit error) |
| "mean 0.813 ms … n=425" | see section 4.3 | **corrected** |

## 6. Method and reproducibility

The recomputation is a script over the extracted bundles: it reads `raw-events.jsonl` for
trial and incident ids and for each `detect` event's measured duration, and
`incident-records.json`, `metrics.json`, `evidence-manifest.json` and
`verification-report.json` for cross-checks. The cluster bootstrap is seeded (20261217)
and resamples trials, not incidents.

```bash
mkdir -p /tmp/recon && tar -xzf research/evidence/portable-runtime-validation-2026-12-17.tar.gz -C /tmp/recon
python -m pytest tests/test_statistical_reconciliation.py -q
```

The tests recompute the counts and the statistics from the archive and assert that the
Markdown and JSON agree with the evidence, so a future edit that drifts from the data
fails a test instead of passing silently.

## 7. Remaining statistical limits

1. **Not independent at incident level.** 80 of the 475 fault incidents come from
   multi-incident trials. The cluster bootstrap handles this; the descriptive statistics
   do not.
2. **Short observation windows.** Detection is measured inside an 80 ms window on one
   shared CPU. It is a measurement of this PoC, not a benchmark.
3. **Detection time is in-process.** It excludes end-to-end cost such as scheduling the
   supervising process.
4. **No host data.** Nothing here is a host result, and no host number exists to
   reconcile.
5. **Author-authored expectations.** The expectations were written by the same author as
   the code; the verifier checks consistency, not the reasonableness of an expectation.
6. **One environment.** All statistics describe one container on one machine.

## 8. Status

| Item | Status |
|---|---|
| Bundle integrity re-verified | done (identical SHA-256 before and after) |
| Trials and incidents recomputed | done (395 trials, 475 incidents) |
| Detection statistics recomputed | done, at both levels |
| Published 0.813 ms reproduced | **no**, corrected with the cause recorded |
| Documents corrected | `SCIENTIFIC_VALIDATION.md`, `PORTABLE_RUNTIME_VALIDATION.md`, `research/evidence/README.md`, `RESEARCH_CHANGELOG.md` |
| Raw evidence modified | **no** |
| Host results | **NOT EXECUTED** (unchanged) |
| Unresolved items | none: every published number is either reproduced or corrected above |
