# NEXVITA Module Contract (NMC)
**Status:** NMC manifest schema and static compatibility validator are implemented and merged into `main`; broader runtime compatibility and contract enforcement remain future work.

## 1. Purpose
NMC is the common interface and evidence contract for every digital organ. It enables independent development, testing, replacement, and compatibility checking.

## 2. Required module manifest
Each module must declare:
- `module_id`: stable unique identifier.
- `name` and `purpose`.
- `version`: semantic version.
- `contract_version`.
- `compatibility`: supported NEXVITA and dependency versions.
- `inputs` and `outputs`: JSON Schema references.
- `permissions`: explicit allowed actions and resource scopes.
- `dependencies`: names, version constraints, and integrity expectations.
- `health_signals`: observable status indicators.
- `failure_modes`: known failures and safe behavior.
- `recovery`: backup, rollback, restart, or replacement procedure.
- `evidence`: tests, reports, provenance, and validation status.
- `integrity`: SHA-256 of released artifacts.
- `lineage`: origin generation, source revision, and parent artifacts.

## 3. Interface rules
- Inputs are untrusted unless explicitly validated.
- Outputs must conform to declared schemas.
- Permissions default to deny; request only what is necessary.
- No module can silently expand its own permissions.
- Unknown contract versions fail closed for protected operations.
- Breaking changes require a major version and migration plan.
- Module health reports are observations, not proof of integrity.
- Experimental and production-trusted module states are separate.

## 4. Lifecycle states
`proposed → experimental → validated → approved → active → deprecated → revoked`

Transitions require recorded evidence and authorized approval. A revoked module or dependency must not remain trusted through stale cache or inherited records.

## 5. Minimal example manifest
```json
{
  "module_id": "nexvita.example.health-sensor",
  "name": "Example Health Sensor",
  "purpose": "Emit synthetic component health observations",
  "version": "0.1.0",
  "contract_version": "0.1",
  "compatibility": {
    "nexvita": "0.1.x"
  },
  "inputs": [],
  "outputs": [
    {
      "name": "health_observation",
      "schema": "schemas/health-observation.schema.json"
    }
  ],
  "permissions": [],
  "dependencies": [],
  "health_signals": ["status", "last_observation_at"],
  "failure_modes": ["stale_observation", "invalid_payload"],
  "recovery": {
    "strategy": "disable_sensor_and_preserve_last_valid_record"
  },
  "evidence": {
    "status": "experimental",
    "tests": []
  },
  "integrity": {
    "algorithm": "sha256",
    "artifact_hash": "PENDING"
  },
  "lineage": {
    "generation": "prototype-0"
  }
}
```

## 6. Evidence bundle
A release candidate should include manifest, schemas, test report, dependency inventory, provenance, integrity hashes, known limitations, and rollback instructions.

## 7. Evidence provenance and checkpoint anchoring

Evidence records use `contracts/evidence-provenance.schema.json` and the canonical implementation in `src/nexvita_immune/provenance.py`. Each record identifies the source type/reference, content SHA-256, collection timestamp, collector, acquisition method, and explicit review state. Accepted or rejected evidence requires a reviewer identifier and review timestamp; pending evidence must not carry reviewer claims.

A content hash proves that the recorded bytes match a digest. It does **not** authenticate the source, collector, reviewer, or timestamp. A reviewer identifier is descriptive metadata until backed by a verified identity/signature mechanism.

GDM checkpoints use `contracts/gdm-checkpoint.schema.json`. A checkpoint captures the exact ledger file digest, event count, event-chain head, creation time, and optional previous checkpoint digest. It is a snapshot, not a mutation of the ledger. Any later ledger write invalidates verification against the earlier checkpoint, as intended.

A GitHub checkpoint anchor is accepted only when the caller supplies the exact repository commit metadata and checkpoint content from the GitHub API, and:
- the repository and commit URL match the requested repository and commit SHA;
- GitHub reports `commit.verification.verified = true`;
- the commit lists the expected checkpoint file and the retrieved JSON equals the manifest;
- the GitHub-associated author and committer account IDs are numeric, equal, and present in the externally governed `authorized_commit_actor_account_ids` allowlist.

The policy shape is defined by `contracts/trust-authorization-policy.schema.json`. The protected system cannot create or modify its own allowlist. A matching GitHub account attribution plus a GitHub-verified signature is a stronger checkpoint policy gate, but it is not proof of legal identity, organizational authority, or the cryptographic key's beneficial owner. Key-level signer attribution and independent trusted timestamping remain open governance/research work. The helper performs no network access itself.

