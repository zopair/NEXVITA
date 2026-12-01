# NEXVITA — Proof of Concept & Experiment Plan

## 1. PoC objective
Demonstrate the architecture's defining principles with small, reproducible, zero-budget experiments. Do not attempt to build a fully autonomous entity in one step.

## 2. Staged plan
### Phase 0 — Research foundation
Create the terminology, master blueprint, module contract, decision log, threat boundaries, and evidence format.

### Phase 1 — Immune memory prototype
Build a local simulator with synthetic threat cases and structured defense records. Include provenance, hashes, versions, test evidence, and revocation.

### Phase 2 — Vaccine factory
Generate safe synthetic threat cases; execute only in a disposable sandbox; test candidate defenses against variants and benign lookalikes.

### Phase 3 — Healthcare and recovery
Add health signals, anomaly analysis, differential diagnosis, treatment verification, bounded repair, post-treatment checks, and rollback.

### Phase 4 — Organ transplantation
Simulate failure of a non-production component. Isolate it, preserve evidence, validate a replacement, migrate verified state, and measure service continuity.

### Phase 5 — Intelligence and innovation
Add knowledge synthesis and hypothesis generation with source traceability and controlled experiments.

### Phase 6 — Integrated prototype
Connect the organs using NMC and the orchestrator. Test governance and failure across subsystem boundaries.

## Current executable slice (branch poc/digital-resilience-lab)

The first branch-level demonstrator includes evidence-gated synthetic defense records, in-memory inheritance, cohort evaluation, a local JSONL append-only ledger, revocation events, parent-specific generation snapshots, seeded scenario manifests, and bounded repeated runs. It remains a rule-based simulator.

The current cohorts expose known false positives on benign same-family lookalikes and no generalization to the tested mutations or unseen families. Defense admission now additionally requires a minimum same-family benign control cohort; unrelated benign cases cannot stand in for those controls. This is an evidence-quality gate, not a detector accuracy improvement. The ledger is unsigned and single-writer. See the technical specification and implementation status for exact test and verification records.

### Evidence admission gate

A candidate defense must be evaluated against both malicious examples and a configurable minimum number of benign examples from the same threat family. The false-positive denominator uses only those same-family benign controls. Missing controls fail closed; unrelated benign samples do not dilute the measured rate. The current detector remains substring-based, so passing this admission gate does not establish semantic understanding or eliminate lookalike false positives.

### Evidence provenance and checkpoint verification slice

The isolated branch `poc/evidence-provenance-checkpoints` adds a standard-library-only provenance helper and two JSON Schemas:
- `src/nexvita_immune/provenance.py`: evidence record creation/verification, local GDM checkpoint generation/verification, and validation of a GitHub signed-commit anchor response.
- `contracts/evidence-provenance.schema.json`: source, content digest, collector, reviewer, and review-state shape.
- `contracts/gdm-checkpoint.schema.json`: exact ledger snapshot and checkpoint-chain metadata.
- `tests/test_provenance.py`: synthetic unit tests for invalid sources, credential-bearing URLs, digest tampering, reviewer-state rules, ledger mutation after checkpointing, malformed manifests, unsafe paths, unsigned commits, and mismatched GitHub commit/file content.

The helper has no network calls and no third-party runtime dependencies. It does not generate keys, sign commits, authenticate a human reviewer, or create an external timestamp. A GitHub anchor is considered verified only when a caller supplies GitHub API commit metadata reporting a valid signature and the exact committed manifest content. The helper checks that evidence; it does not fetch it. The GitHub signer still requires a separate authorization policy.

GitHub Actions run #99 passed for this provenance/checkpoint slice with 84 tests; see `docs/IMPLEMENTATION_STATUS.md` for the later trust-authorization increment and current status.

## 3. Experiment A — Immune Generational Memory Test
**Hypothesis:** inheriting validated defensive memory reduces rediscovery effort and improves response to previously validated threat families without unacceptable false positives.

**Setup:**
- Generation A learns from a controlled synthetic scenario and validates a defense.
- Generation B inherits the validated record and faces known, mutated, and benign lookalike cases.
- Generation C inherits the accumulated validated records and faces known, mutated, and new synthetic cases.
- Control generations run without inherited defense memory.

