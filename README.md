# NEXVITA
### Living Intelligence Architecture

<p align="center">
  <strong>A research architecture for digital intelligence, immunity, healthcare, and governed evolution.</strong><br>
  <em>Inspired by living systems. Specified and evaluated through engineering evidence.</em>
</p>

<p align="center">
  <img alt="Research PoC" src="https://img.shields.io/badge/status-research%20PoC-64748b">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776ab">
  <img alt="Runtime dependencies" src="https://img.shields.io/badge/runtime%20dependencies-zero-15803d">
  <img alt="Test report" src="https://img.shields.io/badge/local%20tests-378%20passed-15803d">
  <a href="https://github.com/zopair/NEXVITA/actions/workflows/immune-poc-tests.yml"><img alt="GitHub Actions" src="https://img.shields.io/badge/CI-GitHub%20Actions-2088ff?logo=githubactions&logoColor=white"></a>
</p>

<p align="center">
  <a href="docs/index.html">Project showcase</a> ·
  <a href="POC_QUICKSTART.md">Quick start</a> ·
  <a href="ARCHITECTURE.md">Runtime architecture</a> ·
  <a href="docs/MASTER_BLUEPRINT.md">Master blueprint</a> ·
  <a href="docs/IMPLEMENTATION_STATUS.md">Implementation status</a>
</p>

**Original Project Concept, Architecture & Direction:**  
**ALY HUSSEIN ZOPAIR — علي حسين زبير**

> **Project status:** Research programme and Proof of Concept (PoC). The repository contains implemented, tested, and simulated components across the architecture. It is not a complete autonomous system, a production security product, or a biologically equivalent entity.

---

## Generation 2 — Execution Safety Gate (isolated branch)

