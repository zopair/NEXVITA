# NEXVITA
### Living Intelligence Architecture

> **A nature-inspired, cross-disciplinary architecture for an intelligent digital entity that can explore, learn, create, protect, diagnose, recover, and evolve under evidence-based governance.**

**Project status:** Research blueprint / Proof of Concept (PoC) — not a production autonomous system.

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

---

## Part I — NEXVITA Linux Runtime Immunity Tool

### The problem

A long-running Linux process can be damaged while it runs, not only while it deploys.
Its policy file is edited by something else. Its state file is corrupted. Its heartbeat
stops advancing while the process still looks alive. Someone kills it. The usual answers
are weak in three specific ways:

1. **Restart is treated as recovery.** A supervisor sees the process start again and
   reports success, without proving that the restarted process is actually healthy.
2. **Stopping is treated as safe.** A supervisor signals a pid, and pids are reused. The
   process it kills may not be the process it started.
3. **"Alive" is treated as "well".** A heartbeat that stopped advancing, or that comes
   from a different process, still reads as healthy if the field types are trusted.

### The solution

`nexvita-immune` supervises **one process it started itself**, watches an explicit list
of files that process owns, and runs a single cycle when something is wrong:

> **detect → preserve evidence → contain → restore → verify the repaired state →
> restart → prove health → report**

Each step refuses to run on unverified input:

- A process is identified by pid **and** `/proc` start time **and** boot id **and** a run
  id. Identity is re-verified immediately before every signal, and signals go through a
  pidfd where the kernel supports one. A process the tool did not start and record is
  never signalled, even if the name matches.
- Evidence is written **before** any repair, into an append-only hash-chained vault. A
  tampered evidence record breaks the chain, and the cycle then refuses to trust its own
  evidence and refuses to restart.
- Restore happens only from a clean copy that still verifies against the sealed
  baseline, and the repaired state is re-scanned before anything starts again.
- A restart counts as successful **only after** every post-restart health check passes:
  an advancing heartbeat from the verified new identity, an intact policy hash, a valid
  state file, and an independent health check run as a separate process.
- Restart attempts are capped with bounded backoff. When the ceiling is reached the tool
  stops trying and says so, instead of restarting forever.

Everything it writes stays inside the workspace you name. No `sudo`, no root, no system
service, no boot autostart, no network listener, no firewall or kernel change, no access
to other users' processes.

### Key features

| Feature | What it gives you |
|---|---|
| `doctor` | Host facts and an explicit list of what this machine cannot support |
| `init` | A workspace, a sealed baseline, and a verified clean copy |
| `run` | One immunity cycle, with an optional injected fault |
| `status` | What is running, and the verdict of the last incident |
| `inspect` | Configuration, baseline hashes, evidence chain, incident files |
| `report` | One incident: timeline, hashes, restart attempts, every check, final state |
| `test` | The sixteen-scenario fault matrix, or a named subset |
| `stop` | Stops only the processes this tool started and registered |
| Process identity | pid + start time + boot id + run id, re-verified before each signal |
| pidfd signalling | No pid-reuse race on kernels that support it, verified-pid fallback elsewhere |
| Heartbeat validation | Strict types, origin proof, monotonic sequence, stall and stop detection |
| Evidence vault | Append-only hash chain; tampering blocks recovery |
| Restart guard | Success only after health passes, capped attempts, bounded backoff |
| Containment policy | `stop_and_restore` or `report_only` (never signals the process) |
| Incident reports | One JSON report per incident, with a stage timeline and SHA-256 hashes |

### Architecture

```mermaid
flowchart LR
    subgraph CLI["nexvita-immune"]
        direction TB
        D[doctor] --- I[init] --- R[run] --- S[status] --- P[report] --- T[test] --- X[stop]
    end
    subgraph CYCLE["One immunity cycle"]
        direction TB
        DET[detect] --> EVI[preserve evidence] --> CON[contain] --> RES[restore] --> VER[verify repaired state] --> RST[restart] --> HLT[prove health]
    end
    subgraph TRUST["Trusted references"]
        BASE[sealed baseline]
        CLEAN[verified clean copy]
        VAULT[hash-chained evidence]
    end
    CLI --> CYCLE
    DET --> BASE
    RES --> CLEAN
    EVI --> VAULT
    CYCLE --> REP[incident report: timeline, hashes, attempts, checks, final state]
    SUP[["supervisor: identity + pidfd signals + restart guard"]] --- CYCLE
    PROC[["managed process (started by the tool)"]] --- SUP
```

