# NEXVITA Repository Map & Section Charter

**Status:** Living repository structure; current implementation remains a research PoC.  
**Authority:** This file defines where work belongs. The subsystem specifications remain the canonical source for technical behavior.

## 1. Organization rules

1. One capability has one canonical implementation and one canonical specification.
2. Directory README files are navigation and ownership charters, not alternate specifications.
3. Before adding a file, search the repository for an existing equivalent, owner, interface, test, and decision.
4. Extend the current owner when the responsibility is the same. Split a module only when a real boundary exists and the change can be tested.
5. Keep the full four-system vision visible even while only one subsystem has executable code.
6. Do not move or rename existing files merely to make the tree look tidy. Relocation requires dependency, import, link, history, and test review.
7. Mark every section as **Implemented**, **Partial**, **Planned**, or **Research-only**. A folder or README is not evidence that a capability exists.
8. Generated results belong in local/CI artifacts unless a small, intentional, reviewable evidence file is needed in Git.
9. No paid services, runtime subscriptions, paid hosting, or hosted GPU dependencies.

## 2. Top-level map

```text
NEXVITA/
├── AGENTS.md                  # Mandatory agent rules and review protocol
├── README.md                  # Public project entry point
├── llms.txt                   # Machine-readable project index for AI agents
├── REPRODUCIBILITY.md         # Three commands that regenerate the reported results
├── CITATION.cff               # Citation metadata for the project and its author
├── LICENSE                    # Proprietary notice: all rights reserved
├── LICENSING.md               # Commercial and evaluation license routes
├── NOTICE                     # Authorship, license state and third-party attribution
├── SECURITY.md                # How to report a vulnerability and what is out of scope
├── RELEASE_READINESS.md       # Release evidence, scope, and acceptance checklist
├── assets/                    # Original project presentation assets
│   ├── nexvita-banner.svg     # README banner (hand-authored SVG, no generated imagery)
│   ├── diagrams/              # Editable architecture and validation SVGs
│   └── promo/                 # Short conceptual videos (not implementation evidence)
├── scripts/                   # Repository checks; standard library only
│   ├── verify_presentation.py # Banner, citation, link and version checks
│   ├── generate_sbom.py       # CycloneDX 1.5 bill of materials
│   └── release_checksums.py   # SHA-256 checksums for the released artifacts
├── REPOSITORY_MAP.md          # This map: ownership, status, and file placement
├── FEATURES.md                # Linux runtime immunity tool: feature register with evidence and limits
├── ARCHITECTURE.md            # Linux runtime immunity tool: components, cycle, diagrams
├── PROJECT_STRUCTURE.md       # Linux runtime immunity tool: file map and change routing
├── EXPERIMENTAL_RESULTS.md    # Linux runtime immunity tool: measured results
├── USER_GUIDE.md              # Linux runtime immunity tool: install, use, read, stop, troubleshoot
├── POC_QUICKSTART.md          # Shortest path to a running proof
├── systems/                   # The four major systems and their section charters
│   ├── README.md
│   ├── intelligence-creativity/
│   ├── digital-immune/
│   ├── digital-healthcare/
│   └── evolution-governance/
├── core/
│   └── unified-orchestrator/  # Cross-system coordination boundary
├── contracts/                 # Shared module contracts and schemas
├── research/                  # Research questions, prior art, evidence reviews
├── experiments/               # Reproducible experiment definitions and protocols
├── interfaces/                 # Future UI/API adapters; not system logic
├── src/
│   ├── README.md
│   ├── nexvita_immune/        # Canonical immune/GDM PoC
│   │   └── README.md
│   ├── nexvita_healthcare/    # Synthetic diagnostics, recovery, history, immune integration
│   └── nexvita_governance/    # Review-backed, non-executing promotion authorization
├── tests/                      # Automated tests; mirror implementation boundaries
│   └── README.md
├── examples/                   # Runnable, bounded demonstrations
│   └── README.md
├── docs/                       # Canonical docs and static project showcase
│   ├── index.html              # Static visual project introduction (not an operations UI)
│   └── README.md
├── artifacts/                  # Generated local/CI outputs; do not commit bulk outputs
├── reports/                    # Reviewed experiment/implementation reports committed in Git
├── .github/
│   ├── README.md
│   └── workflows/
│       ├── README.md
│       ├── ci.yml             # Tests, presentation checks, benchmark, SBOM and checksums
│       ├── g2-execution-safety-gate.yml
│       └── immune-poc-tests.yml
├── pyproject.toml              # Python package and test configuration
└── .gitignore
```

