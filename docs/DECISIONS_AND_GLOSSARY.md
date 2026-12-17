# NEXVITA — Decision Log & Glossary

## 1. Confirmed project decisions
| ID | Decision | Rationale / boundary | Status |
|---|---|---|---|
| D-001 | Project name is NEXVITA | Independent identity for the cross-disciplinary vision | Confirmed |
| D-002 | Subtitle: Living Intelligence Architecture | Describes the integrated entity architecture | Confirmed |
| D-003 | Four integrated systems | Intelligence & Creativity; Digital Immunity; Digital Healthcare; Evolution & Governance | Confirmed |
| D-004 | Unified Intelligence Orchestrator | Coordinates systems but cannot bypass immune/governance boundaries | Confirmed |
| D-005 | Immunity Before Evolution | New capability requires adequate validated protection | Foundational |
| D-006 | Genetic Defense Memory | Inherited defensive knowledge is an engineering analogy, not biological DNA modification | Foundational |
| D-007 | Permanent Defense Acquisition | Only validated defensive lessons become reusable inherited records | Foundational |
| D-008 | Immune Vaccine Factory | Synthetic threat scenarios tested in isolation; no external attacks | Foundational |
| D-009 | Creative freedom, controlled execution | Novelty alone does not justify blocking; execution is risk- and permission-governed | Foundational |
| D-010 | Digital Healthcare System | Sensors, diagnosis, verified treatment, recovery, and history | Confirmed |
| D-011 | Organ transplant and regeneration | Isolate, preserve evidence, replace, validate, migrate, retire old trust | Confirmed |
| D-012 | Organ redundancy | Critical components should survive single-component loss where feasible | Foundational |
| D-013 | Evidence before trust | No capability or defense is trusted without tests and provenance | Foundational |
| D-014 | Zero-budget PoC | Free/open-source tools and bounded GitHub-native workflows | Constraint |
| D-015 | Authorship notice | ALY HUSSEIN ZOPAIR — علي حسين زبير | Required |
| D-016 | First PoC GDM persistence | Single-writer local JSONL append-only event ledger with SHA-256 chaining, acquisition, revocation, and parent-specific generation snapshots; unsigned and not a distributed audit system | PoC implementation |
| D-017 | Reproducible synthetic evaluation | Seeded scenario manifests and bounded repeated cohorts; these diversify synthetic inputs but are not independent real-world evidence or confidence intervals | PoC implementation |
| D-018 | Repository section ownership | Organize the full four-system architecture into named sections with a charter per section; preserve existing canonical code and documents, and prohibit parallel duplicate implementations | Confirmed |
| D-019 | Evidence provenance and checkpoint trust boundary | Evidence records use source/content/collector/reviewer metadata and SHA-256; GDM checkpoints bind exact ledger bytes and event head; GitHub anchoring is accepted only with GitHub-reported valid commit signature and exact committed manifest. SHA-256 alone does not authenticate source or reviewer identity. | Implemented in isolated PR #3; CI passed |

| D-020 | External trust authorization policy | Checkpoint commit actors and evidence reviewers must be matched by stable numeric GitHub account IDs against externally governed, repository-scoped allowlists. The protected system cannot modify its own trust policy; collector/reviewer separation is enforced for GitHub review receipts. GitHub API account attribution is not legal identity or proof of organizational independence. | Implemented as a PoC policy contract/helper on isolated PR #4; CI passed |
| D-021 | Healthcare and transplant PoC is simulation-only | Health observations and differential diagnoses use synthetic operational metrics; recovery and organ replacement never execute real side effects. No-anomaly is not a health certificate, and failed transplant cutover must preserve isolation and never restore trust to the compromised organ. | Implemented as a partial synthetic simulator on isolated PR #5; CI passed |
| D-022 | Medical history uses immutable linked snapshots | Healthcare history is a synthetic event projection with per-event hash chaining and previous-snapshot linkage. Append creates a new snapshot and preserves prior snapshots. Hashes prove integrity only, not event truth or author identity; no production patient store is implied. | Implemented as a partial synthetic history module on isolated PR #6; CI passed |

