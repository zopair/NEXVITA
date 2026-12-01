# NEXVITA — Durable Project Context
**Last updated:** 2026-11-30  
**Project owner / original direction:** ALY HUSSEIN ZOPAIR — علي حسين زبير

> This document is the continuity anchor for future ChatGPT sessions, coding agents, researchers, and contributors. Read it before continuing work. The detailed source of truth is the linked blueprint and system documents.

## Identity
**NEXVITA — Living Intelligence Architecture**

A research and engineering program exploring a nature-inspired, cross-disciplinary digital entity. It integrates biology, medicine, immunology, engineering, computer science, scientific method, imagination, and innovation. It is not merely a chatbot or task agent.

## The central ambition
Design a digital entity with specialized and replaceable organs that can:
- explore information and the world through permitted sources;
- understand mechanisms and combine knowledge across disciplines;
- discover its own capabilities, limits, and failures;
- generate hypotheses and innovate through controlled experiments;
- monitor its health and diagnose operational faults;
- defend its components, memory, tools, and permissions;
- acquire validated defensive experience and pass it to successor generations;
- treat faults with minimum necessary intervention;
- isolate and replace compromised components while preserving evidence;
- evolve capabilities under independent immune and governance gates.

Do not claim consciousness or subjective experience. “Artificial Dreaming” means offline knowledge recombination and hypothesis generation only.

## Four integrated systems
1. **Intelligence & Creativity System:** World Explorer; Self-Discovery Lab; Knowledge Fusion Engine; Imagination & Innovation Lab; Capability Discovery; Experiment Lab.
2. **Digital Immune System (PROJECT IMMUNE):** Immune Core; Threat Detection; Immune Vaccine Factory; Genetic Defense Memory; Immune Maturity Engine.
3. **Digital Healthcare System:** Continuous Health Sensors; Symptom & Anomaly Analyzer; Digital Medical Imaging & Continuous Diagnostics; Digital Physician; Digital Pharmacist; Treatment & Recovery Engine; Medical History; Organ Transplant & Regeneration.
4. **Evolution & Governance System:** Capability Factory; Generation Manager; NEXVITA Module Contract; Evidence & Governance Center; audit, approvals, compatibility, lineage, and rollback.

A **Unified Intelligence Orchestrator** coordinates the four systems but cannot override immune or governance controls.

## Non-negotiable principles
- **Immunity Before Evolution:** a new capability is not promoted until its required defenses are validated.
- **Synchronized Intelligence–Immunity Evolution:** defensive maturity scales with the reach and risk of new capabilities.
- **Genetic Defense Memory (GDM):** engineering metaphor for inherited, validated defensive knowledge; not biological DNA modification.
- **Permanent Defense Acquisition (PDA):** promote only independently validated defensive lessons into reusable, inheritable records.
- **Immune Vaccine Factory:** safely generate synthetic threat scenarios in isolation; no live malware or external attacks.
- **Creative Freedom / Controlled Execution:** novelty alone does not justify blocking thought; execution remains permission- and risk-governed.
- **Intelligence–Immunity Balance Engine (IIBE):** proposed mechanism to balance exploration freedom, execution risk, and immune readiness; test false blocks and missed risks.
- **Digital Healthcare:** sensors report symptoms, physician reasons over differential diagnoses, pharmacist verifies repair provenance, treatment engine applies minimum intervention, and follow-up verifies recovery.
- **Digital Organ Preservation & Regeneration:** isolate, preserve forensic evidence, validate a replacement, migrate verified state, cut over with rollback, and retire old operational trust.
- **Organ Redundancy:** critical organs should survive loss of a single component where feasible.
- **Evidence Before Trust:** simulations, hypotheses, implementations, and validated outcomes must never be conflated.
- **Human-governed boundaries:** no component may self-authorize unrestricted privileges, rewrite trust roots, or approve its own high-impact changes.

## GDM structure
1. Core Defense Genome — protected trust and policy baseline.
2. Acquired Defense Memory — validated defensive experience.
3. Defense Response Library — reusable detection, containment, treatment, and recovery.
4. Defense Evolution Record — versions, sources, evidence, approvals, limitations, revocations, and lineage.