## 3. Section definitions and ownership

| Section | Responsibility | Canonical reference | Current state |
|---|---|---|---|
| Intelligence & Creativity | World exploration, self-discovery, knowledge fusion, imagination, innovation, capability discovery, experiment lab | `docs/INTELLIGENCE_AND_EVOLUTION.md`, `docs/MASTER_BLUEPRINT.md` | Partial; evidence fusion, self-discovery, and reproducible experiment protocol builder implemented; other organs remain planned |
| Digital Immune System | Immune core, threat detection, vaccine factory, GDM, immune maturity, IIBE | `docs/IMMUNE_SYSTEM.md`; PoC specification in `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` | Partial; rule-based GDM, maturity gate, and review-only IIBE assessment |
| Digital Healthcare | Sensors, diagnostics, physician, pharmacist, treatment, recovery, history, staged organ replacement | `docs/HEALTHCARE_AND_REGENERATION.md` | Partial; synthetic diagnostics, GDM-governed recovery, hash-chained history, and staged transplant simulation |
| Evolution & Governance | Capability lifecycle, generation management, evidence, approvals, audit, rollback | `docs/INTELLIGENCE_AND_EVOLUTION.md`, `docs/ARCHITECTURE.md` | Partial: proposal factory, NMC validation, successor inheritance planning, and review-only promotion authorization; runtime activation not implemented |
| Unified Orchestrator | Coordinate the four systems without bypassing immune or governance gates | `docs/ARCHITECTURE.md`, `core/unified-orchestrator/README.md` | Partial; deterministic non-executing workflow planner |
| Contracts | Module identity, schemas, permissions, dependencies, evidence, compatibility, recovery | `docs/MODULE_CONTRACT.md` | Partial: NMC manifest schema and static validator merged; promotion authorization remains review-only |
| Research | Scientific background, prior art, assumptions, hypotheses, sponsorship evidence | `docs/MASTER_BLUEPRINT.md`, `docs/SPONSORSHIP_AND_IMPACT_STRATEGY.md` | Research documentation |
| Experiments | Protocols, controls, datasets, metrics, reproducibility, result interpretation | `docs/POC_AND_EXPERIMENTS.md`, `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` | Immune-memory synthetic experiment partial |
| Interfaces | User-facing research UI and API adapters; must not own domain rules | Contract and subsystem docs | Not implemented |
| Artifacts | Generated reports, manifests, logs, and experiment outputs | Each experiment's protocol | Generated locally/CI; no bulk artifacts committed |
| Reports | Small reviewed implementation/experiment reports that must live in Git (environment, commands, measured results, limits) | `reports/IMMUNE_RUNTIME_POC_LINUX.md` | Partial: one runtime PoC report |

## 4. Existing canonical documents

