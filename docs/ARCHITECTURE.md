# NEXVITA — System Architecture
**Version:** 0.1.0 | **Status:** Conceptual architecture

## 1. Context and boundaries
NEXVITA is a modular digital entity prototype. The architecture is divided into four cooperating systems, a coordinating orchestrator, shared module contracts, and an evidence/governance boundary.

```mermaid
flowchart TB
  U[Human Researcher / Approver] --> G[Evidence & Governance Center]
  G --> O[Unified Intelligence Orchestrator]
  O <--> I[Intelligence & Creativity]
  O <--> M[Digital Immune System]
  O <--> H[Digital Healthcare System]
  O <--> E[Evolution & Generation Manager]
  M -->|readiness gate| E
  E -->|proposals / versions| G
  H -->|diagnosis / recovery evidence| G
  I -->|hypotheses / experiments| G
  M -->|validated defense records| D[(Genetic Defense Memory)]
  D --> M
  C[NEXVITA Module Contract] --- I
  C --- M
  C --- H
  C --- E
```

The orchestrator coordinates but cannot bypass the Immune Core or required governance approvals. The current PoC emits deterministic workflow plans only; it does not schedule, execute, activate, or grant permissions.

## 2. Four systems and responsibilities

### Intelligence & Creativity
World Explorer; Self-Discovery Lab; Knowledge Fusion Engine; Imagination & Innovation Lab; Capability Discovery; Experiment Lab.

### Digital Immune System
Immune Core; Threat Detection; Immune Vaccine Factory; Genetic Defense Memory; Immune Maturity Engine.

### Digital Healthcare System
Continuous Health Sensors; Symptom & Anomaly Analyzer; Digital Medical Imaging & Continuous Diagnostics; Digital Physician; Digital Pharmacist; Treatment & Recovery Engine; Medical History; Organ Transplant & Regeneration.

### Evolution & Governance
Capability Factory; Generation Manager; NMC registry; Evidence & Governance Center; audit, approvals, compatibility, rollback, lineage.

## 3. Three execution zones
1. **Creative zone:** broad exploration; no implicit authority to mutate protected state.
2. **Experiment zone:** isolated, bounded, instrumented, reproducible, and disposable.
3. **Protected zone:** only validated, approved, permission-scoped artifacts may operate.

Data and artifacts move between zones through explicit promotion gates. A result from a creative or experimental zone is not trusted merely because it exists.

## 4. Capability lifecycle
```mermaid
flowchart TD
  A[Idea / Hypothesis] --> B[Specification & Risk Classification]
  B --> C[Prototype in Isolation]
  C --> D[Functional and Adversarial Tests]
  D --> E{Evidence sufficient?}
  E -- No --> F[Revise / Reject / Archive]
  F --> C
  E -- Yes --> G[Immune Readiness Assessment]
  G --> H{Protection adequate?}
  H -- No --> I[Improve and validate defense]
  I --> G
  H -- Yes --> J[Compatibility + Provenance Review]
  J --> K[Required Approval]
  K --> L[Limited Release]
  L --> M[Monitor / Rollback / Review]
```

## 5. Health and treatment lifecycle
Sensors emit observations, not diagnoses. The analyzer groups symptoms and context. The physician produces differential hypotheses and may request additional tests. The pharmacist checks treatment provenance, integrity, license, compatibility, and evidence. The treatment engine applies the smallest authorized intervention and runs post-treatment checks. The history store retains both successful and failed attempts.

## 6. Organ failure and replacement lifecycle
```mermaid
flowchart TD
  A[Health signal] --> B[Severity and blast-radius assessment]
  B --> C[Contain / isolate / revoke permissions]
  C --> D[Preserve forensic evidence]
  D --> E[Build or obtain replacement]
  E --> F[Sandbox validation]
  F --> G{Compatible and trusted?}
  G -- No --> E
  G -- Yes --> H[Verified state migration]
  H --> I[Gradual cutover]
  I --> J{Stable?}
  J -- No --> K[Rollback / continue isolation]
  J -- Yes --> L[Retire old operational trust]
  L --> M[Keep incident history]
```

## 7. Organ redundancy
Classify components by criticality and recovery objective. For critical organs, evaluate warm standby, cold standby, replicated state, or reconstructability. Redundancy is not assumed to be free: measure resource cost, synchronization complexity, and correlated failure risk. A backup is not trusted until restore tests pass.

## 8. Trust boundaries
- Untrusted external inputs never directly rewrite protected memory or policy.
- Experimental modules receive synthetic data and minimum permissions.
- GDM admission requires independent validation and provenance.
- No module can approve its own high-impact release.
- Trust roots and governance controls are outside the authority of ordinary capabilities.
- Secrets must not be committed to the repository or printed in experiment logs.

## 9. Data and evidence flow
Every artifact should be traceable to its source, version, scenario, test run, and integrity hash. Separate observations, inferences, decisions, and actions. Preserve uncertainty and negative results. Revocation must propagate to dependent trust decisions. The current PoC records GDM acquisition, revocation, and generation snapshots in a local single-writer JSONL event ledger with SHA-256 chaining; it does not yet provide signatures, trusted timestamps, external anchoring, or authenticated evidence provenance.

## 10. Initial deployment topology
For the zero-budget PoC, prefer local Python simulation, JSON/SQLite records, Git versioning, and short manually triggered GitHub Actions. Do not add always-on services or paid infrastructure. A hosted demo, if later needed, should use free static hosting and contain no sensitive data.

## 11. Architecture decisions still open
- Monorepo versus multiple repositories (start monorepo for PoC).
- Exact NMC JSON Schema and semantic versioning rules.
- Independent evidence signing, trusted timestamps, and external anchoring beyond the current unsigned local JSONL PoC ledger.
- Minimum set of critical organs requiring redundancy.
- Human approval policy by risk tier.
- Local model selection, only after license and hardware evaluation.

---
Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
