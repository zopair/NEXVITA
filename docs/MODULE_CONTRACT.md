# NEXVITA Module Contract (NMC)
**Status:** Initial NMC proposal; evidence provenance and GDM checkpoint schemas/helpers are partially implemented. Full module-manifest schema and compatibility validator remain pending.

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

A GitHub anchor is accepted by the helper only when all of the following are supplied from the GitHub API:
- the exact repository and commit URL match;
- the commit SHA is structurally valid;
- GitHub reports `commit.verification.verified = true`;
- the commit file list contains the expected checkpoint path;
- the retrieved file content parses to exactly the checkpoint manifest.

This establishes a GitHub-reported signed-commit anchor. It does not prove that the signer was an authorized independent reviewer; signer authorization remains a separate governance decision. Unsigned commits, unverified signatures, missing files, or mismatched content fail closed. The helper performs no network access itself.

## 8. Compatibility validation
Check contract version, input/output schema compatibility, dependency constraints, permission changes, data migration, and known revoked artifacts. Test both forward compatibility where supported and safe rejection of unsupported versions.

---
Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
