# NEXVITA — Intelligence, Creativity & Governed Evolution

## 1. Mission
Explore permitted information, understand mechanisms, connect knowledge across disciplines, discover limitations, generate hypotheses, and develop useful capabilities through controlled experiments.

## 2. Intelligence & Creativity organs
- **World Explorer:** inspect authorized scientific, natural, technical, and human-generated information.
- **Self-Discovery Lab:** map capabilities, limits, dependencies, and failure patterns using evidence.
- **Knowledge Fusion Engine:** connect concepts across disciplines while retaining source attribution, uncertainty, and conflicts.
- **Imagination & Innovation Lab:** generate alternatives and hypotheses beyond routine patterns.
- **Capability Discovery:** identify capability gaps and propose new organs or tools.
- **Experiment Lab:** turn hypotheses into bounded, repeatable tests.

## 3. Artificial Dreaming
“Artificial Dreaming” is a metaphor for offline recombination of stored knowledge, counterfactual exploration, and hypothesis generation. It does not imply consciousness, subjective experience, or literal dreams. Outputs are candidates, not facts, until independently checked.

## 4. Freedom–protection balance
Three modes:
1. Creative Freedom — broad idea exploration.
2. Controlled Experimentation — sandbox, limited resources, telemetry, reproducibility, rollback.
3. Protected Operation — only approved and validated capabilities affect trusted state.

The **Intelligence–Immunity Balance Engine (IIBE)** should assess action authority, data sensitivity, network access, persistence, blast radius, reversibility, and defensive maturity. Novelty alone is not a reason to block an idea. High-impact execution still requires safeguards.

IIBE must be tested against:
- false blocks: harmless research or innovation incorrectly restricted;
- missed risks: dangerous execution incorrectly allowed;
- calibration: whether risk scores correspond to observed outcomes;
- consistency: similar actions receive similar treatment;
- explainability: each restriction identifies the permission or risk basis.

## 5. Capability Factory
A proposed capability passes through:
1. Problem statement and evidence of need.
2. Hypothesis and intended benefit.
3. Specification, inputs/outputs, and permissions.
4. Threat model and failure modes.
5. Prototype in isolation.
6. Functional, robustness, and misuse tests.
7. Immune-readiness gate.
8. Compatibility and provenance checks.
9. Independent review and approval.
10. Limited release, monitoring, and rollback.

## 6. Generational evolution
The Generation Manager creates versioned successors. A successor may inherit:
- validated GDM records;
- approved knowledge artifacts;
- compatible module contracts;
- tested operating policies;
- provenance and lessons from failed experiments.

It must not blindly inherit:
- unverified memory;
- experimental modules;
- revoked defenses;
- credentials or unrestricted authority;
- incompatible assumptions or stale dependencies.

Inheritance should be explicit, traceable, and reversible. Every generation is tested against regression suites before promotion.

## 7. Evidence requirements
For each knowledge item or proposed capability, record source, date, extraction method, confidence, corroboration, contradictions, license/usage constraints, and test results. Distinguish source facts, model inferences, hypotheses, and speculation.

## 8. Metrics
Measure factual grounding, source traceability, hypothesis usefulness, idea diversity, reproducibility, experiment cost, capability reliability, false-block rate, missed-risk rate, and post-release regressions.

---
Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.


## Evidence & Governance Center — promotion review slice

The new governance PoC consumes the canonical maturity report, its content-addressed evidence provenance record, and a GitHub pull-request review response. It verifies the exact report digest, requires an accepted evidence record, checks that the reviewer is on an externally governed numeric account allowlist and is distinct from the collector, and binds the review to the exact repository, PR, and commit SHA.

A successful result records approval for promotion review only. It does not merge code, deploy a capability, grant runtime permissions, or authorize execution. GitHub account IDs and review attribution do not prove legal identity, organizational independence, or signing-key ownership. The helper performs no network access; the caller must supply the genuine GitHub API response.


## Integrated module promotion bundle

The governance package now provides `authorize_module_promotion(...)`, which composes the existing static NMC validator, maturity report verifier, evidence provenance, and GitHub review attestation. It requires the module ID to match the maturity report's capability ID, the manifest lifecycle state to be validated or approved, the actual artifact digest to match the manifest, and an accepted provenance record to bind the combined manifest/artifact/maturity bundle. The reviewer must be allowlisted, distinct from the collector, and approve the exact repository, PR, and commit.

