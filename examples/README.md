# Examples

**Status:** Two runnable synthetic demonstrations.

## Ownership
Examples are minimal, reproducible entry points that show how to run existing canonical package functionality. They must not contain a second implementation of domain logic.

Current examples:
- `run_generation_demo.py`: runs a seeded experiment and repeated cohorts, then writes generated JSON and checksum files under `artifacts/`.
- `run_immune_runtime_scenario.py`: runs the full runtime integrity cycle (baseline, breach, detect, quarantine, restore, verify, immunity report) inside one temporary directory and prints stage timings, evidence sizes, and memory peaks. It writes nothing outside that directory and never touches a real system file.

Keep examples safe, bounded, deterministic, and clearly labeled as simulations. Update the canonical quick-start when the invocation changes.
