# Examples

**Status:** Four runnable synthetic demonstrations.

## Ownership
Examples are minimal, reproducible entry points that show how to run existing canonical package functionality. They must not contain a second implementation of domain logic.

Current examples:
- `run_generation_demo.py`: runs a seeded experiment and repeated cohorts, then writes generated JSON and checksum files under `artifacts/`.
- `run_immune_runtime_scenario.py`: runs the full runtime integrity cycle (baseline, breach, detect, quarantine, restore, verify, immunity report) inside one temporary directory and prints stage timings, evidence sizes, and memory peaks. It writes nothing outside that directory and never touches a real system file.
- `run_linux_runtime_immune_poc.py`: runs the process-level immunity cycle (environment facts, synthetic agent, baseline, start, fault, detect, evidence, contain, restore, restart, health proof, report, cleanup) plus the F01-F16 fault matrix. Every process it starts is bounded by rlimits and stopped before it exits.

- `run_operational_immunity_experiment.py`: runs NEXVITA Operational Immunity Experiment v1 — the sixteen scenarios re-run as REPRODUCED, a longer clean run with a stated window and sample count, repeated faults until the restart ceiling, a bystander process that must survive, and an orphan count after cleanup. It writes `operational-immunity-experiment.json` with the report's SHA-256 and exits non-zero if any section fails.

Keep examples safe, bounded, deterministic, and clearly labeled as simulations. Update the canonical quick-start when the invocation changes.
