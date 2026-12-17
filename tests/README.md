# Tests

**Status:** Automated tests cover the current synthetic immune-memory PoC.

## Test ownership
- `test_immune_memory.py` tests candidate validation, integrity, and memory behavior.
- `test_ledger.py` tests append-only history, replay integrity, revocation, and generation lineage.
- `test_experiment.py` tests seeded cohorts, controls, known limitations, and repeated summaries.
- `test_provenance.py` tests evidence provenance, GDM checkpoint integrity, allowlisted checkpoint commit actors, and GitHub PR review attestation boundaries.
- `test_healthcare.py` tests synthetic health observations, differential hypotheses, minimum-action recovery, snapshot integrity, rollback, and organ-transplant safety boundaries.
- `test_healthcare_history.py` tests chronological immutable history snapshots, event hash chaining, snapshot linkage, append-only behavior, and tamper rejection.
- `test_linux_runtime_immunity.py` tests the process-level runtime immunity cycle: environment facts and their evidence, pid-reuse identity, refusing to signal a foreign process, heartbeat and health observation, detection of every injected fault, evidence that is not trusted merely because it exists, restore-before-restart gating, restart-loop limits, orphan detection with a negative control, the F01-F16 matrix, and the run report. It starts real child processes inside `tmp_path` and asserts that none survive.
- `test_runtime_self_healing.py` tests the sandboxed runtime integrity cycle: golden baseline, modification/deletion/addition/permission detection, quarantine evidence preservation, verified restore, symlink and path-traversal rejection, baseline tampering, recovery-failure honesty, repeated-incident evidence retention, and immunity report completeness. Every test writes only inside `tmp_path`.

## Rules
- Add or extend tests in the existing suite that owns the behavior; do not create a duplicate test file for the same contract.
- Prefer deterministic, bounded, synthetic tests.
- Test negative cases and limitations, not only happy paths.
- A passing unit test does not prove real-world security or medical effectiveness.
- Run `python -m pytest` locally where possible and confirm the relevant GitHub Actions run before claiming CI success.