Full detail, including the recovery sequence diagram, is in
[ARCHITECTURE.md](ARCHITECTURE.md).

### Quick start

```bash
git clone https://github.com/zopair/NEXVITA.git
cd NEXVITA && git checkout poc/linux-runtime-immune-tool-v1

python -m pip install --user --no-deps -e .
export PATH="$HOME/.local/bin:$PATH"

nexvita-immune doctor
nexvita-immune init --workspace /tmp/demo
nexvita-immune run --workspace /tmp/demo --fault policy_modified
nexvita-immune report --workspace /tmp/demo
nexvita-immune stop --workspace /tmp/demo
```

No installation is required either:

```bash
PYTHONPATH=src python -m nexvita_immune.cli doctor
```

Real output of the run step:

```text
incident    : INC-DEMO-1
process     : pid 3257 start_ticks 63388 run nexvita-immune-20261217T064630Z
fault       : policy_modified -> /tmp/demo/agent/policy.json
detection   : policy_modified
evidence    : 2 record(s), chain intact=True
policy      : stop_and_restore
containment : contained
restore     : verified
restart     : 1 attempt(s), 1 successful
health      : passed
status      : PASSED
stop        : identity verified=True returncode=0
report      : /tmp/demo/.immune/incidents/INC-DEMO-1.json
```

Step-by-step instructions, the report field guide and troubleshooting are in
[USER_GUIDE.md](USER_GUIDE.md).

### Independent validation (research branch)

A separate research branch, `research/linux-host-independent-validation-v1`, adds an
independent evidence verifier and a repeated-trial validation campaign. It classifies
the test environment from raw kernel evidence and reports it as a container, not a
host. Read the results with that in mind:

- [PORTABLE_RUNTIME_VALIDATION.md](PORTABLE_RUNTIME_VALIDATION.md) — 475 trials across 21 scenarios on this container
- [LINUX_HOST_RESULTS.md](LINUX_HOST_RESULTS.md) — the host campaign is **NOT EXECUTED**, with the missing requirements listed
- [CONTAINER_VS_HOST.md](CONTAINER_VS_HOST.md) — host test to portable alternative mapping
- [SCIENTIFIC_VALIDATION.md](SCIENTIFIC_VALIDATION.md), [EVIDENCE_AND_REPRODUCIBILITY.md](EVIDENCE_AND_REPRODUCIBILITY.md), [CLAIMS_AND_LIMITATIONS.md](CLAIMS_AND_LIMITATIONS.md), [THREAT_MODEL.md](THREAT_MODEL.md)

### Proof-of-concept results

Measured on Ubuntu 22.04.5 LTS, kernel 7.3.4, Python 3.10.12, one CPU, unprivileged
(uid 1000, `CapEff=0000000000000000`), inside a container. Every number below comes from
a recorded run on this branch; the full detail is in
[EXPERIMENTAL_RESULTS.md](EXPERIMENTAL_RESULTS.md).

| Result | Value |
|---|---|
| Full test suite | **353 passed, 0 failed, 0 errors, 0 skipped** (50.12 s) |
| New tests on this branch | 58 (39 CLI, 19 engineering fixes) |
| Fault scenarios reproduced | **16/16 passed** (18 197 ms total) |
| Clean run | 3.0 s window, 40 ms heartbeat, **61 samples**, sequence 2 → 75, no false alarm |
| Repeated faults | 3 cycles PASSED, attempts 1/2/3, backoffs 0.15/0.30/0.60 s, then `restart limit reached (3/3)` |
| Process outside the tool's scope | untouched, still alive after a full recovery cycle |
| Orphan processes after cleanup | **0** |
| Privilege used | none: no `sudo`, no root, no capability, no service, no port |