## 2. Open decisions
- Exact threat and capability risk tiers.
- Quantitative pass thresholds for each experiment.
- NMC JSON Schema and compatibility policy.
- Cryptographic key-to-account ownership proof, independent trusted timestamps, external anchoring beyond GitHub, and operational governance/rotation of allowlists (the local JSONL ledger remains unsigned).
- Which organs require redundancy in the first prototype.
- Human approval thresholds and emergency authority.
- Local model adoption, if any, after license and hardware review.
- Monorepo versus multi-repository after the PoC proves the module boundaries.

## 3. Glossary
- **NEXVITA:** Living Intelligence Architecture research project.
- **Digital organ:** independently specified and testable software component.
- **Unified Intelligence Orchestrator:** coordinator of subsystem work and data flow.
- **PROJECT IMMUNE:** digital immune subsystem.
- **GDM:** Genetic Defense Memory; inherited validated defensive knowledge.
- **PDA:** Permanent Defense Acquisition; validated lesson promoted into reusable defense memory.
- **Immune Vaccine Factory:** isolated synthetic threat and defense validation pipeline.
- **Immune Maturity:** evidence-based readiness for the risk of a capability.
- **Digital Physician:** diagnostic reasoning component that reports alternatives and uncertainty.
- **Digital Pharmacist:** verifies the source, integrity, license, compatibility, and evidence for a proposed repair.
- **Digital amputation:** operational retirement and trust revocation of a compromised component while retaining evidence.
- **Organ redundancy:** tested backup or alternative implementation for critical functions.
- **IIBE:** Intelligence–Immunity Balance Engine; balances exploration freedom with execution risk and defensive readiness.
- **Artificial Dreaming:** metaphor for offline knowledge recombination and hypothesis generation; not consciousness.
- **NMC:** NEXVITA Module Contract.
- **GDM Event Ledger:** local append-only JSONL record of defense acquisition, revocation, and generation lineage, linked by SHA-256 event hashes.
- **Scenario Manifest:** canonical digest of a seeded synthetic cohort set used to identify reproducible experiment inputs.
- **Evidence Provenance Record:** content-addressed metadata describing evidence source, collection, and review state; it does not authenticate identity by itself.
- **GDM Checkpoint:** content-addressed snapshot of a verified local ledger's bytes, event count, and event-chain head.
- **GitHub Signed-Commit Anchor:** a checkpoint file committed in a GitHub commit whose signature GitHub reports as valid and whose GitHub-associated author/committer account is allowlisted; this does not prove legal identity or key ownership.\n- **Trust Authorization Policy:** externally governed, repository-scoped allowlists of numeric GitHub account IDs for checkpoint commit actors and evidence reviewers.\n- **GitHub Review Attestation:** a GitHub-attributed PR review bound to an allowlisted reviewer account, exact PR, commit SHA, review state, and evidence reviewer_id.
- **Health Observation:** a synthetic operational signal compared with an explicit baseline; it is not a diagnosis.
- **Differential Diagnosis:** a ranked set of rule-generated fault hypotheses with evidence and uncertainty, not a medical conclusion.
- **Recovery Simulation:** a snapshot-bound proposal and simulated outcome with explicit authorization and rollback; it performs no live action.
- **Organ Transplant Simulation:** a synthetic replacement lifecycle that preserves evidence, verifies compatibility, revokes compromised trust, and returns to safe isolation on failed cutover.
- **Medical History Snapshot:** an immutable synthetic event timeline linked by per-event SHA-256 hashes and previous-snapshot digest; integrity does not authenticate the event.
- **Generation:** versioned successor inheriting approved artifacts and validated defensive memory.

## 4. Terminology discipline
Use “inspired by” or “analogous to” for biological metaphors. Do not describe GDM as biological DNA, a digital physician as medically qualified, or the system as conscious or invulnerable. Label speculative ideas as hypotheses and untested modules as proposals.

## 5. Change control
When a decision changes:
1. Add a dated entry explaining the old and new decision.
2. Update the master blueprint and affected technical documents.
3. Record migration or compatibility impact.
4. Keep prior evidence and history; do not silently rewrite past results.

---
Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.


## D-021 — Immune readiness gates simulated organ replacement (2026-12-01)

**Decision:** The healthcare transplant simulation must be composed with the canonical GDM verifier before a replacement is accepted in the PoC. The adapter consumes the active-defense projection from the immune owner; it does not duplicate or take ownership of GDM. A transplant receipt binds the verified inherited defense snapshot to the transplant outcome, and the existing medical-history owner records the receipt digest as a transplant event.

