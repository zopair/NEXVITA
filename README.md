# NEXVITA
### Living Intelligence Architecture

<p align="center">
  <strong>A research architecture for digital intelligence, immunity, healthcare, and governed evolution.</strong><br>
  <em>Inspired by living systems. Specified and evaluated through engineering evidence.</em>
</p>

<p align="center">
  <img alt="Research PoC" src="https://img.shields.io/badge/status-research%20PoC-64748b">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776ab">
  <img alt="Zero runtime dependencies" src="https://img.shields.io/badge/runtime%20dependencies-zero-15803d">
  <a href="https://github.com/zopair/NEXVITA/actions/workflows/immune-poc-tests.yml"><img alt="CI status" src="https://github.com/zopair/NEXVITA/actions/workflows/immune-poc-tests.yml/badge.svg?branch=main"></a>
  <img alt="Proprietary research materials" src="https://img.shields.io/badge/license-no%20public%20license-8b5cf6">
</p>

<p align="center">
  <a href="https://zopair.github.io/NEXVITA/">Project website (publication pending)</a> ·
  <a href="POC_QUICKSTART.md">Quick start</a> ·
  <a href="ARCHITECTURE.md">Runtime architecture</a> ·
  <a href="docs/MASTER_BLUEPRINT.md">Master blueprint</a> ·
  <a href="docs/IMPLEMENTATION_STATUS.md">Implementation status</a>
</p>

**Original Project Concept, Architecture & Direction:**  
**ALY HUSSEIN ZOPAIR — علي حسين زبير**

> **Project status:** Research programme and Proof of Concept (PoC). NEXVITA is an integrated research vision with selected implemented, tested, and simulated components. It is not a complete autonomous system, a production security product, a medical system, or a biologically equivalent entity.

---

## Executive overview

NEXVITA investigates whether principles inspired by living systems can inform a coordinated digital architecture for intelligence, immunity, healthcare, regeneration, and governed evolution.

The design is organized into four cooperating systems and a coordinating orchestrator. The orchestrator coordinates work; it does not override immune controls or governance approval. Each capability must have a declared scope, permission boundary, evidence trail, and maturity state.

![NEXVITA four-system architecture](assets/diagrams/nexvita-architecture.svg)

| System | Responsibility | Current maturity |
|---|---|---|
| **Intelligence & Creativity** | Exploration, knowledge fusion, self-discovery, hypothesis generation, and bounded experiments | Partial PoC components; no general autonomous intelligence |
| **Digital Immune System** | Detection, evidence, containment, recovery, defensive memory, and maturity assessment | Multiple PoC components; Linux runtime immunity is the most complete runnable slice |
| **Digital Healthcare** | Health observations, diagnosis, treatment planning, recovery verification, history, and organ replacement | Synthetic/simulation components; no real production treatment |
| **Evolution & Governance** | Capability lifecycle, contracts, evidence review, compatibility, approvals, lineage, and rollback planning | Partial governance and orchestration components; runtime promotion remains gated |

## The executable slice: Linux runtime immunity

The most complete runnable slice is the nexvita-immune CLI. It supervises a synthetic process that it starts itself and manages an explicit workspace. It does **not** claim to supervise arbitrary host services.

![Bounded runtime recovery cycle](assets/diagrams/runtime-recovery-cycle.svg)

1. Detect a defined integrity or health fault.
2. Preserve incident evidence before repair.
3. Contain only the process created and registered by the tool.
4. Restore from a clean copy that still matches the trusted baseline.
5. Verify repaired files and policy.
6. Restart within a bounded attempt budget.
7. Confirm the new process identity and post-restart health.
8. Write a structured incident report.

### Quick start

Requirements: Python 3.10+ and Linux. The runtime package declares no third-party runtime dependencies.

Run directly from the source tree:

~~~bash
git clone https://github.com/zopair/NEXVITA.git
cd NEXVITA