### What is proven, and what is not

**Proven here, with tests and a recorded run:**

- Identity-verified termination, including PID reuse, a process the test did not create,
  and a process that exits during verification.
- Heartbeat validation that rejects wrong types, stale pids, duplicate or stalled
  samples, and heartbeats from a different process.
- Restart accounting that counts success only after health passes, enforces the attempt
  ceiling, applies bounded backoff, and attributes attempts to the right incident.
- Evidence written before repair, hash-chained, and refused when tampered.
- Restore refused when the clean copy no longer matches the baseline.
- A full recovery cycle that leaves no orphan and does not touch a bystander process.

**Not proven, and not claimed:**

- That it protects a real production service. The managed process in every test is a
  synthetic agent written for this PoC.
- That it resists an attacker who already holds the same Unix account. The baseline, the
  clean copy and the evidence vault are files that account can write.
- That it can supervise arbitrary third-party processes. It supervises the process it
  started; anything else needs explicit design work that does not exist yet.
- systemd unit supervision, boot autostart, privileged checks, kernel or firewall
  changes: unavailable or refused here, and reported as `UNSUPPORTED` rather than
  simulated.
- Any performance guarantee. The timings are measurements of this PoC on one CPU.
- Any learning behaviour. Detection is rule-based and deterministic.

This is **not** a complete immunity system, and it is not described as one anywhere in
this repository.

### Project status

| Area | Status |
|---|---|
| File-level self-healing PoC | Delivered on an earlier branch |
| Process-level runtime immunity PoC | Delivered on an earlier branch |
| Runnable `nexvita-immune` tool, three engineering fixes, regression tests, experiment, documentation | **This branch** |
| Multi-process supervision, kernel-level integrity, remote evidence, ML detection | Planned, not built |
| Production use | Not attempted |

### Proof of Concept & Enterprise Customization Readiness

What exists today is a working, tested, self-contained proof of concept. It is ready to
be examined, reproduced and extended; it is not ready to be deployed.

**Ready now:** a runnable CLI with eight commands and documented exit codes; a
reproducible fault matrix; a machine-readable incident report; deterministic tests that
run offline in about a minute; no external services, no credentials, no network.

**Would be needed before any enterprise use, as a customization engagement rather than
a configuration change:** supervision of the customer's real service processes under an
explicit allowlist; an identity and evidence design that survives an attacker holding
the service account (for example a separate privileged collector or an append-only
remote sink); integration with the customer's service manager; retention and rotation
policy for evidence; a security review of the threat model by someone other than the
author; and performance work under real load. None of that is implemented here, and
none of it is claimed.

**What an enterprise reviewer can rely on today:** the code is standard-library Python,
the test suite is deterministic and offline, every report field traces to a measurement,
and every unsupported capability is named in `doctor` and in every incident report.

---

## Part II — The NEXVITA architecture blueprint

The sections below describe the wider NEXVITA research programme this tool belongs to. The tool in Part I is the current executable slice of the Digital Immune System's runtime arm.

## Repository organization

The complete directory and ownership map is maintained in [REPOSITORY_MAP.md](REPOSITORY_MAP.md). Every major system has a section charter under `systems/`; these charters define boundaries and link to canonical specifications without duplicating them. Read [AGENTS.md](AGENTS.md) before contributing.

## 1. The vision

NEXVITA is a long-term research and engineering project exploring a new architecture for digital intelligence. It brings together ideas from biology, medicine, immunology, systems engineering, computer science, scientific research, imagination, and innovation.

The goal is not to build another chatbot or a collection of unrelated AI tools. The goal is to investigate whether a digital entity can be designed as an integrated system with specialized, replaceable, testable organs and a governed capacity to learn, protect itself, recover from failures, create new capabilities, and pass validated defensive experience to future generations.

NEXVITA is **inspired by living systems, not claimed to be biologically equivalent to them**. Every biological analogy must be translated into an explicit technical mechanism, measurable hypothesis, and reproducible test.

## 2. The central design principles