- `README.md` — public overview and status.
- `llms.txt` — machine-readable index: what the project is, where the core lives, which contracts exist, the proof limits, and how to run the test.
- `REPRODUCIBILITY.md` — the three commands that regenerate the reported results.
- `CITATION.cff` — citation metadata; `NOTICE` — authorship, license state and attribution; `SECURITY.md` — vulnerability reporting and out-of-scope limits.
- `LICENSE` and `LICENSING.md` — the proprietary notice and the commercial and evaluation routes.
- `CHANGELOG.md` — released history; `CONTRIBUTING.md` — test, evidence and contribution rules.
- `sbom/` — CycloneDX bill of materials; `release/SHA256SUMS` — checksums for the released artifacts.
- `AGENTS.md` — mandatory instructions for AI agents and contributors.
- `docs/PROJECT_CONTEXT.md` — continuity and current implementation facts.
- `docs/MASTER_BLUEPRINT.md` — complete vision and system model.
- `docs/ARCHITECTURE.md` — system boundaries and cross-system flows.
- `docs/IMMUNE_SYSTEM.md` — immune architecture and GDM principles.
- `docs/HEALTHCARE_AND_REGENERATION.md` — healthcare, treatment, and organ replacement.
- `docs/INTELLIGENCE_AND_EVOLUTION.md` — intelligence, creativity, and evolution.
- `docs/MODULE_CONTRACT.md` — shared module contract.
- `contracts/evidence-provenance.schema.json` — evidence provenance record schema.
- `contracts/gdm-checkpoint.schema.json` — GDM checkpoint manifest schema.
- `contracts/trust-authorization-policy.schema.json` — externally governed GitHub account allowlists.
- `contracts/immune-maturity-report.schema.json` — non-executing capability readiness report.
- `contracts/health-observation.schema.json`, `diagnosis-report.schema.json`, `recovery-plan.schema.json`, `organ-transplant-receipt.schema.json`, `medical-history-snapshot.schema.json`, and `immune-governed-transplant-receipt.schema.json` — healthcare simulation, history, and immune-recovery contracts.
- `docs/POC_AND_EXPERIMENTS.md` — research sequence and experiments.
- `docs/DECISIONS_AND_GLOSSARY.md` — confirmed decisions and terms.
- `docs/INTELLECTUAL_PROPERTY.md` — authorship, disclosure, and IP boundaries.
- `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` — current executable PoC specification.
- `docs/IMPLEMENTATION_STATUS.md` — verified implementation and test status.
- `docs/EXECUTION_BATCH_50.md` — evidence-backed record of the completed 50-task engineering batch.
- `docs/SPONSORSHIP_AND_IMPACT_STRATEGY.md` — sponsor-readiness research.
- `POC_QUICKSTART.md` — run the current local PoC.
- `reports/IMMUNE_RUNTIME_POC_LINUX.md` — Linux/Python environment, commands, measured test counts, scenario results, performance, evidence files, and limits for the runtime integrity self-healing PoC.
- `reports/LINUX_RUNTIME_IMMUNITY_POC.md` — the process-level runtime immunity report, with one recorded JSON run beside it in `reports/linux-runtime-immunity-run.json`.
- `reports/LINUX_RUNTIME_IMMUNITY_TOOL.md` — the runtime immunity tool delivery report (branch `poc/linux-runtime-immune-tool-v1`), with the committed experiment run in `reports/operational-immunity-experiment.json`.
- `FEATURES.md`, `ARCHITECTURE.md`, `PROJECT_STRUCTURE.md`, `EXPERIMENTAL_RESULTS.md`, `USER_GUIDE.md` — the tool's own register, architecture, structure, results and user guide. The repository-wide map stays here; these pages describe only the tool.

Do not create a second master blueprint, a second immune specification, or a duplicate implementation-status file. Update the canonical owner.

## 5. Current code ownership