PYTHONPATH=src python -m nexvita_immune.cli doctor
PYTHONPATH=src python -m nexvita_immune.cli init --workspace /tmp/nexvita-demo
PYTHONPATH=src python -m nexvita_immune.cli run --workspace /tmp/nexvita-demo --fault policy_modified
PYTHONPATH=src python -m nexvita_immune.cli report --workspace /tmp/nexvita-demo
PYTHONPATH=src python -m nexvita_immune.cli stop --workspace /tmp/nexvita-demo
~~~

See [USER_GUIDE.md](USER_GUIDE.md) for installation, all commands, exit codes, report interpretation, and troubleshooting.

### CLI commands

| Command | Purpose |
|---|---|
| doctor | Inspect the environment and report unsupported capabilities |
| init | Create a bounded workspace, baseline, and verified clean copy |
| inspect | Inspect configuration, hashes, evidence chain, and incidents |
| run | Execute one bounded immunity cycle |
| status | Read current process and incident state |
| test | Run the fault-scenario matrix or a selected subset |
| report | Produce/read structured incident evidence |
| stop | Stop only a process created and registered by this tool |

## Validation record

The independent Linux runtime campaign was executed in an **unprivileged Linux container**, not on a full Linux host. Host-specific validation remains **NOT EXECUTED**.

![Reconciled validation summary](assets/diagrams/validation-summary.svg)

| Measure | Reconciled campaign record |
|---|---:|
| Scenarios | 21 |
| Total trials | 475 |
| Fault trials | 395 |
| Fault incidents | 475 |
| Fault incidents detected | 475 / 475 |
| Clean trials | 40 |
| False alarms on clean trials | 0 / 40 |
| Hosted test suite | 379 passed, 0 failed in PR validation run #186 |

### Detection latency — corrected statistical units

| Unit of analysis | n | Mean | 95% interval |
|---|---:|---:|---:|
| First detection per fault trial | 395 | **0.648 ms** | 0.633–0.662 ms |
| Every fault incident | 475 | **0.676 ms** | 0.660–0.692 ms, Trial-ID cluster bootstrap |

The incident-level interval uses 10,000 cluster-bootstrap resamples over Trial IDs with seed 20261217. The previously published **0.813 ms / n=425** figure was not reproduced and is withdrawn: it came from the first partial evidence bundle and was incorrectly labelled as the full campaign.

- [Statistical reconciliation](reports/STATISTICAL_RECONCILIATION.md)
- [Machine-readable reconciliation](research/evidence/statistical-reconciliation-2026-12-17.json)
- [Technical evidence attestation](docs/RELEASE_ATTESTATION.md)
- [Portable runtime validation](PORTABLE_RUNTIME_VALIDATION.md)
- [Host validation status](LINUX_HOST_RESULTS.md)
- [Evidence and reproducibility](EVIDENCE_AND_REPRODUCIBILITY.md)

## Evidence boundaries

### Demonstrated in the recorded container environment

- Process identity checks use PID, process start time, boot ID, and run identity; pidfd signalling is used where available.
- Evidence is captured before repair and verified through a hash chain.
- A corrupted clean copy or tampered evidence chain blocks recovery.
- Restart success requires post-restart health checks; restart attempts are bounded.
- The recorded campaign reports 475/475 fault incidents detected and no false alarms in 40 clean trials.
- The repository includes an evidence verifier for committed evidence bundles.

### Not demonstrated

- Protection of a real Linux host or production service.
- Supervision of arbitrary third-party processes.
- Resistance to an attacker controlling the same Unix account and writable trust files.
- Kernel-level integrity, privileged operations, systemd service management, boot persistence, or firewall control.
- Machine-learning detection or adaptive diagnosis in the runtime immunity tool.
- Host-wide validation: **NOT EXECUTED**.
- Production readiness or any security guarantee.

All measurements are specific to the recorded container, synthetic agent, observation window, and protocol. They are not a general performance benchmark. The campaign's statistical record is documented in the repository; this README does not claim an independent re-execution of every raw trial.

## Architecture, documentation & evidence

