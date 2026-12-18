# Generation 1 Critical Repair — H20, H18, and Heartbeat Evidence

**Status:** Targeted CI unit tests passed on implementation commit 8dc467f8. This verifies the implemented regression fixes at the test level only. No new H01-H21 campaign or full end-to-end verification of the updated trial-verdict package has been executed.  
**Base:** `main` at the PR base SHA.  
**Scope:** Generation 1 Linux process-level immunity path only.  
**Protected:** `main`, all previously committed Generation 1 evidence and campaign artifacts, and the entire `zopair/AEGIS` repository.

## 1. H20 — detection-to-health-observation gap

### Confirmed code path

The cycle first calls `detect_runtime_faults()`. When that initial sample is clean, it then calls `observe_health()`. Before this repair, a failed health observation returned `FAILED` directly from the clean path. It did not enter the common incident path, so a process that died after the initial sample could have no evidence capture, containment, restore-stage record, state verification, or restart attempt.

### Repair

When the initial sample is clean but the observation window reports either:

- `process_identity_alive == false`, or
- `healthy_flag_set == false`,

the cycle now adds explicit fault findings to the detection record and continues through the existing recovery path. The normal evidence-chain, containment, restore-source, post-restore integrity, restart, and functional health checks remain mandatory. A failed post-restart health check still produces `FAILED`.

The regression test kills the managed child after the initial detection and immediately before the health observer. It checks that the resulting incident has all eight required events: detect, evidence, contain, restore, verify_state, restart, health, verdict.

## 2. H18 — incident/trial attribution

### Confirmed reporting defect

The experiment builder derived one incident record per incident ID, but copied the parent trial's `final_result` into every incident record. For a repeated-incident trial with statuses `PASSED, PASSED, FAILED`, the first two incident rows therefore appeared to carry the third incident's trial-level failure.

The health-pass field was also taken from the parent trial record instead of the corresponding health event, which could copy the final incident's health outcome into earlier incidents.

### Repair

New bundles now use distinct fields:

- `incident_status`: the status from that incident's own verdict event.
- `trial_final_result`: the final result of the parent scenario trial.

Each trial also writes a hash-chained `trial_verdict` event. The incident's health result, heartbeat samples, restart attempts, and timings are sourced from its own events rather than reused from the parent trial. The independent verifier cross-checks incident status against the incident verdict event, trial result against the trial-verdict event, and consistency of the parent result across all incidents belonging to one trial.

A successful incident inside a failed parent trial is valid and expected in H18; the verifier accepts that distinction. It rejects a disagreement between either recorded result and its corresponding event. Historical bundles using the older `status` / `final_result` keys remain readable through compatibility fallbacks; old evidence is not rewritten.

## 3. H02 / H03 / H08 / H18 — heartbeat advancement

### Code-level root cause

The process supervisor's `start()` waits until it has received the restarted process's first valid heartbeat and returns that heartbeat payload. The health observer previously established its sequence baseline from its own first poll, then compared that poll with its last poll.

That discarded any heartbeat advancement between the successful startup heartbeat and the first health-observer poll. Under scheduling jitter, a short observation window, and a fixed polling cadence, the measured delta could therefore undercount actual progress. The existing minimum advance of two sequence increments was still applied, but against an incomplete observation interval.

### Repair

The health observer accepts an optional `baseline_sequence`. The restart-recovery path supplies the sequence from the exact `StartResult.heartbeat` returned by the supervisor. Clean and report-only paths retain their existing observer-local baseline.

The gate still requires the same minimum sequence advancement (two increments), a fresh heartbeat, matching process identity, a valid running state, healthy flag, intact policy, passing independent health check, and a sufficient observation window. No threshold was reduced and no failed trial was relabelled. The observer now includes the baseline, last sequence, and measured delta in its diagnostic detail.

### Attribution limit

This identifies and repairs a concrete measurement defect consistent with the observed intermittent heartbeat failures. The H01–H21 campaign did not persist the startup heartbeat sequence alongside each failed observation, so the new baseline comparison cannot retroactively prove that scheduler jitter was the sole cause of every historical failed trial. Those historical failures remain FAILED. A fresh campaign is required to measure whether the corrected observation semantics eliminate the pattern.

## 4. Neutral execution receipt — proposal only

`schemas/neutral-execution-receipt.schema.json` is a vendor-neutral JSON Schema draft. It distinguishes:

- proposed action from the action actually executed;
- allow, safe-probe, and abstention decisions;
- executor invocation/outcome from functional verification;
- observed source evidence from caller-supplied context;
- local SHA-256 digest from an optional external anchor.

This is a contract proposal only. It adds no runtime adapter, AEGIS dependency, network call, external anchor service, or integration claim. The placeholder schema identifier uses the reserved `example.invalid` domain and is not a published schema endpoint.

## 5. Validation plan and evidence boundary

- Run the complete repository test suite using the existing `python -m pytest` workflow.
- Verify the H20 and H18 regression tests specifically.
- Do not overwrite, repackage, edit, or relabel the H01–H21 historical bundle.
- Do not merge into `main`.
- Do not write to, copy code from, or add a dependency on AEGIS.

The current branch is a repair candidate until CI and the fresh scenario campaign complete. Unit-test success will establish only the tested behavior in the CI environment; it will not establish a new Linux-host campaign result or production readiness.

Evidence state at commit `8dc467f8`:

- HISTORICAL RESULT - the Generation 1 H18, H20, and heartbeat results in the H01-H21 bundle are unchanged and remain as recorded.
- NOT EXECUTED - a new H01-H21 campaign.
- NOT EXECUTED - full end-to-end verification of the updated trial-verdict package through the verifier.
- PROPOSAL ONLY - `schemas/neutral-execution-receipt.schema.json`; it has no runtime integration.

**Original project concept, architecture, and direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