The authorization records promotion approval only. It does not activate the module, grant runtime permissions, deploy, or execute. A separate future activation controller must enforce the approved artifact and policy at runtime.


## Capability Factory — proposal scaffold PoC

`generate_capability_scaffold(proposal)` produces a deterministic, reviewable proposal bundle containing a proposal record, README, test plan, and intentionally incomplete NMC manifest template.

- Requires a NEXVITA module ID, purpose, testable hypothesis, risk tier, explicit inputs/outputs, failure modes, recovery strategy, and requested permissions.
- Rejects unknown fields, unsafe identifiers, duplicate inputs/outputs/permissions, and malformed permission shapes.
- Emits no executable source code and performs no repository writes, imports, installs, or deployments.
- The NMC template retains a `PENDING` artifact digest and therefore cannot pass the NMC validator until a real artifact is built and verified.
- Output is proposed-only; execution is always disabled. The factory does not approve, validate, or promote the capability.


## Capability Factory — NMC finalization gate

`finalize_capability_manifest(...)` replaces the scaffold's PENDING artifact digest with a supplied SHA-256 and calls the canonical NMC static validator. It returns the candidate manifest and validation report without changing the lifecycle state from `proposed`. A valid NMC result is only structural/compatibility/permission-contract evidence; maturity, provenance, independent approval, and promotion authorization remain separate gates. Execution remains disabled.


## Generation Manager — successor inheritance plan PoC

`build_successor_generation_plan(...)` constructs a deterministic successor plan from artifacts explicitly supplied for the exact parent generation. Only validated/approved, compatible, integrity-verified, non-revoked artifacts are inherited. Experimental, proposed, deprecated, revoked, incompatible, unverified, and non-parent artifacts are recorded as excluded with reasons.

- Artifact and evidence SHA-256 references are required.
- Ancestor traversal is not inferred; artifacts must identify the exact parent generation.
- The plan binds inherited/excluded decisions into a SHA-256 digest.
- The plan grants no permissions and cannot activate or execute a generation. Caller-supplied artifact status and evidence provenance remain trust limitations.


## Knowledge Fusion Engine — evidence synthesis PoC

`fuse_evidence(evidence_records)` groups source-attributed evidence by stable claim ID and preserves supporting and contradicting positions. It distinguishes corroboration across multiple declared source groups, independent contestation, conflicts inside one source group, and single-source evidence.

- Duplicate evidence IDs and repeated source IDs for the same claim are rejected.
- Every record requires a source content SHA-256, source group, source type, license label, stance, and caller-assessed confidence weight.
- Confidence is retained as a caller-assessed weight, not interpreted as probability. Source-group independence, source authenticity, content truth, and license claims are not independently verified.
- The engine does not browse, scrape, or infer missing evidence; it emits a deterministic bundle digest and explicit limitations.


## Self-Discovery Lab — capability profile PoC

`build_capability_profile(inventory, desired_capabilities=...)` summarizes an explicitly supplied component inventory. It classifies each component as verified implementation, unverified implementation, planned/experimental, deprecated, or revoked; aggregates capability coverage; identifies requested capabilities with no listed owner; and preserves known limitations.

- A verified implementation requires a validated/approved/active lifecycle state, passed tests, an integrity-verified flag, and a valid artifact SHA-256.
- The profiler does not scan the repository, import modules, inspect runtime state, or independently verify the supplied inventory.
- Missing capabilities are gaps in the supplied inventory, not proof that no implementation exists elsewhere.


## Experiment Lab — reproducible protocol PoC

`build_experiment_protocol(specification)` creates a deterministic, synthetic-only experiment protocol from a hypothesis, primary metric, direction, minimum effect, sample count, seed, baseline/treatment labels, and guardrails.

- Rejects unsafe identifiers, duplicate guardrails, invalid sample sizes/seeds, and non-synthetic data boundaries.
- Produces ordered analysis steps and an immutable SHA-256 protocol digest.
- The builder does not run experiments or claim statistical significance; synthetic results cannot establish real-world effectiveness.