A single incident is not sufficient. Validate across diverse variants and benign lookalikes, measure false positives, preserve provenance and hashes, and provide revocation.

## Healthcare and organ replacement
Medical analogies are functional, not literal. Blood-test/CT/MRI/ECG labels refer to log, resource, dependency, memory, and process-flow diagnostics. A sensor does not diagnose. Absence of symptoms does not prove health; preventive screening is required.

For severe component compromise: detect → assess blast radius → isolate/revoke → preserve evidence → build or obtain clean replacement → sandbox validation → verified state migration → gradual cutover → rollback if needed → retire old operational trust. Never erase incident evidence as part of “amputation.”

## Operating zones
- Creative Freedom
- Controlled Experimentation
- Protected Operation

Movement between zones requires explicit gates. Creative exploration does not grant execution authority.

## Module interoperability
All organs use **NEXVITA Module Contract (NMC)** with identity, purpose, version, compatibility, JSON-schema inputs/outputs, permissions, dependencies, health signals, failure behavior, evidence, provenance, SHA-256 integrity, and rollback/recovery.

## PoC sequence
0. Research foundation, terminology, NMC, decision log.
1. Immune memory prototype and generational inheritance comparison.
2. Safe Vaccine Factory and independent defense validation.
3. Healthcare sensors, diagnosis, treatment verification, and rollback.
4. Organ failure, isolation, replacement, and redundancy.
5. World exploration, knowledge fusion, hypothesis generation, and innovation.
6. Integrated orchestrator and cross-system tests.

Core experiments:
- Immune Generational Memory Test (generations A/B/C versus non-inheriting controls).
- Immune–Healthcare–Creativity Balance Test.
- Digital Organ Failure & Transplant Test.

Measure detection, false positives, containment, recovery, diagnostic accuracy, side effects, idea usefulness, false blocks, missed risks, downtime, data loss, and regression. Define pass thresholds before experiments. Do not invent results.

## Zero-budget implementation constraints
Use free/open-source tools and GitHub-native workflows: Python, HTML/CSS/JS, SQLite, JSON, JSON Schema, Pytest, Git, SHA-256, Issues, branches, PRs, and bounded Actions. No paid APIs, subscriptions, paid hosting, hosted GPUs, or always-on compute. Local models are optional and require license/hardware checks.

## Intellectual property
Keep authorship attribution: **ALY HUSSEIN ZOPAIR — علي حسين زبير**. Do not add an open-source license without explicit owner decision. Do not claim formal registration or patent rights. A preliminary search surfaced third-party NEXVITA/NexVita marks in healthcare-adjacent classes; the name is not cleared for commercial branding. See `docs/INTELLECTUAL_PROPERTY.md`.

## Continuity protocol
At the beginning of each new task:
1. Read this file, `AGENTS.md`, and the master blueprint.
2. Read the specific subsystem documents and decision log.
3. Identify which decisions are confirmed and which are open.
4. Continue from the repository state; do not reconstruct the vision from chat memory or make the user repeat it.
5. Update this context, the relevant design documents, and decision log whenever a new principle or decision is accepted.

## Canonical documents
- [README](../README.md)
- [Master Blueprint](MASTER_BLUEPRINT.md)
- [Architecture](ARCHITECTURE.md)
- [Immune System](IMMUNE_SYSTEM.md)
- [Healthcare & Regeneration](HEALTHCARE_AND_REGENERATION.md)
- [Intelligence & Evolution](INTELLIGENCE_AND_EVOLUTION.md)
- [PoC & Experiments](POC_AND_EXPERIMENTS.md)
- [Module Contract](MODULE_CONTRACT.md)
- [Decisions & Glossary](DECISIONS_AND_GLOSSARY.md)
- [Intellectual Property](INTELLECTUAL_PROPERTY.md)


## Current implementation state (2026-11-30)

The first executable slice was developed on `poc/digital-resilience-lab` and merged into `main` through PR #1:
https://github.com/zopair/NEXVITA/pull/1

