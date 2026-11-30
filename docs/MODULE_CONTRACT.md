# NEXVITA Module Contract (NMC)
**Status:** Initial proposal — schema and implementation pending.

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

## 7. Compatibility validation
Check contract version, input/output schema compatibility, dependency constraints, permission changes, data migration, and known revoked artifacts. Test both forward compatibility where supported and safe rejection of unsupported versions.

---
Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