1. **Intelligence and immunity evolve together.** A new capability must not enter protected operation until the protection required for its risk profile has been demonstrated.
2. **Immunity before evolution.** If the current defensive maturity is insufficient, improve and validate the defense first.
3. **Freedom to think; controls on execution.** Novel ideas are not rejected merely because they are unfamiliar. Execution is constrained according to permissions, impact, and risk.
4. **Evidence before trust.** No defense, treatment, replacement organ, or new capability is considered validated without recorded tests and evidence.
5. **Minimum necessary intervention.** Diagnose before changing; apply the smallest authorized repair; verify that healthy functions remain healthy.
6. **Survive component loss.** Critical functions should not depend on one irreplaceable component; use redundancy and tested recovery paths where justified.
7. **Preserve evidence.** Containment and recovery must not destroy forensic or diagnostic records needed to understand an incident.
8. **Reversible evolution.** Changes are isolated, versioned, compatibility-checked, and reversible.
9. **No claims beyond evidence.** Simulations, hypotheses, prototypes, and validated results must always be labeled distinctly.
10. **Human-governed boundaries.** The system cannot grant itself unrestricted authority, rewrite its trust root, or approve its own high-impact changes.

## 3. The four integrated systems

| System | Purpose | Main subsystems |
|---|---|---|
| Intelligence & Creativity | Explore the world, understand mechanisms, combine knowledge, discover capabilities, and innovate | World Explorer, Self-Discovery Lab, Knowledge Fusion, Imagination & Innovation Lab, Capability Discovery |
| Digital Immune System (PROJECT IMMUNE) | Detect, contain, learn from, and defend against threats | Immune Core, Threat Detection, Vaccine Factory, Genetic Defense Memory, Immune Maturity |
| Digital Healthcare System | Monitor health, diagnose faults, verify treatments, recover, and replace damaged components | Health Sensors, Diagnostics, Digital Physician, Digital Pharmacist, Treatment & Recovery, Organ Transplant & Regeneration |
| Evolution & Governance | Control capability creation, inheritance, compatibility, evidence, approvals, and rollback | Capability Factory, Generation Manager, Evidence & Governance Center, Module Contracts, Audit & Lineage |

A **Unified Intelligence Orchestrator** coordinates these systems. It does not override the independent protection and governance boundaries.

## 4. Digital Immune System and inherited defense

The immune system is a foundational subsystem, not an optional security add-on.

### Genetic Defense Memory (GDM)

GDM is an engineering analogy for cumulative defensive knowledge inherited across software generations. It is not a claim that digital systems alter biological DNA.

GDM contains:
- **Core Defense Genome:** protected baseline rules, trust roots, and non-bypassable policies.
- **Acquired Defense Memory:** validated experience from observed or simulated incidents.
- **Defense Response Library:** reusable detection, containment, remediation, and recovery procedures.
- **Defense Evolution Record:** provenance, versions, evidence, approvals, limitations, and revocations.

**Permanent Defense Acquisition (PDA)** is the process of converting a validated defensive lesson into a reusable, inheritable defense record.

A single incident is not enough to establish a permanent defense. Validation must include varied cases, benign lookalikes, false-positive checks, provenance, integrity hashes, independent tests, and a revocation path. Known attacks should not need to be rediscovered from zero, but no design can guarantee prevention of every future or modified attack.

### Immune Vaccine Factory

The factory creates safe synthetic threat scenarios, tests responses in an isolated chamber, observes detection and containment, proposes reusable defenses, and submits them to independent validation.

Pipeline:
1. Threat Generator
2. Isolation Chamber
3. Immune Response Monitor
4. Defense Strategy Builder
5. Vaccine Validation Lab
6. GDM admission only after passing validation

Initial scenarios may model prompt injection, memory poisoning, tool tampering, permission escalation, and integrity violations. They must remain simulations in a sandbox; do not deploy malware or attack external systems. The factory must not approve its own vaccines.

### Immune maturity

The maturity model uses developmental stages as metaphors for increasing demonstrated capability:
- AI Infant
- AI Child
- AI Adolescent
- AI Adult
- Advanced Maturity

These are engineering readiness levels, not literal ages. The Immune Maturity Engine determines the defensive evidence required for each proposed capability.