Implemented in this branch:
- Synthetic evidence-gated defensive memory and SHA-256 record integrity.
- Seeded synthetic cohorts and bounded repeated experiments with SHA-256 scenario-manifest digests, known-pattern, benign-lookalike, mutation, and unseen-family groups.
- Local JSONL append-only GDM event ledger with acquisition, revocation, event hash chain, and parent-specific generation snapshots.
- 18 unit tests passed in GitHub Actions: https://github.com/zopair/NEXVITA/actions/runs/46447250824

Important limitations: rule-based detector only; known false positives on benign lookalikes; no generalization to the supplied mutation or unseen-family cohorts; ledger is single-writer and unsigned; no external evidence provenance, real-world monitoring, automated containment, or production remediation. Do not describe the current code as an autonomous living system or a production cybersecurity product.

Continue implementation on the existing feature branch. Preserve main and the full architecture blueprint. The reproducible seeded experiment manifests and controlled synthetic cohorts are implemented in the current PoC. The next technical milestone is independently verifiable evidence provenance and external checkpoint anchoring, followed by bounded healthcare/recovery simulations.


## Repository organization and no-duplication rules (2026-11-30)

- `REPOSITORY_MAP.md` is the authoritative map for directory ownership, canonical documents, and implementation status.
- `AGENTS.md` now requires a repository-wide review before every change: inspect existing files, symbols, tests, workflows, decisions, and references; classify work as implemented/partial/specified/planned/missing; extend canonical owners rather than creating parallel duplicates.
- Each major system and shared section has a `README.md` charter describing purpose, scope, boundaries, canonical references, and status. The docs, source, immune package, tests, examples, and GitHub workflow directories also have ownership charters.
- The four-system vision remains intact. The section charters do not claim implementation.
- Existing immune PoC code remains canonically in `src/nexvita_immune/`; no duplicate copy was created under `systems/digital-immune/`.
- No mass file moves were made. Future relocation requires import, dependency, link, history, and test review.
- New section ownership decision: D-018 in `docs/DECISIONS_AND_GLOSSARY.md`.


## Evidence provenance / checkpoint work in progress (2026-11-30)

A new isolated branch, `poc/evidence-provenance-checkpoints`, was created from the evidence-quality-gate branch. It adds:
- strict evidence provenance records and review-state validation;
- JSON Schemas for evidence records and GDM checkpoint manifests;
- checkpoint generation and exact-ledger verification;
- a verifier for GitHub signed-commit anchors that checks GitHub's signature status, repository/commit URL, expected file path, and exact manifest content.

The work is not yet validated until its GitHub Actions run completes. The helper performs no network access, does not sign commits, does not authenticate reviewers, and does not turn an unsigned ledger into a signed audit log. SHA-256 remains an integrity digest only. Main and the existing PRs remain untouched.


## Completed 50-task engineering batch (2026-11-30)

The evidence provenance and GDM checkpoint foundation has a recorded 50-task execution ledger: [EXECUTION_BATCH_50.md](EXECUTION_BATCH_50.md). PR #3 is draft and targets `poc/evidence-quality-gates`; it is not merged. The latest code/test revision passed the bounded pytest workflow in run #78: https://github.com/zopair/NEXVITA/actions/runs/46465206701. The later task-ledger commit is documentation-only. `main` remains unchanged.



## Trusted reviewer and checkpoint actor authorization (2026-11-30)

The trusted-reviewer authorization increment was developed on `poc/trusted-reviewer-authorization` and is now part of `main` through the consolidated PR #8:
https://github.com/zopair/NEXVITA/pull/4

It extends the canonical provenance module with:
- an externally governed, repository-scoped allowlist of numeric GitHub account IDs for checkpoint commit actors;
- a requirement that GitHub report a valid commit signature and that the API-associated author and committer account IDs match and be allowlisted;
- GitHub PR review attestation verification bound to the complete verified evidence record, reviewer account allowlist, collector account binding, exact PR, record-derived review state, and exact expected commit SHA;
- `contracts/trust-authorization-policy.schema.json`.

GitHub Actions run #104 passed with 86 tests on code/test revision `38761faf6bc5cc7407503de38d7c1be36d9ada2f`:
https://github.com/zopair/NEXVITA/actions/runs/46468292983

