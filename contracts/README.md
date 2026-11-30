# Contracts

**Status:** Human-readable contract plus initial machine-readable evidence and checkpoint schemas; broader module-contract validation remains pending.

## Purpose
Define stable agreements between digital organs so that each module can be independently tested, replaced, versioned, and integrated.

## Contract responsibilities
Identity, purpose, version, compatibility, schema-defined inputs/outputs, permissions, dependencies, health signals, failure behavior, evidence, provenance, integrity, rollback, and recovery.

## Canonical source
- `docs/MODULE_CONTRACT.md` is the current human-readable source of truth.
- `evidence-provenance.schema.json` defines evidence source, collection, and review metadata.
- `gdm-checkpoint.schema.json` defines the local ledger checkpoint manifest.
- `trust-authorization-policy.schema.json` defines externally governed GitHub account-ID allowlists for checkpoint commit actors and evidence reviewers.

Future JSON Schemas and validators belong here. Do not create alternate contract definitions inside individual systems; subsystem-specific extensions must reference the shared contract.