## 5. Digital Healthcare System

The healthcare analogy turns operational observability into a diagnosis-and-recovery discipline.

- **Continuous Health Sensors:** observe component health, resource use, integrity, latency, error rates, and dependency signals.
- **Symptom & Anomaly Analyzer:** identifies deviations; a sensor reports indicators, it does not independently establish a diagnosis.
- **Digital Medical Imaging & Continuous Diagnostics:** examines logs, resource trends, dependency graphs, memory behavior, and process flows. “Blood tests,” “CT,” “MRI,” and “ECG” are functional metaphors for different diagnostic views, not literal medical imaging.
- **Digital Physician:** creates differential diagnoses, estimates confidence and severity, requests further checks, and can state that the cause is unknown.
- **Digital Pharmacist:** verifies a proposed package or repair by source, provenance, signature, hash, license, compatibility, version history, and test evidence.
- **Treatment & Recovery Engine:** applies an authorized minimum intervention, monitors outcomes, and rolls back when validation fails.
- **Medical History & Recovery Memory:** preserves symptoms, findings, diagnoses, treatments, outcomes, and unresolved uncertainty.

A healthy system also needs preventive screening: absence of visible symptoms does not prove absence of a fault.

Every diagnosis record should capture: symptom, affected organ, candidate diagnosis, confidence, severity, root-cause evidence, proposed treatment, alternatives, side effects, expected outcome, and recovery plan.

**Minimum Necessary Intervention:** the goal is not merely to remove the fault; it is to do so without damaging healthy functions.

## 6. Digital Organ Transplant & Regeneration

When a component is severely compromised or can no longer be trusted, NEXVITA should protect the wider entity and replace the component through a controlled process:

1. Detect and assess severity, blast radius, and dependencies.
2. Isolate the component; revoke or suspend its operational permissions and connections.
3. Preserve forensic evidence and diagnostic history.
4. Build or obtain a clean replacement from a verified source.
5. Test behavior, compatibility, permissions, integrity, and performance in isolation.
6. Migrate approved state and dependencies safely.
7. Shift traffic or responsibility gradually, with rollback available.
8. Retire the compromised component operationally and revoke its trust.

“Digital amputation” means ending the compromised component's operational role and trust, not erasing incident evidence.

Intervention levels: local repair, rehabilitation, temporary isolation, replacement, and critical operational retirement. Critical organs should use redundancy where practical. Replacement is not a file swap: data integrity, contracts, dependencies, and functional continuity must be verified.

## 7. Intelligence, imagination, and the freedom–protection balance

NEXVITA separates the freedom to explore an idea from permission to execute it.

- **Creative Freedom:** broad exploration of hypotheses and unconventional ideas.
- **Controlled Experimentation:** isolated experiments with measurable outcomes, resource limits, logs, and rollback.
- **Protected Operation:** only approved capabilities and changes with validated safeguards may affect trusted operation.

The proposed **Intelligence–Immunity Balance Engine (IIBE)** evaluates the action's impact, permissions, reversibility, and defensive readiness—not novelty alone. It must itself be tested for both unnecessary blocking and missed risks.

The “Artificial Dreaming” concept means offline recombination of knowledge and generation of hypotheses; it does not assert consciousness, subjective experience, or literal dreaming.

## 8. Evolution, generations, and governance

Capabilities are proposed, built, tested, and promoted through controlled stages:
1. Idea and hypothesis
2. Specification and risk classification
3. Prototype in isolation
4. Functional and adversarial testing
5. Immune-readiness assessment
6. Compatibility and provenance verification
7. Independent evidence review and required approval
8. Limited release
9. Monitoring, rollback, and post-release review
10. Inheritance only of validated artifacts and defense records

A generation is a versioned successor that inherits approved contracts, knowledge, and defensive memory—not uncontrolled access or every experimental artifact.

The orchestrator coordinates work but cannot bypass the immune core, governance policies, or required human approvals.

## 9. Shared module contract

All independently developed organs must implement the **NEXVITA Module Contract (NMC)**. Each module declares:
- Identity and purpose
- Version and compatibility
- Inputs and outputs (schema-defined)
- Permissions and execution boundaries
- Dependencies
- Evidence and test results
- Integrity hash and provenance
- Health signals and failure behavior
- Recovery and rollback behavior