These controls do not establish legal identity, organizational independence, or cryptographic key ownership. The trust allowlists must be governed outside the protected system. The helpers perform no network access; callers must supply genuine GitHub API responses obtained over HTTPS. The local ledger remains unsigned and single-writer. PR #4's work is included in `main` through PR #8.



## Healthcare and organ recovery simulation (2026-11-30)

A separate healthcare package was added on branch `poc/healthcare-recovery-simulation` and promoted to `main` through PR #8:
- `src/nexvita_healthcare/simulation.py` handles synthetic observations, differential diagnosis hypotheses, minimum-action recovery planning, snapshot binding, authorization input, postcondition simulation, rollback, and organ replacement.
- `contracts/health-observation.schema.json`, `diagnosis-report.schema.json`, `recovery-plan.schema.json`, and `organ-transplant-receipt.schema.json` define closed data contracts.
- The simulation preserves forensic evidence, requires isolation before transplant, verifies replacement integrity/compatibility/tests, prevents permission expansion, and never restores trust to the compromised component.
- Failed cutover leaves the service in a safe degraded/isolation state. No real system side effects occur.

GitHub Actions run #125 passed with 115 tests:
https://github.com/zopair/NEXVITA/actions/runs/46470369618

This is a deterministic synthetic PoC, not a medical system, clinical diagnostic, production repair tool, package installer, process controller, or live organ replacement engine. The healthcare system remains Partial; all other unimplemented healthcare organs remain Planned.



## Medical history and recovery memory snapshots (2026-11-30)

PR #6, branch `poc/healthcare-medical-history`, added a separate history projection under `src/nexvita_healthcare/history.py`; it is now part of `main` through PR #8. It records synthetic observation, diagnosis, recovery, rollback, transplant, and follow-up metadata in chronological, immutable snapshots. Each event has a SHA-256 chain link; each new snapshot links to the prior snapshot digest. Appending returns a new snapshot without mutating the previous one.

Contract: `contracts/medical-history-snapshot.schema.json`. Tests: `tests/test_healthcare_history.py`.

GitHub Actions run #131 passed with 129 tests:
https://github.com/zopair/NEXVITA/actions/runs/46471018993

This is not a patient record store, authenticated audit system, secure database, or trusted external archive. SHA-256 does not authenticate the event author or prove the event's truth. Persistence, access control, signatures, retention policy, and trusted timestamping remain future work. PR #6's implementation is included in `main` through PR #8.


## Immune-governed healthcare recovery integration (2026-12-01)

PR #7, branch `poc/immune-governed-organ-recovery`, added a small composition layer at `src/nexvita_healthcare/immune_recovery.py`; it is now part of `main` through PR #8. It reuses the canonical `src/nexvita_immune/memory.py` verifier, existing `simulate_organ_transplant`, and existing `src/nexvita_healthcare/history.py`; no parallel GDM, transplant, or history implementation was created.

Before transplant simulation, the adapter requires a non-empty active-defense snapshot with valid canonical records, `validated=true`, intact SHA-256 digests, unique defense IDs, and coverage for each explicitly required threat family. It binds the defense snapshot digest and inherited defense IDs to a transplant receipt, then appends a transplant event referencing that receipt into a new history snapshot. The previous snapshot remains unchanged. Failed cutover retains the inherited defense snapshot and history while leaving the compromised component untrusted and service safely degraded.

Trust limitation: the original record-list adapter verifies the records supplied by its caller but cannot prove that the caller supplied the complete active set or excluded revoked records. It does not authenticate the caller. The ledger-backed follow-on refinement is being developed separately. This remains a deterministic synthetic PoC with no live side effects. The complete healthcare integration is included in `main` through PR #8; CI run #145 passed 136 tests.


## Main-branch consolidation and next refinement (2026-12-01)

PR #8 has been merged into `main` as `6ed6203032880cdbcd3d14c3528af1fbe6f568d6`. It promotes the tested evidence-quality, provenance, trust-authorization, synthetic healthcare/recovery, organ-replacement, medical-history, and immune-governed recovery stack. CI run #145 passed 136 tests: https://github.com/zopair/NEXVITA/actions/runs/46559486935.