- `src/nexvita_immune/memory.py`: synthetic threat/defense records, validation, integrity, and in-memory defense inheritance.
- `src/nexvita_immune/ledger.py`: local append-only GDM event ledger with semantic event validation, generation lineage verification, revocation-aware atomic snapshots, and ledger-head digests.
- `src/nexvita_immune/provenance.py`: evidence provenance records, local checkpoint manifests, allowlisted GitHub commit-actor verification, and GitHub PR review attestation verification.
- `src/nexvita_immune/experiment.py`: seeded synthetic cohorts, repeated experiment summaries, and deterministic synthetic vaccine challenge batches.
- `src/nexvita_immune/maturity.py`: risk-tiered, non-executing capability readiness assessment bound to a verified GDM generation snapshot.
- `src/nexvita_immune/runtime_baseline.py`: scope-relative path safety, SHA-256 file hashing, sealed golden baseline manifest, and independent clean copy for the runtime integrity PoC.
- `src/nexvita_immune/runtime_monitor.py`: read-only integrity scan for modified, deleted, added, and permission-changed files, confirmed by a second hash pass.
- `src/nexvita_immune/runtime_quarantine.py`: evidence-preserving quarantine vault with a hash-chained append-only evidence log.
- `src/nexvita_immune/runtime_healing.py`: verified restore from the clean copy through a temporary write and an atomic replace.
- `src/nexvita_immune/runtime_immunity.py`: immunity report assembly/validation and the end-to-end detect/quarantine/restore/verify cycle.
- `tests/test_runtime_self_healing.py`: sandboxed tests for the runtime integrity cycle.
- `examples/run_immune_runtime_scenario.py`: runnable end-to-end runtime integrity scenario.
- `src/nexvita_immune/linux_env.py`: read-only Linux environment inspection with evidence-backed classification and stated limits.
- `src/nexvita_immune/runtime_agent.py`: synthetic supervised agent process (policy, state, atomic heartbeat, health check, fault switches).
- `src/nexvita_immune/runtime_supervisor.py`: process identity (pid + kernel start time + boot id), start/stop/restart, child resource ceilings, restart guard, orphan detection.
- `src/nexvita_immune/runtime_health.py`: heartbeat freshness and advance, observation window, separate-process health check.
- `src/nexvita_immune/runtime_process_immunity.py`: runtime detection, process evidence, containment, restore-before-restart gating, recovery verdicts.
- `src/nexvita_immune/runtime_scenarios.py`: the F01-F16 fault matrix with expected versus actual results.
- `src/nexvita_immune/runtime_report.py`: JSON run report and its validation.
- `tests/test_linux_runtime_immunity.py`: sandboxed tests for the process-level runtime immunity cycle.
- `examples/run_linux_runtime_immune_poc.py`: runnable end-to-end runtime immunity run.
- `src/nexvita_healthcare/simulation.py`: synthetic health diagnostics, snapshot-bound recovery, and organ-replacement simulation; no live side effects.
- `src/nexvita_healthcare/history.py`: immutable synthetic medical/recovery history snapshots with event and snapshot hash chaining.
- `src/nexvita_healthcare/immune_recovery.py`: ledger-backed transplant gate that binds the selected generation and ledger head to a receipt and immutable history event.
- `src/nexvita_governance/promotion.py`: promotion-only authorization composing module contract, artifact, maturity, provenance, and allowlisted GitHub review gates.
- `src/nexvita_governance/module_contract.py`: static NMC manifest, compatibility, dependency, evidence, lineage, and permission-ceiling validator.
- `tests/test_immune_memory.py`, `tests/test_ledger.py`, `tests/test_experiment.py`, `tests/test_provenance.py`, `tests/test_healthcare.py`, `tests/test_healthcare_history.py`, `tests/test_immune_recovery.py`, `tests/test_maturity.py`, `tests/test_governance_promotion.py`, `tests/test_module_contract.py`, and `tests/test_module_promotion.py`: tests for the corresponding code and trust boundaries.
- `examples/run_generation_demo.py`: runnable experiment entry point.
- `.github/workflows/immune-poc-tests.yml`: bounded CI test workflow.

These paths are the existing implementation. The new system folders do not replace them and must not receive duplicate copies of their code.

## 6. Rules for future structural changes

A file move, package split, or new subsystem is allowed only after:
- locating all existing implementations, references, imports, tests, and docs;
- explaining the responsibility boundary and why current ownership is insufficient;
- defining migration steps and compatibility impact;
- moving rather than copying when the same implementation is relocated;
- updating all links and imports in the same reviewable change;
- running relevant tests and checking GitHub Actions;
- updating this map and the implementation status.