**Metrics:** detection recall, precision, false-positive rate, containment success, recovery success, time to response, memory size, regression rate, and performance after version changes.

**Pass criteria:** define numerical thresholds before running; do not choose thresholds after seeing results. Report confidence intervals or repeated-run variability where practical.

The current implementation covers only a narrow synthetic subset of Experiment A. It does not yet implement Generation C, broad threat families, real containment, or statistically representative evaluation.\n\n## 4. Experiment B — Immune / Healthcare / Creativity Balance
Run three tracks:
- Creativity: unfamiliar but harmless design tasks.
- Healthcare: injected synthetic component faults requiring diagnosis and repair.
- Immunity: novel and known simulated threats requiring detection and containment.

**Metrics:** useful idea diversity, unnecessary blocks, missed risks, diagnostic accuracy, confidence calibration, treatment success, side effects, recovery time, and policy compliance.

## 5. Experiment C — Digital Organ Failure & Transplant
Inject a controlled fault into a disposable module. Test:
1. detection and severity classification;
2. isolation and permission revocation;
3. preservation of diagnostic evidence;
4. replacement generation or retrieval;
5. sandbox compatibility and integrity checks;
6. verified state migration;
7. gradual cutover and rollback;
8. operational retirement of the compromised module.

**Metrics:** time to detect, time to isolate, blast radius, downtime, data loss, replacement compatibility, rollback success, and evidence retention.

## 6. Experiment record template
- experiment_id
- hypothesis
- date and operator
- code and configuration version
- environment and resource limits
- scenario IDs and random seeds
- baseline and control group
- procedure
- raw results and derived metrics
- failures and negative results
- limitations and confounders
- artifact paths and SHA-256 hashes
- reviewer and approval state

## 7. Safety and resource limits
- Use synthetic data and disposable local environments.
- No real malware, external targets, or production credentials.
- No paid API, subscription, hosted GPU, or unbounded cloud job.
- GitHub Actions jobs should be manually triggered or event-driven, bounded, and short.
- Stop on unexpected network access, resource exhaustion, or writes outside the experiment workspace.

## 8. Reporting
Separate **hypothesis**, **simulation output**, **measured result**, and **validated conclusion**. Never label a planned test as passed. Include negative results and known gaps. Preserve enough artifacts for another person to reproduce the run.

---
Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.



## Healthcare and recovery simulation slice (Draft PR #5)

The branch `poc/healthcare-recovery-simulation` adds a bounded, deterministic simulator:
- baseline comparisons for integrity score, error rate, availability, and latency;
- differential candidate hypotheses rather than a single unsupported diagnosis;
- explicit no-anomaly status without certifying health;
- minimum-action recovery proposals tied to the exact pre-change snapshot;
- explicit authorization input, simulated postcondition evaluation, and rollback;
- organ replacement after isolation and evidence preservation, with replacement integrity/compatibility/test gates and no permission expansion;
- failed migration/cutover remains in safe isolation; compromised trust is not restored.

The implementation uses no production systems, medical data, host inspection, package operations, process control, or network actions. Thresholds and confidence values are heuristics, not calibrated measures. GitHub Actions run #125 passed with 115 tests. See `docs/HEALTHCARE_AND_REGENERATION.md` and `docs/IMPLEMENTATION_STATUS.md`.



## Medical history and recovery memory experiment slice (Draft PR #6)

The isolated healthcare history package adds deterministic, synthetic event snapshots:
- observation, diagnosis, recovery, rollback, transplant, and follow-up event types;
- UTC chronology, unique event IDs, and content-addressed source references;
- per-event SHA-256 hash chaining and previous-snapshot digest linkage;
- append-by-new-snapshot behavior that preserves the previous snapshot;
- tamper, truncation/count, duplicate, malformed digest, and out-of-order rejection.

Run #131 passed with 129 tests. This validates the PoC's deterministic integrity logic only. It does not authenticate event authors, validate the truth of events, provide a durable database, or constitute a trusted audit archive.


## Current consolidated PoC status — 2026-12-01

The immune evidence, provenance, trust-authorization, healthcare diagnostics/recovery, organ-replacement, medical-history, and immune-governed transplant integration stack was promoted to `main` through PR #8. The combined GitHub Actions run #145 passed 136 tests. This is a synthetic software PoC, not production security or healthcare functionality.