The next refinement is in isolated branch `poc/ledger-backed-immune-recovery`: the healthcare adapter will obtain active defenses directly from the canonical GDM ledger, scoped to a named generation, instead of relying only on a caller-supplied record list. The ledger projection verifies the event chain and record digests, excludes globally revoked defenses, and preserves sibling-generation isolation. This new refinement is pending its own CI and PR review.

All implementations remain synthetic research PoCs. The ledger is local, unsigned, and single-writer; SHA-256 is not authentication or proof of event truth. No real patient data or live remediation is used.


## Consolidated main status — 2026-12-01

The complete immune evidence, provenance, trust-authorization, synthetic healthcare/recovery, organ replacement, medical history, and immune-governed recovery stack is now in `main` through PR #8. Merge commit: `6ed6203032880cdbcd3d14c3528af1fbe6f568d6`. Combined CI run #145 passed 136 tests: https://github.com/zopair/NEXVITA/actions/runs/46559486935.

The next refinement, isolated on `poc/ledger-backed-immune-recovery`, obtains active defenses directly from the canonical GDM ledger for a named generation. It filters global revocations and sibling-generation defenses, and fails closed if ledger integrity verification fails. This refinement is pending its own CI/PR and is not yet part of `main`.


## Ledger-backed GDM recovery refinement — pending branch

The isolated branch `poc/ledger-backed-immune-recovery` adds a generation-scoped active-defense projection to the existing ledger, excludes globally revoked defenses, checks sibling-generation isolation, and revalidates active record digests. The healthcare adapter now has a ledger-backed entry point that obtains this projection directly. Its transplant receipt binds the selected generation and verified ledger-head digest, and the medical-history event references that receipt. This refinement is awaiting CI and PR review; it is not yet part of `main`.

## Latest main update — ledger-backed GDM recovery

PR #9 is merged into `main` as `1be06be8a422cf9c9b98ea077159719350aa04b0`. GitHub Actions run #146 passed 141 tests: https://github.com/zopair/NEXVITA/actions/runs/46560424916.

The canonical ledger now provides `active_defense_snapshot_for_generation(generation)`, which reads and verifies one exact ledger event list, replays the requested generation's active defenses, excludes globally revoked records and sibling-only defenses, and returns the ledger-head digest from the same read. The healthcare entry point `simulate_immune_governed_transplant_from_ledger(...)` uses this snapshot. The transplant receipt binds the selected generation and ledger-head digest, and the immutable medical-history event references the receipt.

This remains a local unsigned single-writer PoC. SHA-256 is integrity/tamper evidence, not authentication, trusted time, or proof of event truth. All scenarios remain synthetic; no real patient data or live remediation is used.


## Semantic GDM ledger verification — latest main update

PR #11 is merged into `main` as `8ada77ae386c45edc959a125f1ad71403d018e88`. GitHub Actions run #148 passed 144 tests: https://github.com/zopair/NEXVITA/actions/runs/46560879807.

The canonical GDM ledger now validates event semantics as well as hash-chain integrity: event and payload shapes, recognized event types, generation parent links, defense acquisition identity/digest, and valid revocation references. During replay it recomputes the parent's active defense set and state digest, rejecting sibling-defense injection and inconsistent lineage even if an attacker recomputes the outer event hashes. This still does not authenticate the writer or prevent a fully forged but internally consistent replacement ledger.


## Immune maturity readiness gate — merged into main

The isolated branch `poc/immune-maturity-gate` adds an advisory capability-readiness assessment over a verified GDM generation snapshot. Fixed evidence thresholds rise with risk tier; every required threat family must have an active validated defense, and requested permissions must remain within a separately supplied ceiling. The report binds to the ledger head. It never authorizes execution and always requires separate approval. CI/PR review is pending.


## Immune maturity readiness gate — pending branch

The isolated branch `poc/immune-maturity-gate` adds an advisory capability-readiness assessment over a verified GDM generation snapshot. Fixed evidence thresholds rise with risk tier; every required threat family must have an active validated defense, and requested permissions must remain within a separately supplied ceiling. The report binds to the ledger head. It never authorizes execution and always requires separate approval. CI/PR review is pending.