Evidence review can be bound to an actual GitHub pull-request review response using `verify_github_review_attestation`. It requires:
- an exact repository and pull-request number;
- a reviewer account ID in the externally governed `authorized_reviewer_account_ids` allowlist;
- the evidence provenance record itself to pass `verify_evidence_provenance`;
- the reviewer's GitHub login to match that record's `reviewer_id`;
- the recorded collector to use `collector_id = github:<collector_account_id>`, with collector and reviewer account IDs different;
- the review's `commit_id` to equal the caller-supplied expected commit SHA;
- the reviewer account to differ from the collector account;
- `APPROVED` for an accepted evidence record, or `CHANGES_REQUESTED` for a rejected record;
- a valid reviewed commit SHA, submission timestamp, and matching API/HTML PR URLs.

The receipt records GitHub-attributed account identity and the reviewed commit. It does not establish legal identity, employment, organizational independence, or a separate cryptographic reviewer signature. Callers must obtain review and commit payloads directly from the GitHub API over HTTPS; the helpers do not fetch network data and must not treat arbitrary caller-supplied JSON as an authenticated API response.

## 8. Healthcare simulation contracts

The healthcare simulation uses four closed JSON contracts:
- `contracts/health-observation.schema.json`: synthetic observation, baseline, timestamp, and evidence digest;
- `contracts/diagnosis-report.schema.json`: rule-based differential hypotheses and explicit `health_certified = false`;
- `contracts/recovery-plan.schema.json`: proposed minimum action bound to a component snapshot and mandatory rollback;
- `contracts/organ-transplant-receipt.schema.json`: replacement verification, old-component trust revocation, migration/cutover result, and evidence preservation;
- `contracts/medical-history-snapshot.schema.json`: immutable event timeline, per-event hash chain, and previous-snapshot linkage.

The canonical healthcare owners are `src/nexvita_healthcare/simulation.py` and `src/nexvita_healthcare/history.py`. The history helper creates new snapshots rather than mutating prior ones; each event is linked to its predecessor and each snapshot links to its previous snapshot. It accepts synthetic records only. Recovery requires an explicit authorization input and simulates postconditions; it performs no process, package, filesystem, or network operation. Transplant simulation requires the failed component to be isolated and forensic evidence preserved, rejects unverified or incompatible replacements and permission expansion, and never restores trust to the compromised component. Failed cutover returns to a safe isolated/degraded state.

Thresholds and confidence values are deterministic PoC heuristics, not clinically or operationally calibrated metrics. A no-anomaly result is not a health certificate. This module is not a medical diagnostic product or live remediation engine.

## 9. Compatibility validation
Check contract version, input/output schema compatibility, dependency constraints, permission changes, data migration, and known revoked artifacts. Test both forward compatibility where supported and safe rejection of unsupported versions.

---
Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.


## 8. Executable static validation slice (pending PR)

The isolated `poc/module-contract-validator` branch adds `contracts/module-contract.schema.json` and `src/nexvita_governance/module_contract.py`. The validator checks the manifest's required/unknown fields, module identity, semantic version, supported contract version, NEXVITA compatibility, safe relative schema references, dependency version/digest expectations, health and failure declarations, recovery strategy, evidence status/test reports, artifact digest, lineage, and requested permissions against a supplied permission ceiling.

Supported compatibility constraints are deliberately limited to exact `MAJOR.MINOR.PATCH` or `MAJOR.MINOR.x`; unsupported range syntax fails closed. Dependency availability is checked only when a caller supplies the dependency inventory. Permission ceilings and dependency inventories are trusted policy inputs and are not authenticated by the validator.

The validator is static: it does not import, execute, install, or deploy modules. It always reports `execution_permitted=false`. A valid manifest is not a maturity approval or promotion authorization; the separate maturity and governance gates still apply.


## 9. Implementation status

The initial static NMC schema and validator are merged into `main` through PR #18. CI run #154 passed 175 tests. Runtime contract enforcement, dynamic compatibility negotiation, signed artifact provenance, and actual module activation remain future work. The current validator is static and non-executing.


## 10. Promotion integration

PR #20 adds `authorize_module_promotion(...)` in the governance package. It composes NMC validation, maturity readiness, actual artifact digest verification, content-addressed evidence provenance, and allowlisted GitHub review. The reviewer must be distinct from the collector and approve the exact commit. The authorization binds the manifest digest, artifact digest, and maturity report digest. It authorizes promotion review only and does not activate or execute a module. CI run #156 passed 182 tests.