### Next experiment — Revocation-aware generational recovery

The next isolated increment, `poc/ledger-backed-immune-recovery`, extends the existing GDM ledger with a generation-scoped active-defense projection. It verifies the ledger chain and active record digests, applies global revocations, and excludes sibling-generation defenses. The healthcare adapter can consume this canonical projection directly, failing closed if a required defense family is missing or the ledger is invalid.

Required tests:
- inherited defenses are available to descendants;
- sibling-only defenses never leak across generation branches;
- a globally revoked defense is excluded from every generation;
- a generation missing a required defense family cannot pass the immune gate;
- a tampered ledger or active record fails closed before transplant simulation;
- successful and failed cutover continue to preserve the defense snapshot and immutable medical history.

This experiment does not make the local unsigned single-writer ledger an authenticated audit system. SHA-256 remains an integrity/tamper-evidence mechanism, not identity authentication or proof of event truth.

## Revocation-aware generational recovery — merged

The ledger-backed recovery refinement is now in `main` through PR #9. The ledger exposes an atomic generation snapshot that binds active defenses and the verified ledger head from one read. It applies global revocations, preserves sibling-generation isolation, and revalidates active defense digests. Healthcare recovery consumes this snapshot and records the selected generation and ledger-head digest in the transplant receipt.

GitHub Actions run #146 passed 141 tests. This verifies deterministic PoC behavior only; the local ledger remains unsigned and single-writer, and the results are not production security evidence.


## Semantic GDM ledger validation — merged

PR #11 strengthened ledger replay with exact event schemas and semantic lineage checks. Tests now deliberately rewrite the outer hash chain after changing event types, acquired defense records, or generation manifests; semantic validation rejects the malformed or inconsistent history. CI run #148 passed 144 tests. This still does not authenticate the ledger writer or prevent a fully forged but internally consistent replacement chain.


## Synthetic immune vaccine factory — pending PR

The new isolated branch `poc/synthetic-immune-vaccine-factory` adds a deterministic challenge-batch generator to the existing `src/nexvita_immune/experiment.py` owner. It separates:
- training positives and same-family benign controls, including hard negatives;
- ordinary benign controls;
- mutated malicious evaluation variants;
- malicious examples from an unseen family.

The factory records a reproducible manifest digest and has no authority to validate or admit defenses. The current substring detector should fail a zero-false-positive admission gate when hard negatives contain the same indicator; the test confirms that the rejected candidate is not added to memory. All generated cases are synthetic and local.


## Immune maturity gate — merged into main

The isolated `poc/immune-maturity-gate` increment adds an advisory readiness assessment for proposed capabilities. It evaluates risk-tiered evidence thresholds, required active GDM families, and permission ceilings against a verified generation snapshot. Its report is content-addressed to the ledger head. A passing result is only `promotion_eligible` for a separate governance review; approval remains required and execution is never enabled by this module.


## Vaccine factory and immune maturity — merged

PR #13 adds deterministic synthetic vaccine challenge batches; CI run #149 passed 148 tests. PR #14 adds a non-executing, risk-tiered Immune Maturity Engine; CI run #150 passed 155 tests. The maturity report is bound to the selected GDM generation and ledger head, checks required threat-family evidence and permission ceilings, and always requires a separate approval step. These are synthetic PoC results, not production security evidence.


## Independent promotion review — merged

PR #16 adds a promotion-only governance gate that verifies the maturity report digest, accepted evidence provenance, reviewer allowlist, collector separation, and exact GitHub repository/PR/commit review binding. CI run #152 passed 163 tests. The resulting attestation does not authorize execution, deployment, or permission changes.


## NEXVITA Module Contract — merged

PR #18 adds the shared module manifest schema and static validator. CI run #154 passed 175 tests. The validator checks declared interfaces, compatibility, dependencies, evidence, integrity, lineage, and permissions without importing or executing candidate modules. A valid manifest is not an approval to promote or run the module.


## Integrated module promotion — merged

PR #20 composes the module contract validator, GDM maturity report, actual artifact digest, evidence provenance, and independent GitHub review into one content-addressed promotion bundle. CI run #156 passed 182 tests. This is a promotion-review authorization only; no module activation or execution is implemented.