| Resource | Purpose |
|---|---|
| [Project website](https://zopair.github.io/NEXVITA/) | Static visual introduction; publication is pending Pages activation |
| [Master blueprint](docs/MASTER_BLUEPRINT.md) | Full four-system research vision |
| [System architecture](docs/ARCHITECTURE.md) | Cross-system boundaries and workflows |
| [Runtime tool architecture](ARCHITECTURE.md) | Components and process-level recovery sequence |
| [Feature register](FEATURES.md) | Feature-by-feature implementation status and evidence |
| [User guide](USER_GUIDE.md) | CLI operation, reports, and troubleshooting |
| [Quick start](POC_QUICKSTART.md) | Short path to runnable PoCs |
| [Implementation status](docs/IMPLEMENTATION_STATUS.md) | Consolidated current-state register |
| [Claims and limitations](CLAIMS_AND_LIMITATIONS.md) | Evidence-bounded claims |
| [Threat model](THREAT_MODEL.md) | Threat assumptions and trust boundaries |
| [Intellectual property](docs/INTELLECTUAL_PROPERTY.md) | Authorship, disclosure, and licensing position |
| [Copyright notice](COPYRIGHT.md) | Rights notice for original project materials |
| [Third-party notices](THIRD_PARTY_NOTICES.md) | Declared build/test/runtime dependency position |
| [Citation metadata](CITATION.cff) | How to cite this research software |
| [Release readiness](RELEASE_READINESS.md) | Release scope and outstanding publication gate |
| [Repository map](REPOSITORY_MAP.md) | Directory ownership and navigation |
| [Research changelog](RESEARCH_CHANGELOG.md) | Research and validation history |

## Concept videos

Four short videos introduce the project vision. They are conceptual illustrations, not evidence that every depicted capability exists.

- [NEXVITA introduction](assets/promo/nexvita-intro-10s.mp4)
- [Intelligence and evolution](assets/promo/nexvita-self-evolution-10s.mp4)
- [Digital immunity and regeneration](assets/promo/nexvita-digital-immunity-10s.mp4)
- [Living architecture](assets/promo/nexvita-living-architecture-10s.mp4)

## Engineering principles

- **Evidence before trust:** distinguish proposals, simulations, implementation, tests, and independent validation.
- **Immunity before evolution:** capability promotion must not bypass defensive readiness.
- **Minimum necessary intervention:** diagnose a bounded fault and apply the smallest authorized recovery action.
- **Creative freedom / controlled execution:** exploration does not imply execution authority.
- **Survive component loss:** preserve evidence and make replacement/rollback explicit.
- **Zero-budget PoC:** no paid APIs, hosted GPUs, or runtime subscriptions; keep workflows bounded.

## Proof of Concept & Enterprise Customization Readiness

**Ready for:** technical review, reproducible PoC evaluation, architecture discussion, and scoped enterprise customization planning.

**Not ready for:** production deployment, unattended host protection, autonomous biological-like operation, or regulated healthcare use.

A production engagement would require a customer-specific threat model, independently protected trust anchors, service-manager integration, real workload validation, evidence retention policy, performance testing, operational rollback, and independent security review. These are outside the current PoC.

## Intellectual property, licensing & certification status

Original project concept, architecture, and direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

The repository grants **no project-wide open-source license**. No LICENSE file is provided by design, consistent with the documented IP decision. Public GitHub visibility is not permission to copy, redistribute, modify, or commercially use original NEXVITA materials. Third-party components retain their own licenses and notices. See [docs/INTELLECTUAL_PROPERTY.md](docs/INTELLECTUAL_PROPERTY.md).

NEXVITA does not claim third-party security certification, medical approval, patent grant, trademark clearance, or independent laboratory certification. The repository provides technical records and test evidence only; these are not formal certifications.

---

<p align="center">
  <strong>NEXVITA — Living Intelligence Architecture</strong><br>
  <sub>Research blueprint · Evidence-bounded PoCs · ALY HUSSEIN ZOPAIR — علي حسين زبير</sub>
</p>