JSON Schema is the initial interchange format. Modules should remain independently testable and replaceable. They may later live in separate repositories or packages; the PoC should begin with the smallest coherent structure.

## 10. Proof-of-concept strategy

Do not attempt to build the entire vision at once. Build evidence in layers, using free and open-source tools and GitHub-native workflows.

### Phase 0 — Research foundation
- Preserve this blueprint and decision log.
- Define terminology, hypotheses, module contracts, and evidence standards.
- Separate established science, engineering analogy, hypothesis, and speculative ambition.

### Phase 1 — Immune memory prototype
- Implement a small threat-scenario simulator.
- Implement defense records with provenance, hashes, versions, test evidence, and revocation.
- Compare generations that inherit validated memory against generations that do not.

### Phase 2 — Vaccine factory
- Generate safe synthetic cases in an isolated test harness.
- Measure detection, containment, false positives, and regression.
- Admit only independently validated defenses into GDM.

### Phase 3 — Healthcare and recovery
- Introduce health sensors, anomaly signals, differential diagnosis, repair prescriptions, source verification, and post-treatment checks.
- Test minimum intervention and rollback.

### Phase 4 — Organ replacement
- Simulate a critical component failure.
- Isolate it, preserve evidence, validate a replacement, migrate state, and measure continuity and data loss.

### Phase 5 — Intelligence and innovation
- Add knowledge exploration, synthesis, hypothesis generation, and controlled experiments.
- Measure usefulness, novelty, reproducibility, and risk—not just output volume.

### Phase 6 — Integrated entity
- Connect systems through NMC and the orchestrator.
- Test cross-system behavior, governance, resilience, and generational inheritance.

## 11. Core experiments and metrics

### Immune Generational Memory Test
Create generations A, B, and C. A acquires validated defenses; B inherits them and faces known, mutated, and benign lookalike cases; C inherits the accumulated validated record. Compare with control generations that do not inherit memory.

Measure: detection rate, containment rate, recovery success, time to response, false-positive rate, memory size, regression rate, and performance after updates.

### Immune–Healthcare–Creativity Balance Test
Run separate creative, fault-diagnosis, treatment, and defense-evolution tasks.

Measure: useful idea diversity, unnecessary blocks, missed risks, diagnostic accuracy, confidence calibration, treatment success, side effects, recovery time, and policy compliance.

### Digital Organ Failure & Transplant Test
Inject a controlled fault into a non-production component. Measure detection and isolation time, blast radius, replacement compatibility, data loss, downtime, rollback success, and evidence preservation.

### Evidence discipline
Every result must include experiment ID, version, environment, seed or scenario identifier, baseline, raw measurements, test procedure, limitations, and artifact hashes. Never present illustrative numbers as measured results.

## 12. Initial zero-budget technology direction

Use only free/open-source tools and free GitHub-native capabilities where available:
- Python for simulation and backend prototypes
- HTML, CSS, and JavaScript for a lightweight research interface
- SQLite and JSON for local prototype memory
- JSON Schema for module contracts
- Pytest for reproducible tests
- Git for versioning and SHA-256 integrity records
- GitHub Issues, branches, pull requests, and Actions for research coordination and bounded experiments

No paid APIs, subscriptions, hosted GPUs, paid infrastructure, or always-on compute. GitHub Actions usage is subject to platform limits; workflows should be manual or event-driven, short, bounded, and cache-aware. Local models are optional and must be checked for license, hardware needs, and reproducibility before adoption.

## 13. Research integrity and limitations

NEXVITA is currently a conceptual architecture and research program. It is not conscious, biologically alive, medically certified, invulnerable, or proven to self-evolve safely. Biological analogies are design inspirations that require technical definitions and empirical validation.

Before claiming novelty or patentability, conduct prior-art, publication, and patent searches with qualified IP advice. Public disclosure can affect patent options in some jurisdictions.
 
## 14. Repository map

