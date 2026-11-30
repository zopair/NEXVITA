# Digital Immune System — PROJECT IMMUNE

**Status:** Partial; the first deterministic synthetic PoC is implemented. Not a production security product.

## Purpose
Observe threat signals, validate defensive responses, preserve verified defensive experience, and make immune readiness a prerequisite for capability evolution.

## Scope
- Immune Core and protected baseline
- Threat Detection
- Immune Vaccine Factory (safe synthetic scenarios)
- Genetic Defense Memory (GDM)
- Permanent Defense Acquisition (PDA)
- Immune Maturity Engine

## Existing implementation — canonical paths
- `src/nexvita_immune/memory.py`: threat/defense records, validation, integrity, in-memory inheritance.
- `src/nexvita_immune/ledger.py`: append-only local GDM event ledger and generation lineage.
- `src/nexvita_immune/experiment.py`: seeded cohorts and repeated experiment summaries.
- `tests/test_immune_memory.py`, `tests/test_ledger.py`, `tests/test_experiment.py`: current test suites.

Do not copy these files into this directory. This charter describes system ownership; the Python package remains the canonical implementation until a reviewed package migration.

## Current limitations
Rule-based string matching; synthetic test data; false positives on benign lookalikes; no demonstrated generalization to mutations or unseen families; unsigned single-writer ledger; no real monitoring, containment, or remediation.

## Canonical references
- `docs/IMMUNE_SYSTEM.md`
- `docs/DIGITAL_RESILIENCE_LAB_SPEC.md`
- `docs/POC_AND_EXPERIMENTS.md`
- `docs/IMPLEMENTATION_STATUS.md`
