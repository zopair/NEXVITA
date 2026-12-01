# NEXVITA — Digital Immune System (PROJECT IMMUNE)

## 1. Mission
Provide layered protection for the entity's inputs, memory, tools, modules, permissions, and trusted operation. Immunity is continuous and evolves alongside capability, but never by self-authorizing changes to its own trust root.

## 2. Components
- **Immune Core:** protected baseline policies, trust anchors, permission ceilings, and emergency isolation rules.
- **Threat Detection:** correlates suspicious inputs, behavior, integrity changes, and anomalous authority use.
- **Immune Response Controller:** chooses alert, restrict, quarantine, or approved recovery actions.
- **Immune Vaccine Factory:** produces safe synthetic challenges and candidate defenses.
- **Genetic Defense Memory (GDM):** stores validated reusable defensive knowledge.
- **Immune Maturity Engine:** checks whether defenses are adequate for the risk of a proposed capability.
- **Defense Audit:** records evidence, versions, decisions, false positives, failures, and revocations.

## 3. GDM data model
A defense record should include:
- defense_id and schema_version
- threat_family and scenario_description
- detection_signals and confidence_limits
- containment_strategy and recovery_strategy
- prerequisites and required_permissions
- validation_suite and test_results
- benign_lookalike_results and false_positive_rate
- source/provenance and originating_generation
- created_at, version, integrity_hash, signature (when signing is implemented)
- limitations, expiry/review conditions, dependencies
- approval_state and revocation_status

### Memory layers
1. Core Defense Genome — protected rules and trust boundaries.
2. Acquired Defense Memory — validated learned defenses.
3. Defense Response Library — reusable response procedures.
4. Defense Evolution Record — lineage and audit history.

### Current PoC implementation boundary

The first prototype stores validated defense records in a local JSONL append-only event ledger. Acquisition and revocation are separate events; SHA-256 hashes chain events, and child generations record parent-specific inherited defense IDs and a snapshot digest. The current ledger is single-writer, unsigned, and does not authenticate evidence provenance or signer identity. It is not a production trust store or distributed audit system.

### Permanent Defense Acquisition
A candidate lesson becomes permanent only after independent validation across varied synthetic cases, benign lookalikes, mutation variants, regression tests, and documented limitations. It must be revocable. The system must not treat its own unverified conclusions as trusted evidence.

## 4. Vaccine Factory workflow
1. Generate a threat hypothesis.
2. Convert it into a harmless synthetic scenario.
3. Execute in a disposable isolated chamber with no production credentials.
4. Record whether the detector identifies it.
5. Observe containment and recovery.
6. Generate a candidate response strategy.
7. Validate against multiple variants and benign controls.
8. Check false positives, regressions, and operational cost.
9. Submit evidence for independent approval.
10. Admit to GDM only when criteria pass.

Possible outcomes: validated defense; partially effective defense with explicit scope; rejected/failed candidate. A factory cannot certify its own output.

## 5. Initial synthetic threat catalog
- Prompt injection in untrusted content.
- Memory poisoning and fabricated provenance.
- Tool parameter tampering.
- Unauthorized permission expansion.
- Integrity mismatch in a stored artifact.
- Malicious or incompatible module update.
- Dependency substitution.
- Failed recovery / rollback.
All tests must be local simulations. Do not run live malware or target third-party systems.

## 6. Immune maturity model
Developmental labels are metaphors for readiness:
- Infant: basic boundaries and telemetry.
- Child: repeatable detection and isolation for known cases.
- Adolescent: validated response library and regression testing.
- Adult: inherited defense memory, compatibility checks, and recovery drills.
- Advanced Maturity: independently evaluated coverage across broader scenarios.

A maturity claim must be accompanied by a capability matrix, test set, known gaps, and confidence limits. A stage is not a guarantee of safety.

## 7. Immunity-before-evolution gate
For each proposed capability:
- classify data access, tool authority, network reach, persistence, and potential impact;
- define threats and misuse paths;
- map required controls;
- run tests against the proposed control set;
- block promotion if evidence is insufficient;
- improve defenses and repeat validation.

