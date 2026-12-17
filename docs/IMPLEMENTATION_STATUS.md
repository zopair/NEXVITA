# NEXVITA Implementation Status

**Updated:** 2026-12-17  
**Current branch:** `main` (runtime immunity consolidated through [PR #32](https://github.com/zopair/NEXVITA/pull/32); heartbeat observation correction through [PR #33](https://github.com/zopair/NEXVITA/pull/33))  
**Current milestone:** Integrated NEXVITA research PoC with reconciled Linux runtime immunity evidence and public technical presentation  
**Latest full hosted CI:** [PR #33 run #186](https://github.com/zopair/NEXVITA/actions/runs/50011489024) — **379 tests passed, 0 failed**  
**Open implementation PRs:** None  
**Unmerged work in progress:** None in the v1 runtime-immunity scope. Earlier isolated runtime PoC branches and the statistical validation branch were consolidated into `main`. Host-specific validation remains **NOT EXECUTED**.


## Repository structure and process controls

- Added `REPOSITORY_MAP.md` as the authoritative directory and ownership map.
- Added section charters for the four systems, orchestrator, contracts, research, experiments, interfaces, artifacts, documentation, source code, tests, examples, and GitHub automation.
- Updated `AGENTS.md` with a mandatory pre-change review and no-duplicate implementation protocol.
- No existing source files were moved or copied; the current immune implementation remains in `src/nexvita_immune/`.

## Implemented

- Sponsor and impact strategy documenting public funded-program precedents and evaluation lessons.
- Technical specification and local quick-start guide.
- Synthetic threat-case and defensive-record data models.
- Evidence-gated candidate validation with minimum malicious samples, minimum same-family benign controls, and family-specific false-positive thresholds.
- Canonical SHA-256 integrity verification for defense records.
- In-memory inheritance of validated and integrity-verified defenses.
- Seeded synthetic cohorts with SHA-256 scenario-manifest digests for known patterns, benign lookalikes, mutations, and unseen families.
- Bounded repeated experiments with cohort-level mean, minimum, and maximum metrics.
- Local JSONL append-only ledger for defense acquisition, revocation, and generation creation.
- SHA-256 event chaining, replay verification, defense-record verification, parent-manifest references, and inherited-state digests.
- Generation-branch isolation: sibling generations do not inherit defenses acquired later in another sibling.
- Unit tests covering validation, inheritance, lookalike false positives, mutation limits, ledger tampering, revocation, duplicate IDs, and lineage isolation.
- Bounded GitHub Actions workflow with read-only repository permissions and a five-minute job timeout.

## Latest experiment interpretation

- **Known exact pattern:** inherited memory detects the supplied examples; the empty-memory control does not.
- **Benign same-family lookalikes:** the current substring detector produces false positives.
- **Mutated variants:** the current rule does not generalize to underscore or case mutations.
- **Unseen families:** the current family-specific rule does not detect them.

These deterministic synthetic results expose limitations rather than proving real-world security effectiveness.

## Verification status

- **18 unit tests passed** in GitHub Actions.
- Workflow run: https://github.com/zopair/NEXVITA/actions/runs/46447250824 — job unit-tests, conclusion success.
- The run checked out the branch, installed pytest, and completed the test step successfully. The tested revision includes the ledger, generation-branch isolation, seeded scenario manifests, repeated cohort summaries, and their tests.
- No direct clone or full local checkout was available in the execution environment; hosted CI is the validation source for this revision.
- No production security test, external system test, or independent review has been performed.

## Technical boundaries

- The detector is rule-based, not machine learning.
- SHA-256 is an integrity checksum, not a digital signature or proof of origin.
- The JSONL ledger is a single-writer local PoC. It is not a distributed database or signed audit system.
- Seeded repeated runs diversify synthetic examples but do not constitute independent real-world evidence or confidence intervals.
- A hash chain is tamper-evident only while a trusted chain head is retained independently; an attacker able to rewrite the whole file and recompute all hashes can forge a replacement chain.
- Evidence provenance and reviewer identity are not independently authenticated.
- No live health monitoring, containment, repair, or organ replacement is implemented.
- No external systems, network targets, malware, credentials, or production data are used.

## Current evidence-quality refinement

- Candidate admission requires a configurable minimum of benign controls from the same threat family as the proposed defense.
- False-positive rate is calculated against those same-family controls; unrelated benign cases cannot dilute the denominator.
- Missing same-family controls fail closed rather than being treated as a zero false-positive rate.
- The detector remains substring-based and still produces false positives on quoted/lookalike inputs; this change strengthens admission evidence, not detector accuracy.
- Defense records now use schema version 1.1 and include the same-family benign-control count.

## Next milestone

1. Verify the evidence-quality gate in CI and expand scenario diversity.
2. Design independently verifiable evidence provenance and external checkpoint anchoring; SHA-256 alone is not authentication.
3. Add bounded healthcare diagnosis and recovery simulations only after the memory and experiment foundations are stable.

---

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.


## Evidence provenance and checkpoint implementation (branch `poc/evidence-provenance-checkpoints`)

**Status:** Implemented on an isolated branch; hosted CI validation pending.

- Added a standard-library-only evidence provenance helper with strict source-reference, timestamp, digest, and review-state validation.
- Added immutable content-addressed evidence records with explicit pending/accepted/rejected review states.
- Added GDM checkpoint manifests containing ledger file SHA-256, event count, event-chain head, UTC timestamp, and optional previous-checkpoint linkage.
- Added checkpoint verification against the exact current ledger bytes; any later ledger mutation invalidates the prior snapshot.
- Added GitHub signed-commit anchor verification against repository URL, commit SHA, GitHub signature-verification result, committed file path, and exact manifest content.
- Added JSON Schemas for evidence provenance and checkpoint manifests.
- Added focused tests for tampering, invalid timestamps and sources, credential-bearing URLs, review-state requirements, malformed checkpoint fields, ledger changes, unsafe paths, unsigned commits, and mismatched commit content.
- No external network access is performed by the module; no keys, models, or new runtime dependencies are introduced.

**Trust boundary:** SHA-256 is content integrity, not source authentication. Collector/reviewer identifiers remain claims unless backed by a verified identity mechanism. GitHub anchor verification relies on the GitHub API's signature-verification response and does not itself establish that the signer is an authorized independent reviewer. The current unsigned local JSONL ledger remains unchanged.

**Verification:** GitHub Actions run #78 completed successfully on commit `ca295903e2b397797459c5356b5ef076c92b791c`: https://github.com/zopair/NEXVITA/actions/runs/46465206701. The workflow ran the repository's bounded pytest suite. The subsequent commit adding the task ledger is documentation-only and does not change tested code or tests.


## Completed execution batch

- Completed and recorded 50 discrete repository, implementation, validation-design, test, and documentation tasks in [EXECUTION_BATCH_50.md](EXECUTION_BATCH_50.md).
- PR #3 remains a draft, unmerged, and stacked on PR #2's evidence-quality branch.
- The latest CI-verified code/test revision is `ca295903e2b397797459c5356b5ef076c92b791c`; the follow-up task-ledger commit changes documentation only.



## Trusted reviewer and checkpoint actor authorization — PR #4

**Status:** Implemented on isolated branch `poc/trusted-reviewer-authorization`; GitHub Actions run #104 passed.

- Extended the canonical `src/nexvita_immune/provenance.py` checkpoint verifier to require an explicit non-empty allowlist of positive numeric GitHub account IDs.
- Require GitHub's signature verification result, exact repository/commit URL, expected checkpoint path/content, and matching GitHub-associated author and committer account IDs in the allowlist.
- Added `verify_github_review_attestation` to bind a GitHub PR review response to the complete verified evidence record, numeric reviewer account allowlist, exact repository/PR, collector account binding, reviewed commit SHA matching the caller's expected commit, and record-derived decision state.
- Reject collector self-review, unauthorized reviewer accounts, reviewer/login mismatches, invalid evidence records, collector account mismatches, wrong PRs, wrong review states, and malformed commit identifiers.
- Added `contracts/trust-authorization-policy.schema.json` for externally governed, repository-scoped allowlists.
- Added focused positive and negative tests in the existing `tests/test_provenance.py`; the full bounded CI suite reports 86 passed.

**Trust boundary:** GitHub-attributed account IDs plus a GitHub-reported valid signature do not prove legal identity, organizational independence, or beneficial ownership of the signing key. Review API attribution is not a separate cryptographic reviewer signature. Allowlists must be governed outside the protected system. The helper does not fetch the network; callers must obtain API responses directly from GitHub over HTTPS. The local JSONL ledger remains unsigned and single-writer.

Historical note: PR #4 was merged into its parent feature branch during staged integration. The complete stack was subsequently promoted to `main` by PR #8.



## Digital healthcare, recovery, and organ transplant simulation — PR #5

**Status:** Partial synthetic-only implementation on isolated branch `poc/healthcare-recovery-simulation`. GitHub Actions run #125 passed with 115 tests:
https://github.com/zopair/NEXVITA/actions/runs/46470369618

- Added the separate `src/nexvita_healthcare/` package; the immune package remains the canonical owner of immune/GDM behavior.
- Added deterministic synthetic health observation validation and differential hypotheses for integrity, error rate, availability, and latency.
- No-anomaly output is explicitly not a health certificate; the rules and confidence values are uncalibrated PoC heuristics.
- Added snapshot-bound recovery proposals, explicit authorization input, postcondition simulation, and rollback receipts. No real action is executed.
- Added synthetic organ transplant simulation with isolation, forensic evidence preservation, replacement integrity/compatibility/tests, permission non-expansion, state migration checks, gradual-cutover outcome, and safe isolation on failure.
- Added four JSON Schemas for health observations, diagnosis reports, recovery plans, and organ-transplant receipts.
- Added deterministic tests for invalid observations, differential candidates, minimum intervention, authorization, snapshot tampering, rollback, transplant preconditions, permission boundaries, and safe cutover failure.

**Trust and safety boundary:** This is not a medical system and does not diagnose people. It does not inspect or modify a host, install packages, restart processes, fetch replacement code, or operate on production components. All recovery and transplant results are simulated and explicitly report `side_effects_performed = false`.

Tested code/test revision: `5fa9db44e708cbd6fbfaf46731bb8f7f09be7e53`. Subsequent changes are documentation-only.

Historical note: PR #5 was merged into the stacked healthcare branch and promoted to `main` by PR #8.



## Medical history and recovery memory — PR #6

**Status:** Partial synthetic history snapshots, now included in `main` through PR #8. GitHub Actions run #131 passed with 129 tests:
https://github.com/zopair/NEXVITA/actions/runs/46471018993

- Added `src/nexvita_healthcare/history.py` as the canonical healthcare history owner.
- Added immutable timeline snapshots for observation, diagnosis, recovery, rollback, transplant, and follow-up event types.
- Each event is content-addressed and chained to its predecessor; each new snapshot links to the previous snapshot digest.
- Appending returns a new snapshot and does not mutate the prior snapshot.
- Validation rejects tampering, duplicate event IDs, unsupported event types, invalid source digests, and non-chronological events.
- Added `contracts/medical-history-snapshot.schema.json` and focused tests in `tests/test_healthcare_history.py`.

**Trust boundary:** This is a synthetic metadata timeline, not a secure database, authenticated audit log, patient record system, or trusted external archive. SHA-256 provides integrity checks only; it does not authenticate event authors or prove recorded outcomes. Persistence, signatures, access controls, retention, and trusted timestamps remain open work.

Historical note: PR #6 was merged into the stacked healthcare branch and promoted to `main` by PR #8.


## Immune-governed organ recovery integration — PR #7

**Status:** Implemented and merged into `main` through PR #8; its CI run passed 136 tests.

- Added `src/nexvita_healthcare/immune_recovery.py` to compose existing canonical owners without duplicating them.
- Added a fail-closed immune readiness gate requiring valid, validated, unique GDM records covering all declared threat families.
- Added a content-addressed transplant receipt binding the inherited defense snapshot to the existing organ-transplant simulation result.
- Appends a transplant event referencing that receipt into the existing immutable healthcare history snapshot; previous snapshots remain unchanged.
- Preserves GDM snapshot and history when cutover fails; the old component remains untrusted and service remains safely degraded.
- Added `contracts/immune-governed-transplant-receipt.schema.json` and focused integration tests in `tests/test_immune_recovery.py`.

**Trust boundary:** The adapter trusts the canonical GDM owner to supply the active record set; it verifies record shape, validated state, digest, uniqueness, and family coverage, but cannot prove revocation completeness or caller identity. The receipt/history hashes provide integrity, not authentication or proof of event truth. Synthetic-only; no live component changes, persistence, medical data, network access, or real remediation.

PR #1–#7 were merged sequentially through their feature stack; PR #8 promoted the complete stack into `main`. Consolidation commit: `6ed6203032880cdbcd3d14c3528af1fbe6f568d6`. CI run #145 passed 136 tests. No open PRs remained after consolidation.


## Consolidated main-branch status — 2026-12-01

**Current branch:** `main`  
**Promotion:** [PR #8](https://github.com/zopair/NEXVITA/pull/8) merged as `6ed6203032880cdbcd3d14c3528af1fbe6f568d6`.  
**CI:** [Run #145](https://github.com/zopair/NEXVITA/actions/runs/46559486935) passed — 136 tests.  
**Open PRs at consolidation:** none.

The main branch now contains the first immune PoC plus the evidence-quality gates, evidence provenance/checkpoint verification, trusted reviewer/actor authorization, synthetic healthcare diagnostics and recovery, organ replacement simulation, immutable medical history, and immune-governed recovery integration.

The current healthcare integration remains a deterministic synthetic PoC. PR #7's original integration gate accepted a validated record list and therefore could not independently prove that callers had excluded revoked records. The next isolated branch adds a canonical ledger-backed entry point and generation-scoped replay, with revocation and sibling-isolation tests. That refinement is not yet merged into `main`.

No real patient data, live component mutation, external target access, or production remediation is involved. The local ledger is unsigned and single-writer; hashes do not authenticate actors or prove recorded events.


## Current main verification

- Main consolidation PR: [#8](https://github.com/zopair/NEXVITA/pull/8), merge commit `6ed6203032880cdbcd3d14c3528af1fbe6f568d6`.
- Combined GitHub Actions run #145: https://github.com/zopair/NEXVITA/actions/runs/46559486935 — **136 passed**.
- Canonical healthcare integration is present in `src/nexvita_healthcare/immune_recovery.py`.
- Next refinement is ledger-backed generation-scoped defense selection, currently isolated in branch `poc/ledger-backed-immune-recovery`; it is not yet part of main.


## Ledger-backed immune recovery refinement — isolated PR pending

Branch: `poc/ledger-backed-immune-recovery`.

- Added `AppendOnlyDefenseLedger.active_defenses_for_generation(generation)` to verify the ledger chain and replay only the selected generation's active defenses.
- Generation replay applies global revocations, excludes sibling-only defenses, and rechecks each active defense's validated flag and content digest.
- Added `head_event_sha256` so the healthcare adapter can bind the selected generation and exact ledger head into the transplant receipt.
- Added `simulate_immune_governed_transplant_from_ledger(...)` as the preferred canonical recovery entry point; it fails closed on ledger corruption, unknown generations, and missing required defense families.
- Added tests for generation isolation, revocation, ledger tampering, and receipt provenance.
- GitHub Actions verification and PR review are pending. This branch is not merged into `main`.

## Ledger-backed generation-scoped recovery — merged into main

- **PR:** [#9](https://github.com/zopair/NEXVITA/pull/9)
- **Merge commit:** `1be06be8a422cf9c9b98ea077159719350aa04b0`
- **CI:** [Run #146](https://github.com/zopair/NEXVITA/actions/runs/46560424916) — **141 passed**.
- `AppendOnlyDefenseLedger.active_defense_snapshot_for_generation(generation)` reads the ledger once, verifies the event chain, and returns the selected generation, active records, and ledger-head digest from that same verified snapshot.
- Generation replay filters global revocations, prevents sibling-generation leakage, and revalidates active defense record integrity.
- `simulate_immune_governed_transplant_from_ledger(...)` uses that atomic projection and fails closed on invalid ledgers, unknown generations, or missing required threat families.
- The transplant receipt binds the selected GDM generation and verified ledger-head digest; the medical-history event references the receipt digest.
- The ledger remains local, unsigned, and single-writer. Hashes do not authenticate event authors, prove event truth, or provide trusted timestamps.

**Current main verification:** PR #8 CI run #145 passed 136 tests; PR #9 CI run #146 passed 141 tests. No open PRs were present after PR #9 merged.


## Semantic GDM ledger verification — merged into main

- **PR:** [#11](https://github.com/zopair/NEXVITA/pull/11)
- **Merge commit:** `8ada77ae386c45edc959a125f1ad71403d018e88`
- **CI:** [Run #148](https://github.com/zopair/NEXVITA/actions/runs/46560879807) — **144 passed**.
- Ledger verification now checks exact event/payload shapes, known event types, generation parent references, defense acquisition identity and digest, and valid revocation references.
- Generation manifests are replay-checked against the parent's actual active defense IDs and state digest; sibling-only defense injection is rejected even if the outer event hash chain is recomputed.
- This strengthens semantic consistency checks but does not authenticate the writer or prevent a malicious actor from forging an entirely consistent new ledger with recomputed defense and event hashes.



## Synthetic immune vaccine factory — isolated branch pending CI

Branch: `poc/synthetic-immune-vaccine-factory`.

- Added `build_synthetic_vaccine_batch(seed, threat_family)` to the existing experiment module.
- Generates deterministic synthetic malicious positives, benign hard negatives, ordinary benign controls, mutated variants, and unseen-family challenges.
- Includes a SHA-256 manifest and fixed template version.
- Factory output is challenge data only; it cannot validate or admit defenses.
- Tests verify reproducibility, hard-negative rejection, no memory admission on failure, and input validation.
- CI and PR review pending.


## Immune maturity readiness gate — merged into main

Branch: `poc/immune-maturity-gate`.

- Added `src/nexvita_immune/maturity.py` with fixed risk-tier evidence thresholds.
- Checks active GDM defense coverage for every required threat family and blocks if the evidence volume or false-positive threshold is insufficient.
- Checks requested permissions against a separately supplied permission ceiling.
- Binds the report to the selected generation and verified GDM ledger head.
- Always requires separate approval and always sets `execution_permitted=false`.
- Added `contracts/immune-maturity-report.schema.json` and tests for readiness, missing/revoked defense, risk-tier thresholds, permission expansion, report binding, and tampered ledgers.
- CI and PR review pending.


## Synthetic immune vaccine factory — merged into main

- **PR:** [#13](https://github.com/zopair/NEXVITA/pull/13)
- **CI:** [Run #149](https://github.com/zopair/NEXVITA/actions/runs/46561260922) — **148 passed**.
- Deterministic challenge batches include malicious positives, same-family benign hard negatives, ordinary benign controls, mutations, and unseen-family cases.
- The factory generates evidence only; the separate validation gate decides admission. The tested substring candidate is rejected by hard negatives and remains absent from GDM.

## Immune maturity readiness gate — merged into main

- **PR:** [#14](https://github.com/zopair/NEXVITA/pull/14)
- **Merge commit:** `7481ebe4ad623564f155947756632eb1eb7dd59e`
- **CI:** [Run #150](https://github.com/zopair/NEXVITA/actions/runs/46561693385) — **155 passed**.
- Risk-tiered evidence thresholds, required-family coverage, and permission-ceiling checks are evaluated against the verified GDM generation snapshot.
- The report binds to the selected generation and ledger head.
- A passing report is advisory only: approval remains required and execution remains disabled.



## GitHub-reviewed capability promotion gate — merged into main

Branch: `poc/github-reviewed-promotion-gate`.

- Added `src/nexvita_governance/promotion.py` to compose the canonical maturity report with existing evidence provenance and GitHub review verification.
- Requires the exact maturity report digest in an accepted provenance record.
- Requires an allowlisted reviewer distinct from the evidence collector, with approval attached to the exact repository, PR, and commit SHA.
- Issues promotion-review authorization only; execution remains explicitly disabled.
- Added `contracts/capability-promotion-authorization.schema.json`, package ownership documentation, and adversarial tests.
- CI and PR review pending.


## GitHub-reviewed capability promotion gate — merged into main

- **PR:** [#16](https://github.com/zopair/NEXVITA/pull/16)
- **Merge commit:** `77c894ea1d0c9ee217af3b438d8f3cb00e5b51c6`
- **CI:** [Run #152](https://github.com/zopair/NEXVITA/actions/runs/46562347880) — **163 passed**.
- Added `src/nexvita_governance/promotion.py` to bind a promotion-ready maturity report to its accepted provenance record and an allowlisted GitHub review on the exact commit.
- Enforces reviewer/collector separation and repository/PR/commit binding.
- Issues a content-addressed promotion-review authorization only. It never merges, deploys, grants runtime permissions, or enables execution.
- Added the promotion authorization schema and governance package ownership documentation.

**Current governance limitation:** GitHub account attribution and externally governed allowlists do not prove legal identity, organizational independence, or signing-key ownership. The helper does not fetch review data; it requires the caller to supply a genuine GitHub API response.


## NEXVITA Module Contract validator — isolated branch pending CI

Branch: `poc/module-contract-validator`.

- Added `contracts/module-contract.schema.json` as the machine-readable BLMC/NMC manifest contract.
- Added `src/nexvita_governance/module_contract.py` for static validation of identity, versions, supported contract version, NEXVITA compatibility, input/output schema references, dependency versions and artifact digests, evidence, integrity, lineage, and permission ceilings.
- Compatibility syntax is intentionally limited to exact semantic versions and `MAJOR.MINOR.x`; unsupported ranges fail closed.
- The validator never imports or executes a module and always reports `execution_permitted=false`.
- Added tests for valid manifests, incompatible versions, missing/mismatched dependencies, unsafe schema paths, permission expansion, insufficient validation evidence, and malformed manifests.
- CI and PR review pending.


## NEXVITA Module Contract validator — merged into main

- **PR:** [#18](https://github.com/zopair/NEXVITA/pull/18)
- **Merge commit:** `aa4a592a3bcd4c2cbe490e1e7e1e8eb1ef113a53`
- **CI:** [Run #154](https://github.com/zopair/NEXVITA/actions/runs/46563086130) — **175 passed**.
- Added the machine-readable NMC manifest schema and a standard-library static validator.
- Validates identity, version, supported contract version, runtime compatibility, safe schema references, dependency constraints/digests, evidence, artifact integrity, lineage, and permission ceilings.
- It never imports or executes a module; a valid contract is not maturity approval or promotion authorization.
- Compatibility syntax is limited to exact versions and `MAJOR.MINOR.x`; dependency availability is checked when the caller supplies a dependency inventory.


## Integrated module promotion bundle gate — merged into main

- **PR:** [#20](https://github.com/zopair/NEXVITA/pull/20)
- **Merge commit:** `ac4f2d32262e2f0858911f385dfa91b552cf3272`
- **CI:** [Run #156](https://github.com/zopair/NEXVITA/actions/runs/46563743469) — successful.
- Composes NMC contract validation, maturity readiness, artifact digest verification, accepted evidence provenance, and allowlisted GitHub PR approval.
- Authorization remains promotion-review-only; execution is disabled.

## Intelligence–Immunity Balance Engine — merged into main

- **PR:** [#22](https://github.com/zopair/NEXVITA/pull/22)
- **Merge commit:** `0f322a6b22d4b133ac32c8f27a5a84178ccdb59c`
- **CI:** [Run #161](https://github.com/zopair/NEXVITA/actions/runs/46590444680) — successful.
- Deterministic review-only assessment of evidence sufficiency, immune performance, false-positive calibration, and novelty limits.
- A balanced result never authorizes adoption or execution; caller-supplied metric provenance remains a limitation.


## Recovery trust-state correction — merged into main

- **PR:** [#23](https://github.com/zopair/NEXVITA/pull/23)
- **Merge commit:** `93034d9ce36b9dd550416917d410e40dac953a84`
- **CI:** [Run #168](https://github.com/zopair/NEXVITA/actions/runs/46590691053) — successful.
- Failed components remain quarantined after aborted migration or failed cutover; trust is revoked only after successful cutover.
- Updated direct and GDM-governed transplant regression tests and expanded CI path coverage.


## Staged organ replacement — merged into main

- **PR:** [#24](https://github.com/zopair/NEXVITA/pull/24)
- **Merge commit:** `f2d884a2308a65a0ce53ae0d3de8641e321d7191`
- **CI:** [Run #173](https://github.com/zopair/NEXVITA/actions/runs/46590976896) — successful.
- Adds ordered preflight, compatibility, shadow, canary, partial-cutover, and full-cutover stages.
- Stops on the first failed stage; aborts before partial cutover and rolls back after cutover begins.
- Requires rollback readiness before canary and cutover stages, and binds stage evidence references into the receipt digest.
- Synthetic simulation only; no live state transfer or rollback.


## Capability Factory — merged into main

- **PR:** [#25](https://github.com/zopair/NEXVITA/pull/25)
- **Merge commit:** `f28ef6f376ec1386618cb9adcaa8915ec6a4443f`
- **CI:** [Run #174](https://github.com/zopair/NEXVITA/actions/runs/46591247741) — **204 passed**.
- Generates a deterministic proposal bundle and incomplete NMC manifest template from an explicit capability brief.
- Includes requested permissions, risk tier, I/O, failure modes, recovery strategy, and a test plan.
- Emits no executable code, performs no repository writes, and does not authorize adoption.


## Capability Factory NMC finalization — merged into main

- **PR:** [#26](https://github.com/zopair/NEXVITA/pull/26)
- **Merge commit:** `9ef2bf930259de99689d1ab1691473306ffbc6e6`
- **CI:** [Run #175](https://github.com/zopair/NEXVITA/actions/runs/46591436125) — **208 passed**.
- Inserts a real artifact SHA-256 and reuses the canonical NMC validator.
- Keeps lifecycle state proposed even when static contract validation passes; maturity, provenance, and approval remain separate gates.
- Execution remains disabled.


## Generation Manager — merged into main

- **PR:** [#27](https://github.com/zopair/NEXVITA/pull/27)
- **Merge commit:** `0ca2e7ed08e79d03359ff85e3e034171e18d852f`
- **CI:** [Run #176](https://github.com/zopair/NEXVITA/actions/runs/46591635359) — **214 passed**.
- Adds deterministic successor planning from an exact parent generation.
- Inherits only validated/approved, compatible, integrity-verified, non-revoked artifacts; records exclusions and reasons.
- Requires artifact/evidence digests and binds the plan into SHA-256.
- No ancestor inference, permission inheritance, activation, or execution.


## Unified Orchestrator — merged into main

- **PR:** [#28](https://github.com/zopair/NEXVITA/pull/28)
- **Merge commit:** `512ab1b6db37b1a1bf4d3aef410ad2e686489670`
- **CI:** [Run #177](https://github.com/zopair/NEXVITA/actions/runs/46591871842) — **223 passed**.
- Adds deterministic routing for research, experiments, capability changes, and recovery.
- Requires task-specific sandbox, synthetic-data, immune, evidence, history, NMC, IIBE, independent-review, and promotion-review gates.
- Missing or failed gates block the plan; successful protected gates produce review readiness only.
- No scheduling, runtime execution, permission changes, or activation. Gate digests are caller-supplied references.


## Knowledge Fusion Engine — merged into main

- **PR:** [#29](https://github.com/zopair/NEXVITA/pull/29)
- **Merge commit:** `5ff63c12c543f0e2e045c941ddb66a5eb2a3047d`
- **CI:** [Run #178](https://github.com/zopair/NEXVITA/actions/runs/46592061054) — **230 passed**.
- Adds provenance-preserving fusion of supporting and contradicting evidence by stable claim ID.
- Distinguishes multiple declared source groups, contested claims, same-group conflicts, and single-source evidence.
- Requires content digests, source metadata, license labels, and bounded confidence weights; confidence is not probability.
- No web crawling, source authentication, or automatic truth claims.


## Self-Discovery Lab — merged into main

- **PR:** [#30](https://github.com/zopair/NEXVITA/pull/30)
- **Merge commit:** `288e3baece583fa1a07265915c3610ae4ff40a29`
- **CI:** [Run #179](https://github.com/zopair/NEXVITA/actions/runs/46592272113) — **236 passed**.
- Adds capability inventory classification, coverage summaries, missing-capability detection, and limitation preservation.
- Verified implementation requires passed tests, validated/approved/active lifecycle state, integrity verification, and an artifact digest.
- Uses caller-supplied inventory only; no repository scanning, imports, runtime inspection, or code execution.


## Experiment Lab — merged into main

- **PR:** [#31](https://github.com/zopair/NEXVITA/pull/31)
- **Merge commit:** `d25744f8d7672ae5b98942b9589265c0e7a82f1d`
- **CI:** [Run #180](https://github.com/zopair/NEXVITA/actions/runs/46592488660) — **242 passed**.
- Adds deterministic synthetic experiment protocol generation with fixed seeds, sample bounds, primary metrics, and guardrails.
- Produces a SHA-256 protocol digest and explicit interpretation limits.
- Protocol-only: no execution, external data, or statistical-significance claims.

## Runtime integrity self-healing PoC — isolated branch `poc/immune-runtime-self-healing-v1`

- **Branch:** `poc/immune-runtime-self-healing-v1`, created from `main` at `790b2b9`. Originally isolated from `main`; subsequently consolidated through [PR #32](https://github.com/zopair/NEXVITA/pull/32).
- **Status:** implemented and tested locally in a Linux sandbox. At initial delivery, this branch was isolated; it was later consolidated through PR #32. It remains a research PoC, not a production control.
- **New modules in `src/nexvita_immune/`:**
  - `runtime_baseline.py` — scope-relative path safety, SHA-256 hashing, sealed golden manifest, independent clean copy.
  - `runtime_monitor.py` — read-only scan for modified, deleted, added, and permission-changed files, with a re-hash confirmation pass.
  - `runtime_quarantine.py` — evidence capture with `O_CREAT|O_EXCL`, read-only evidence, hash-chained append-only log.
  - `runtime_healing.py` — verified restore through a temporary write and an atomic `os.replace`.
  - `runtime_immunity.py` — immunity report assembly/validation and the end-to-end cycle.
- **Runnable scenario:** `examples/run_immune_runtime_scenario.py`.
- **Tests:** `tests/test_runtime_self_healing.py` — 16 tests covering the 14 required cases plus the permission-change branch and the measured full cycle.
- **Local result:** 258 tests passed (242 pre-existing + 16 new) on Python 3.10.12, Ubuntu 22.04, no runtime dependency added.
- **Report:** `reports/IMMUNE_RUNTIME_POC_LINUX.md` (environment, commands, counts, scenario output, timings, evidence files, limits, and what was not tested).

Verified in this increment:

- A golden baseline over an explicit file list, sealed with a manifest digest and validated before every use.
- Detection of modified (including same-size), deleted, and unauthorised added files, and of permission changes when enabled.
- Quarantine that preserves the infected bytes byte-for-byte, never overwrites earlier evidence, and keeps evidence non-executable.
- Restore that refuses a corrupted clean copy, never follows a symlink, and verifies the restored digest and permission bits before reporting success.
- An immunity report whose evidence and inference are separate fields, with the proposed defence rule left inactive.

Explicitly not claimed:

- No resistance to an attacker who controls the same account: the baseline, the clean copy, and the vault are all writable by that account. SHA-256 is integrity, not authentication, and read-only mode is not a boundary.
- No behavioural detection, no malware analysis, no attribution, no network, no privilege escalation, no real system file, and no persistent service.
- No automatic activation of a proposed defence rule; admission still requires the existing evidence-gated GDM path plus tests and review.

## Linux runtime immunity PoC — isolated branch `poc/linux-runtime-immune-system-v1`

- **Branch:** `poc/linux-runtime-immune-system-v1`, created from `poc/immune-runtime-self-healing-v1`. Originally isolated from the prior PoC branch; subsequently consolidated through [PR #32](https://github.com/zopair/NEXVITA/pull/32).
- **Status:** implemented and tested locally in a Linux container. At initial delivery, this branch was isolated; it was later consolidated through PR #32. It remains a research PoC, not a production control.
- **New modules in `src/nexvita_immune/`:**
  - `linux_env.py` — read-only environment inspection with evidence for each classification and an explicit refusal to assume a container is a full host.
  - `runtime_agent.py` — the synthetic agent process: policy, state, atomic heartbeat, independent health check, one-shot fault switches, clean stop.
  - `runtime_supervisor.py` — pid plus kernel start time plus boot id identity, start/stop/restart, child resource ceilings, restart guard, orphan detection.
  - `runtime_health.py` — heartbeat parsing and freshness, observation window, separate-process health check.
  - `runtime_process_immunity.py` — detection, process evidence, containment, restore-before-restart gating, verdicts.
  - `runtime_scenarios.py` — the F01-F16 fault matrix with expected versus actual results.
  - `runtime_report.py` — JSON run report with observed facts, evidence-backed conclusions, untested assumptions, and unproven capabilities kept apart.
- **Runnable:** `examples/run_linux_runtime_immune_poc.py`.
- **Tests:** `tests/test_linux_runtime_immunity.py` — 37 tests.
- **Local result:** 295 tests passed (258 pre-existing + 37 new) on Python 3.10.12, Ubuntu 22.04.5, kernel 7.3.4, no runtime dependency added.
- **Report:** `reports/LINUX_RUNTIME_IMMUNITY_POC.md`, with one recorded run in `reports/linux-runtime-immunity-run.json`.

Verified in this increment:

- A real child process is started, identified, stopped, and restarted; identity is pid plus kernel start time plus boot id, so a reused pid is never signalled.
- Sixteen synthetic fault scenarios each produced their expected result, including clean runs with zero false alarms.
- A restart is accepted as recovery only with a new identity, an advancing heartbeat, matching policy hash, valid state, a passing separate-process health check, a healthy observation window, and an intact evidence chain.
- A corrupted clean copy and a tampered evidence log both produced `FAILED`, not success, and neither triggered a restart.
- Restart loops are bounded by attempt count, consecutive-failure count, and capped exponential backoff.
- Cleanup leaves no process carrying the workspace marker.

Explicitly not claimed:

- No resistance to an attacker who controls the same account; the baseline, clean copy, and evidence vault are all writable by that account.
- No service supervision: this environment has no running systemd, so a plain child process is supervised and the report says so.
- No behavioural detection, no attribution, no network, no privilege change, no system file touched, no persistent service.

## Linux Runtime Immunity Tool (branch `poc/linux-runtime-immune-tool-v1`)

Implemented and locally verified on 2026-12-17:

- A runnable `nexvita-immune` command with eight subcommands (`doctor`, `init`, `inspect`, `run`, `status`, `test`, `report`, `stop`), help for each, documented exit codes (0/1/2/3) and a console-script entry point. No third-party runtime dependency, no network, no service, no `sudo`.
- Process identity recorded for every process the tool creates (pid, `/proc` start time, boot id, run id), re-verified immediately before every signal, with pidfd signalling where the kernel supports it and a verified-pid fallback where it does not. A process the tool did not create and record is never signalled.
- Heartbeat validation that rejects wrong types (a string `"false"` is not a boolean), a stale pid, a heartbeat from a different process, decreasing sequence values, stalled samples, and a sample whose origin cannot be proven. Re-reading the same current heartbeat is not itself a sequence regression; forward progress is checked separately.
- Restart accounting that counts an attempt as successful only after every post-restart health check passes, enforces the attempt ceiling, applies bounded backoff, and attributes attempts to their incident.
- Containment policy `stop_and_restore` (default) or `report_only` (never signals the managed process), passed into the cycle and recorded in every report.
- One JSON incident report per incident with a stage timeline, SHA-256 of evidence and important files, restart attempt list, every named check and the final process state.
- NEXVITA Operational Immunity Experiment v1: sixteen scenarios reproduced 16/16, a longer clean run with a stated window and 61 samples, repeated faults blocked at the ceiling, a bystander process untouched, and zero orphans after cleanup.
- 58 new tests (39 CLI, 19 engineering fixes); the full suite is 353 passing locally, with no earlier test edited to make it pass.

Not claimed: supervision of third-party or production services, resistance to an attacker holding the same Unix account, multi-process supervision, kernel-level integrity, remote evidence, ML detection, systemd integration, or any cross-platform support. `doctor` reports each of these as unsupported where the host cannot provide it.


## Final consolidation and heartbeat correction — merged into main

- Runtime immunity research and statistical reconciliation were consolidated through [PR #32](https://github.com/zopair/NEXVITA/pull/32), merge commit `4f12c9835f8c8ab9ec5a8112bf9071509da11cdb`.
- The post-merge CI run exposed four failures caused by treating repeated reads of one heartbeat file as sequence regressions. The observer now treats only a decreasing sequence as a regression; freshness and minimum forward progress remain separate required checks.
- The correction and deterministic regression coverage were merged through [PR #33](https://github.com/zopair/NEXVITA/pull/33), merge commit `2551d852d3f74c9b78d2c71ce88242f5b5fdf9a5`.
- Hosted verification: [run #186](https://github.com/zopair/NEXVITA/actions/runs/50011489024) — **379 passed, 0 failed**.
- Statistical baseline: 475 total trials, 395 fault trials, 475 fault incidents, 475/475 detected, 40 clean trials, zero false alarms. Trial-level mean 0.648 ms (n=395); incident-level mean 0.676 ms (n=475; cluster-bootstrap 95% interval 0.660–0.692 ms).
- The earlier 0.813 ms / n=425 statement is withdrawn and replaced by the raw-evidence reconciliation.
- The campaign ran in an unprivileged Linux container. Host-specific validation remains **NOT EXECUTED**.
- Static project showcase: `docs/index.html`. GitHub Pages is not yet enabled; see [PAGES_DEPLOYMENT.md](../PAGES_DEPLOYMENT.md).
