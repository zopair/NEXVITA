# Contracts

**Status:** Specification exists; machine-readable schema and validators are pending.

## Purpose
Define stable agreements between digital organs so that each module can be independently tested, replaced, versioned, and integrated.

## Contract responsibilities
Identity, purpose, version, compatibility, schema-defined inputs/outputs, permissions, dependencies, health signals, failure behavior, evidence, provenance, integrity, rollback, and recovery.

## Canonical source
- `docs/MODULE_CONTRACT.md` is the current human-readable source of truth.

Future JSON Schemas and validators belong here. Do not create alternate contract definitions inside individual systems; subsystem-specific extensions must reference the shared contract.