**Rationale:** Preserve the principle **Immunity Before Evolution** across component replacement, not only new capability promotion. A replacement must inherit validated, integrity-checked defenses for the threat families declared necessary for its role.

**Boundary:** The caller remains responsible for supplying the complete active (non-revoked) defense set. The adapter cannot authenticate that source or independently prove revocation completeness. No live systems or medical data are involved; all behavior is synthetic.


## D-022 — Recovery consumes generation-scoped active GDM (2026-12-01)

**Decision:** The canonical organ-recovery path obtains inherited defenses from the existing append-only GDM ledger through a generation-scoped active projection. The projection verifies the ledger chain, generation lineage, active-record digest, and revocation state before the healthcare readiness gate runs.

**Rationale:** A caller-supplied list can accidentally include revoked records or omit lineage constraints. The canonical ledger projection narrows that trust boundary and ensures sibling generations do not leak defenses into one another.

**Boundary:** This is still a local unsigned single-writer PoC. A SHA-256 chain is not authentication; an actor able to rewrite the entire ledger and recompute all hashes may forge a new chain. The system remains synthetic and non-production.


## D-023 — Bind recovery receipt to exact GDM generation and ledger head (2026-12-01)

**Decision:** A ledger-backed transplant receipt records the selected GDM generation and the verified SHA-256 head of the local GDM ledger at the time its active defense projection is read.

**Rationale:** The receipt should identify not only which defense records were inherited but also the generation and exact ledger state from which the projection was derived.

**Boundary:** The head digest is not a trusted timestamp, signature, or authenticated identity. The ledger remains local, unsigned, and single-writer.


## D-024 — Capability promotion requires independent review evidence (2026-12-01)

**Decision:** A maturity-ready capability cannot receive a promotion-review authorization without an accepted content-addressed evidence record and an allowlisted GitHub pull-request approval bound to the exact report digest, repository, PR, and commit SHA. The reviewer must be distinct from the evidence collector.

**Rationale:** Readiness is a technical assessment, not a governance approval. Separate the maturity calculation from independent human review and preserve a verifiable link between the report and the reviewed code revision.

**Boundary:** The result authorizes promotion review only, never execution. GitHub account attribution and external allowlists do not prove legal identity, organizational independence, or key ownership. The helper does not fetch network data; callers must supply genuine GitHub API responses.


## D-025 — Module contract validation is static and fail-closed (2026-12-01)

**Decision:** NEXVITA modules must declare the shared NMC manifest. The initial validator accepts only exact semantic versions or `MAJOR.MINOR.x` compatibility constraints, validates schema references and dependency digests, and checks permissions against an externally supplied ceiling.

**Rationale:** A shared contract makes modules independently inspectable and replaceable without importing or executing candidate code during validation.

**Boundary:** The validator is static and never executes a module. Dependency inventories and permission ceilings are trusted inputs that the PoC cannot authenticate. A valid contract does not imply maturity, independent approval, or deployment authorization.


## D-026 — Promotion approval binds the module artifact and maturity report (2026-12-01)

**Decision:** Module promotion review must bind the static module manifest digest, actual artifact SHA-256, and maturity report digest into one content-addressed promotion bundle. The module ID must match the maturity report capability ID, and the manifest lifecycle status must be validated or approved. Accepted evidence provenance and an allowlisted GitHub approval on the exact commit are required.

**Rationale:** A maturity report alone does not prove which module manifest or artifact was reviewed. The combined bundle prevents an approval for one report from being reused for a different module artifact.

**Boundary:** The result approves promotion review only. It does not activate or execute the module. Artifact bytes and GitHub review payloads are supplied by the caller; the PoC does not fetch or execute them. Reviewer identity remains GitHub-account attribution, not proof of legal identity or independence.


## Generation 2 decision — Execution Safety Gate (2026-12-17)

| ID | Decision | Boundary | Status |
|---|---|---|---|
| D-EXEC-001 | Isolated `src/nexvita` package on `g2/execution-safety-gate-v1` | Preserve G1 and main | Implemented on branch |
| D-EXEC-002 | ExecutionGuard advisory by default; executor callback required | No implicit command execution | Implemented |
| D-EXEC-003 | SQLite hash chain is local tamper evidence only | No external trust anchor | Documented |
| D-EXEC-004 | Recovery requires independent functional checks | Exit code is non-authoritative | Implemented |