The current directory structure, canonical ownership, and implementation status are maintained in [REPOSITORY_MAP.md](REPOSITORY_MAP.md). This map is authoritative; avoid duplicating subsystem code or specifications.

The documents are the durable project memory. Update them when a decision changes; do not rely on chat history as the only record.

---

## Preliminary name-clearance flag

A preliminary web search surfaced third-party NEXVITA/NexVita trademark records in healthcare-adjacent classes, including pharmaceutical goods in the United States and medical apparatus in the United Kingdom. This does not establish a conflict for this research repository, but the name is **not cleared for commercial branding**. Review [the IP note](docs/INTELLECTUAL_PROPERTY.md) before public product branding or trademark filing.

## Intellectual Property & Authorship

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

This notice records the stated authorship and project direction. It is not a claim of formal registration, patent grant, or legal determination of ownership. No open-source license is granted to original project materials by this document. Third-party tools, libraries, datasets, and models retain their own licenses and attribution requirements.


## 15. Current executable research slice

The current synthetic PoC is merged into `main` and includes:

- Evidence-gated GDM acquisition with same-family benign controls.
- Append-only local GDM ledger with hash-chain and semantic event validation, generation lineage, revocation, and sibling isolation.
- Evidence provenance, checkpoint verification, and externally governed reviewer/actor allowlists.
- Synthetic vaccine challenge generation with hard negatives, mutations, and unseen-family cases; the factory does not approve defenses.
- Synthetic healthcare diagnostics, bounded recovery, organ replacement simulation, and immutable medical-history snapshots.
- Immune-governed transplant recovery using a verified generation-scoped GDM snapshot.
- Risk-tiered Immune Maturity Engine checking evidence coverage and permission ceilings. Passing is advisory only; approval is required and execution remains disabled.

**Latest validation:** 155 tests passed in [GitHub Actions run #150](https://github.com/zopair/NEXVITA/actions/runs/46561693385). Earlier consolidated baseline run #145 passed 136 tests; subsequent runs validated the ledger-backed recovery, semantic ledger checks, and maturity gate.

**Current validation (2026-12-17, branch `poc/linux-runtime-immune-tool-v1`):** 353 tests passed locally (0 failed, 0 errors, 0 skipped, 50.12 s), including 58 tests added with the Linux runtime immunity tool. The sixteen runtime fault scenarios reproduced 16/16 in 18 197 ms. See [EXPERIMENTAL_RESULTS.md](EXPERIMENTAL_RESULTS.md).

**Limitations:** All cases and outcomes are synthetic. The detector is rule-based, not ML. The ledger is local, unsigned, and single-writer; hashes do not authenticate the writer or prove event truth. Healthcare functionality is not clinical diagnosis or real repair. The maturity gate is not an authorization system and cannot authenticate its externally supplied permission ceiling. No live external systems are accessed or modified.

See [the technical specification](docs/DIGITAL_RESILIENCE_LAB_SPEC.md), [healthcare specification](docs/HEALTHCARE_AND_REGENERATION.md), [immune specification](docs/IMMUNE_SYSTEM.md), and [implementation status](docs/IMPLEMENTATION_STATUS.md) for exact scope and limitations.



## 16. Evidence-based promotion governance

The current PoC also includes a review-backed promotion gate. It binds a maturity-ready report to accepted evidence provenance and an allowlisted GitHub pull-request approval on the exact commit. The reviewer must be distinct from the evidence collector. The resulting authorization is for promotion review only; execution and deployment remain disabled. Latest CI run #152 passed 163 tests. See [the governance specification](docs/INTELLIGENCE_AND_EVOLUTION.md) and [implementation status](docs/IMPLEMENTATION_STATUS.md).


## 17. Module contracts

The initial NEXVITA Module Contract is implemented as a shared JSON Schema and static validator. It checks module identity, versions, interface schemas, dependencies, evidence, integrity, lineage, and permission ceilings without loading or executing candidate modules. A valid manifest does not imply maturity, independent approval, or deployment authorization. See [the module contract](docs/MODULE_CONTRACT.md) and [governance implementation](src/nexvita_governance/README.md). Latest CI run #154 passed 175 tests.