The isolated branch [`g2/execution-safety-gate-v1`](https://github.com/zopair/NEXVITA/tree/g2/execution-safety-gate-v1) adds a Python Standard Library + SQLite decision-gate PoC. It does not replace the four-system NEXVITA architecture or modify Generation 1 evidence.

**Five-line integration example** (source-tree import with `PYTHONPATH=src`):

```python
from nexvita import ExecutionGuard
guard = ExecutionGuard("nexvita.db")
context = {"service":"api", "symptoms":{"component":"api","signal":"latency_ms","observed":180,"baseline":100,"sample_count":3}, "authorized":True, "reversible":True, "side_effect_risk":0.1}
result = guard.execute("systemctl restart api", context=context)
print(result.decision, result.executed); guard.close()
```

The default wrapper is advisory and executes nothing unless an explicit executor callback is injected. The committed [raw benchmark](reports/g2-execution-safety-benchmark.json) contains 200 synthetic observations; its interpretation and limitations are in [the Generation 2 report](reports/G2_EXECUTION_SAFETY_BENCHMARK.md). See [Generation 2 threat model](docs/THREAT_MODEL.md).

## At a glance

NEXVITA investigates a unified digital architecture in which specialized components can explore, create, protect, diagnose, recover, and evolve under explicit evidence and governance boundaries.

The project is organized around four cooperating systems and a coordinating orchestrator. Each system has a defined responsibility; no orchestrator path may bypass immune or governance gates.

![NEXVITA four-system architecture](assets/diagrams/nexvita-architecture.svg)

| System | Responsibility | Current implementation status |
|---|---|---|
| **Intelligence & Creativity** | Exploration, knowledge fusion, self-discovery, hypothesis generation, and bounded experiments | Partial PoC components; no general autonomous intelligence |
| **Digital Immune System** | Detection, evidence, containment, recovery, defensive memory, and maturity assessment | Multiple implemented PoC components, including the Linux runtime immunity tool |
| **Digital Healthcare** | Health observations, diagnosis, treatment planning, recovery verification, history, and organ replacement | Synthetic/simulation components; no real production treatment |
| **Evolution & Governance** | Capability lifecycle, contracts, evidence review, compatibility, approvals, lineage, and rollback planning | Partial governance and orchestration components; execution remains gated |

## The executable slice: Linux runtime immunity

The most complete runnable slice is the `nexvita-immune` CLI. It supervises one synthetic process that it starts itself and manages an explicit workspace. It does not claim to supervise arbitrary host services.

The bounded recovery cycle is:

![Runtime immunity cycle](assets/diagrams/runtime-recovery-cycle.svg)

1. Detect a defined integrity or health fault.
2. Preserve incident evidence before repair.
3. Contain only the process created and registered by the tool.
4. Restore from a clean copy that still matches the trusted baseline.
5. Verify the repaired files and policy.
6. Restart within a bounded attempt budget.
7. Confirm the new process identity and post-restart health.
8. Write a structured incident report.

### Quick start

Python 3.10+ on Linux.

Run directly from the source tree without installing the package:

```bash
git clone https://github.com/zopair/NEXVITA.git
cd NEXVITA

PYTHONPATH=src python -m nexvita_immune.cli doctor
PYTHONPATH=src python -m nexvita_immune.cli init --workspace /tmp/nexvita-demo
PYTHONPATH=src python -m nexvita_immune.cli run --workspace /tmp/nexvita-demo --fault policy_modified
PYTHONPATH=src python -m nexvita_immune.cli report --workspace /tmp/nexvita-demo
PYTHONPATH=src python -m nexvita_immune.cli stop --workspace /tmp/nexvita-demo
```

For the complete command guide, report interpretation, exit codes, and troubleshooting, see [USER_GUIDE.md](USER_GUIDE.md).

### Commands

| Command | Purpose |
|---|---|
| `doctor` | Inspect the environment and explicitly report unsupported capabilities |
| `init` | Create a bounded workspace, baseline, and verified clean copy |
| `inspect` | Inspect configuration, hashes, evidence chain, and incidents |
| `run` | Execute one bounded immunity cycle |
| `status` | Read current process and incident state |
| `test` | Run the fault-scenario matrix or a selected subset |
| `report` | Produce/read structured incident evidence |
| `stop` | Stop only a process created and registered by this tool |

## Validation results

The independent validation campaign was executed in an **unprivileged Linux container**, not on a full Linux host. The host-specific campaign remains **NOT EXECUTED**.

![Validation summary](assets/diagrams/validation-summary.svg)

| Measure | Reconciled result |
|---|---:|
| Scenarios | 21 |
| Total trials | 475 |
| Fault trials | 395 |
| Fault incidents | 475 |
| Fault incidents detected | 475 / 475 |
| Clean trials | 40 |
| False alarms on clean trials | 0 |
| Test suite | 378 passed, 0 failed (reported local run) |

### Detection latency — corrected from raw evidence

| Unit of analysis | n | Mean | 95% interval |
|---|---:|---:|---:|
| First detection per fault trial | 395 | **0.648 ms** | 0.633–0.662 ms |
| Every fault incident | 475 | **0.676 ms** | 0.660–0.692 ms, Trial-ID cluster bootstrap |

The incident-level interval uses 10,000 cluster-bootstrap resamples over Trial IDs with seed `20261217`. The previously published **0.813 ms / n=425** figure was not reproduced and is withdrawn: it came from the first partial evidence bundle and was incorrectly labelled as the full campaign.

- [Full statistical reconciliation](reports/STATISTICAL_RECONCILIATION.md)
- [Machine-readable reconciliation](research/evidence/statistical-reconciliation-2026-12-17.json)
- [Portable runtime validation](PORTABLE_RUNTIME_VALIDATION.md)
- [Host validation status](LINUX_HOST_RESULTS.md)
- [Evidence and reproducibility](EVIDENCE_AND_REPRODUCIBILITY.md)

## Evidence boundaries

### Demonstrated in the recorded container environment

- Process identity checks use PID, process start time, boot ID, and run identity; pidfd signalling is used where available.
- Evidence is captured before repair and verified through a hash chain.
- A corrupted clean copy or tampered evidence chain blocks recovery.
- Restart success requires post-restart health checks; restart attempts are bounded.
- The scenario campaign recorded 475/475 fault incidents detected and no false alarms in 40 clean trials.
- The independent verifier checks committed evidence bundles and reports their verification result.

### Explicitly not demonstrated

- Protection of a real Linux host or production service.
- Supervision of arbitrary third-party processes.
- Resistance to an attacker controlling the same Unix account and writable trust files.
- Kernel-level integrity, privileged operations, systemd service management, boot persistence, or firewall control.
- Machine-learning detection or adaptive diagnosis in the runtime immunity tool.
- Host-wide validation: **NOT EXECUTED** in this campaign.
- Production readiness or any security guarantee.

The measurements are specific to the recorded container, synthetic agent, observation window, and protocol. They are not a general performance benchmark.

## Architecture, documentation & evidence

| Resource | Purpose |
|---|---|
| [Project showcase](docs/index.html) | Visual introduction to NEXVITA and its evidence boundaries |
| [Master blueprint](docs/MASTER_BLUEPRINT.md) | Full four-system research vision |
| [System architecture](docs/ARCHITECTURE.md) | Cross-system boundaries and workflows |
| [Runtime tool architecture](ARCHITECTURE.md) | Components and process-level recovery sequence |
| [Feature register](FEATURES.md) | Feature-by-feature implementation status and evidence |
| [User guide](USER_GUIDE.md) | CLI installation, operation, reports, and troubleshooting |
| [Quick start](POC_QUICKSTART.md) | Short paths to the runnable PoCs |
| [Implementation status](docs/IMPLEMENTATION_STATUS.md) | Implemented, partial, and planned components |
| [Claims and limitations](CLAIMS_AND_LIMITATIONS.md) | Evidence-bounded claims |
| [Threat model](THREAT_MODEL.md) | Threat assumptions and trust boundaries |
| [Intellectual property](docs/INTELLECTUAL_PROPERTY.md) | Authorship, disclosure, and licensing position |
| [Repository map](REPOSITORY_MAP.md) | Directory ownership and navigation |
| [Research changelog](RESEARCH_CHANGELOG.md) | Research and validation history |

## Concept videos

Four short 10-second videos introduce the project vision. They are conceptual illustrations, not evidence that every depicted capability exists.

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

**Not ready for:** production deployment, unattended host protection, or claims of autonomous biological-like operation.

A production engagement would require, at minimum, a customer-specific threat model, independently protected trust anchors, service-manager integration, real workload validation, evidence retention policy, performance testing, operational rollback, and an independent security review. These are not included in this PoC.

## Intellectual property & licensing

Original project concept, architecture, and direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

The repository currently grants **no project-wide open-source license**. No `LICENSE` file is provided by design, consistent with the project's documented IP decision. Do not interpret public GitHub visibility as permission to copy, redistribute, modify, or commercially use original NEXVITA materials. Third-party components retain their own licenses and notices. See [docs/INTELLECTUAL_PROPERTY.md](docs/INTELLECTUAL_PROPERTY.md).

---

<p align="center">
  <strong>NEXVITA — Living Intelligence Architecture</strong><br>
  <sub>Research blueprint · Evidence-bounded PoCs · ALY HUSSEIN ZOPAIR — علي حسين زبير</sub>
</p>