Prefer incremental organization. Do not create speculative code packages for every concept. Section charters may exist before implementation so the full vision has a clear home, but must explicitly state that the capability is planned.

## 7. Authorship

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

- `src/nexvita_immune/ledger.py`: local append-only GDM event ledger with semantic event validation, generation lineage verification, revocation-aware atomic snapshots, and ledger-head digests.
- `src/nexvita_healthcare/immune_recovery.py`: ledger-backed transplant gate that binds the selected generation and ledger head to a receipt and immutable history event.
- `src/nexvita_governance/promotion.py`: promotion-only authorization requiring content-addressed maturity evidence and an allowlisted GitHub review of the exact commit.

- `src/nexvita_immune/experiment.py`: seeded synthetic cohorts, repeated experiment summaries, and deterministic synthetic vaccine challenge batches.
- `src/nexvita_immune/maturity.py`: risk-tiered, non-executing capability readiness assessment bound to a verified GDM generation snapshot.
- `src/nexvita_immune/runtime_baseline.py`: scope-relative path safety, SHA-256 file hashing, sealed golden baseline manifest, and independent clean copy for the runtime integrity PoC.
- `src/nexvita_immune/runtime_monitor.py`: read-only integrity scan for modified, deleted, added, and permission-changed files, confirmed by a second hash pass.
- `src/nexvita_immune/runtime_quarantine.py`: evidence-preserving quarantine vault with a hash-chained append-only evidence log.
- `src/nexvita_immune/runtime_healing.py`: verified restore from the clean copy through a temporary write and an atomic replace.
- `src/nexvita_immune/runtime_immunity.py`: immunity report assembly/validation and the end-to-end detect/quarantine/restore/verify cycle.
- `tests/test_runtime_self_healing.py`: sandboxed tests for the runtime integrity cycle.
- `examples/run_immune_runtime_scenario.py`: runnable end-to-end runtime integrity scenario.
- `src/nexvita_immune/linux_env.py`: read-only Linux environment inspection with evidence-backed classification and stated limits.
- `src/nexvita_immune/runtime_agent.py`: synthetic supervised agent process (policy, state, atomic heartbeat, health check, fault switches).
- `src/nexvita_immune/runtime_supervisor.py`: process identity (pid + kernel start time + boot id), start/stop/restart, child resource ceilings, restart guard, orphan detection.
- `src/nexvita_immune/runtime_health.py`: heartbeat freshness and advance, observation window, separate-process health check.
- `src/nexvita_immune/runtime_process_immunity.py`: runtime detection, process evidence, containment, restore-before-restart gating, recovery verdicts.
- `src/nexvita_immune/runtime_scenarios.py`: the F01-F16 fault matrix with expected versus actual results.
- `src/nexvita_immune/runtime_report.py`: JSON run report and its validation.
- `tests/test_linux_runtime_immunity.py`: sandboxed tests for the process-level runtime immunity cycle.
- `examples/run_linux_runtime_immune_poc.py`: runnable end-to-end runtime immunity run.


## Generation 2 Execution Safety Gate (isolated branch)
- `src/nexvita/`: G2 decision gate, separate from existing immune and healthcare packages.
- `src/nexvita/core/`: diagnosis, safe decision gate, functional verifier, SQLite evidence vault.
- `src/nexvita/integrations/`: advisory Agent wrapper and JSON abstention serializer; no network transport.
- `schemas/execution_safety_gate.sql`: trials/incidents/diagnoses/decisions/verifications/memory/evidence schema.
- `benchmarks/run_experiment.py`: paired-seed four-arm synthetic comparison.
- `docs/THREAT_MODEL.md`: G2 trust and bypass limits; `docs/archive/generation-1-index.md`: non-destructive G1 index.