## Immune vaccine factory and maturity gate — latest main state

The synthetic vaccine challenge factory is merged through PR #13; CI run #149 passed 148 tests. It creates deterministic synthetic challenge batches with hard negatives, variants, and unseen-family cases but cannot approve or admit defenses.

The Immune Maturity Engine is merged through PR #14 as `7481ebe4ad623564f155947756632eb1eb7dd59e`; CI run #150 passed 155 tests. It assesses risk-tiered evidence coverage and permission ceilings against a verified GDM generation snapshot. It always requires separate approval and never authorizes execution. The permission ceiling remains externally governed input and is not authenticated by the PoC.


## GitHub-reviewed promotion gate — merged into main

The isolated `poc/github-reviewed-promotion-gate` branch adds a narrow Evidence & Governance Center slice. It binds a ready maturity report to its provenance digest and an allowlisted GitHub PR approval on the exact commit. The reviewer must be distinct from the collector. A successful attestation authorizes promotion review only; it never permits execution or deployment. GitHub account attribution does not prove legal identity or organizational independence. CI/PR review is pending.


## Evidence & Governance Center — promotion review gate merged

PR #16 is merged into `main` as `77c894ea1d0c9ee217af3b438d8f3cb00e5b51c6`. GitHub Actions run #152 passed 163 tests: https://github.com/zopair/NEXVITA/actions/runs/46562347880.

The new `src/nexvita_governance/promotion.py` composes the canonical maturity report, evidence provenance, and GitHub review verifier. It requires an accepted evidence record bound to the exact maturity report digest and an allowlisted reviewer distinct from the collector, with approval attached to the exact repository, PR, and commit. The result authorizes promotion review only; it never executes or deploys a capability. GitHub account attribution does not prove legal identity or organizational independence.


## NEXVITA Module Contract validator — pending branch

The isolated `poc/module-contract-validator` branch adds the machine-readable module manifest schema and a standard-library-only static validator. It checks interface declarations, version compatibility, dependency integrity, evidence, artifact hashes, lineage, and permissions against a supplied ceiling. It does not import or execute modules. The permission ceiling and dependency inventory remain trusted caller inputs. CI/PR review is pending.


## NEXVITA Module Contract validator — merged into main

PR #18 is merged into `main` as `aa4a592a3bcd4c2cbe490e1e7e1e8eb1ef113a53`. GitHub Actions run #154 passed 175 tests: https://github.com/zopair/NEXVITA/actions/runs/46563086130.

The governance package now contains a static NMC manifest validator and the canonical `contracts/module-contract.schema.json`. It checks module identity, version and runtime compatibility, schema references, dependency version and artifact digests, evidence status, artifact integrity, lineage, and requested permissions against a supplied ceiling. It never imports or executes modules. Permission ceilings and dependency inventories remain caller-supplied policy inputs and are not authenticated by the PoC.


## Integrated module promotion bundle — pending branch

The isolated `poc/module-promotion-bundle-gate` branch composes the NMC validator, maturity report, actual artifact digest, accepted evidence provenance, and allowlisted GitHub review. It binds the exact module manifest, artifact, and maturity report digests into one promotion bundle. The module ID must match the maturity capability ID; the lifecycle status must be validated or approved; and the reviewer must be distinct from the collector and approve the exact commit. The result still authorizes promotion review only, never execution. CI/PR review is pending.


## Integrated module promotion bundle — merged into main

PR #20 is merged into `main` as `ac4f2d32262e2f0858911f385dfa91b552cf3272`. GitHub Actions run #156 passed 182 tests: https://github.com/zopair/NEXVITA/actions/runs/46563743469.

The governance package now verifies the complete promotion bundle: static module contract, module artifact SHA-256, matching GDM maturity report, accepted provenance, and allowlisted GitHub review on the exact commit. It rejects mismatched module/capability IDs, non-validated lifecycle states, artifact digest mismatches, and evidence records that do not bind the combined bundle. Approval remains promotion-review-only; no runtime activation or execution is implemented.
