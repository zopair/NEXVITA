# Contracts

**Status:** Human-readable module contract plus machine-readable module, evidence, checkpoint, trust-policy, maturity, promotion, and healthcare-simulation schemas; static NMC validation is implemented.

## Purpose
Define stable agreements between digital organs so that each module can be independently tested, replaced, versioned, and integrated.

## Contract responsibilities
Identity, purpose, version, compatibility, schema-defined inputs/outputs, permissions, dependencies, health signals, failure behavior, evidence, provenance, integrity, rollback, and recovery.

## Canonical source
- `docs/MODULE_CONTRACT.md` is the current human-readable source of truth.
- `evidence-provenance.schema.json` defines evidence source, collection, and review metadata.
- `gdm-checkpoint.schema.json` defines the local ledger checkpoint manifest.
- `trust-authorization-policy.schema.json` defines externally governed GitHub account-ID allowlists for checkpoint commit actors and evidence reviewers.
- `health-observation.schema.json` defines synthetic operational observations and baselines.
- `diagnosis-report.schema.json` defines deterministic differential-hypothesis reports.
- `recovery-plan.schema.json` defines proposed, snapshot-bound minimum recovery actions.
- `organ-transplant-receipt.schema.json` defines synthetic replacement, trust-revocation, and rollback outcomes.
- `medical-history-snapshot.schema.json` defines an immutable synthetic healthcare timeline with per-event hash chaining and previous-snapshot linkage.

Future JSON Schemas and validators belong here. Do not create alternate contract definitions inside individual systems; subsystem-specific extensions must reference the shared contract.

- `immune-maturity-report.schema.json`: evidence-based, non-executing capability readiness report contract.

- `capability-promotion-authorization.schema.json`: promotion-only authorization bound to an accepted maturity report and allowlisted GitHub PR review.

- `module-contract.schema.json`: machine-readable NEXVITA Module Contract (NMC) manifest.


The initial NMC manifest schema and static validator are implemented in `contracts/module-contract.schema.json` and `src/nexvita_governance/module_contract.py`. Runtime module enforcement and dynamic dependency resolution remain future work.

- `module-promotion-authorization.schema.json`: authorization binding a validated module manifest, artifact digest, maturity report, and allowlisted GitHub PR review.