## 8. Anti-poisoning controls
- Never admit a defense from one incident alone.
- Test variants and benign lookalikes.
- Store source, provenance, version, hash, and test artifacts.
- Keep trusted baselines outside the candidate module's write authority.
- Use append-only history where practical. The first PoC uses a single-writer local JSONL event log with SHA-256 hash chaining; this is tamper-evident only while a trusted chain head is retained independently and is not a digital signature.
- Separate candidate, validated, deprecated, and revoked states.
- Provide a correction and revocation path.
- Review inherited defenses for compatibility and stale assumptions.

## 9. Key metrics
Detection recall; precision; false-positive rate; time to detect; time to contain; recovery success; mutation robustness; regression rate; memory growth; validation cost; and performance degradation.

## 10. Important limitation
No immune system can guarantee detection of every unknown threat. The objective is measurable resilience, reuse of validated lessons, faster response, and transparent uncertainty—not invulnerability.

---
Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.


## Generation-scoped active defense projection

The canonical GDM ledger exposes `active_defenses_for_generation(generation)`. It verifies the hash chain, replays only the selected generation's inherited/acquired defense IDs, applies global revocations, and rechecks each active record's validation flag and content digest. This projection is the preferred source for healthcare recovery readiness; a caller-provided defense list is a lower-level interface with a caller-completeness limitation.

This does not turn the local JSONL ledger into an authenticated audit system. It remains unsigned and single-writer, and SHA-256 does not prove who authored an event.


## Semantic ledger verification

The GDM ledger verifies both its event hash chain and event meaning. It accepts only the known generation/acquisition/revocation event types with exact payload shapes, validates defense records and source generations, checks that revocations refer to active acquired records, and recomputes each generation's inherited defense set and parent-state digest. A manifest cannot add a sibling-only defense without failing replay, even if the event chain is recomputed.

This is semantic consistency and tamper detection, not writer authentication. A fully rewritten, internally consistent ledger can still be forged without an independent authenticated anchor.


## Synthetic immune vaccine factory — PoC slice

The isolated PoC adds `build_synthetic_vaccine_batch(seed, threat_family)` to the existing experiment owner. It generates deterministic, synthetic-only training and evaluation cases: malicious positives, same-family benign hard negatives, ordinary benign controls, simple mutations, and an unseen family. The batch includes a reproducible SHA-256 manifest.

The factory has no admission authority. A separate validation gate evaluates the candidate against the batch. The current substring detector is expected to fail the hard-negative gate when benign examples contain the same indicator; rejection is the intended safe result, not a factory defect. No malware, live attack, external target, or production system is involved.


## Immune maturity gate — synthetic PoC

The new `assess_capability_readiness(...)` function evaluates a proposed capability against a named GDM generation. It applies fixed evidence thresholds by risk tier (low, medium, high, critical), requires a validated active defense for every declared threat family, and blocks permission requests outside a supplied permission ceiling. The report binds the selected generation and verified ledger-head digest.

A `ready` result means only that the synthetic PoC's configured checks passed. It is not authorization: `approval_required` is always true and `execution_permitted` is always false. The permission ceiling must come from a separately governed source; the assessment cannot authenticate that source. The report contract is `contracts/immune-maturity-report.schema.json`.


## Intelligence–Immunity Balance Engine (IIBE) — synthetic PoC

`evaluate_intelligence_immunity_balance(metrics, policy)` evaluates declared aggregate metrics against an explicit caller-supplied policy. It reports one of five review-only decisions: `insufficient_evidence`, `immunity_first`, `calibrate_false_positives`, `restricted_novelty`, or `balanced`.

- Uses minimum sample count, detection rate, false-positive rate, false-negative rate, recovery success, and novel-threat generalization.
- Validates exact input fields and finite 0–1 rates; invalid or missing evidence is rejected rather than clamped or guessed.
- Returns ordered reasons and a SHA-256 digest binding the metrics, policy, and decision.
- Even `balanced` never authorizes capability adoption or execution. The evaluator does not collect telemetry, run defenses, or prove real-world effectiveness.
- Results are only as reliable as the caller-supplied data, measurement design, and policy thresholds; synthetic metrics must be labeled as synthetic.
