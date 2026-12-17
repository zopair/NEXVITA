# Research Changelog

**Branch:** `research/linux-host-independent-validation-v1`
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

## 2026-12-17 — Independent validation and reproducible evidence

**Added**

- `src/nexvita_immune/host_evidence.py`: raw environment evidence collection and
  three-way classification (LINUX_HOST / LINUX_CONTAINER / UNSUPPORTED) with a written
  rule, per-indicator provenance, confidence, and the exact missing proof for a host
  verdict. Classified this environment as LINUX_CONTAINER, high confidence, 5 container
  indicators and 0 host indicators.
- `src/nexvita_evidence_verify/`: independent verifier package and the
  `nexvita-evidence-verify` console script. It shares no hashing, chain or schema code
  with `nexvita_immune`; a test asserts that independence.
- `experiments/linux-host/`: `run_experiment.py` (campaign runner, evidence bundle,
  manifest, statistics), `host_scenarios.py` (H01–H21), `verify_results.py`,
  `config.example.json`, `README.md`.
- `tests/test_evidence_verifier.py`: 12 tests, including six corruption classes and a
  copy of a real committed bundle.
- Documents: `SCIENTIFIC_VALIDATION.md`, `LINUX_HOST_RESULTS.md`, `CONTAINER_VS_HOST.md`,
  `PORTABLE_RUNTIME_VALIDATION.md`, `EVIDENCE_AND_REPRODUCIBILITY.md`,
  `CLAIMS_AND_LIMITATIONS.md`, `THREAT_MODEL.md`, this changelog.
- `research/evidence/`: four verified evidence bundles, 475 trials in total.

**Changed**

- `pyproject.toml`: added the `nexvita-evidence-verify` entry point.
- `.gitignore`: research run outputs (`results/`) are generated, not committed; the
  committed bundles live under `research/evidence/`.

**Not done, deliberately**

- The Linux host campaign. The environment is a container; H01–H21 are recorded as
  container results and the host campaign as NOT EXECUTED with requirements listed.
- No new immunity features. This stage adds evidence, not capability.

**Defects found and fixed during the stage**

1. The runner's first version derived incident records from trial summaries rather than
   the event log, so a report could describe a stage its events did not contain. Records
   are now derived from the event log.
2. The manifest excluded only the verification report, so it listed itself. Fixed.
3. H03's stall injection was inherited by the restarted agent, so the scenario failed
   for the wrong reason. The one-shot injection is now cleared before the recovery
   cycle.
4. H13 wrote into a read-only clean copy without changing its mode; fixed.
5. H14 tampered a file by string replacement that did not match the record format; it
   now edits a hashed field and proves the chain broke before the cycle runs.
6. H19 asserted a stop decision on an unstarted supervisor; it now checks the
   registered-process path and the bystander.
7. Early campaign attempts were killed by the 115-second call cap and left incomplete
   bundles. They were deleted, not merged, and the campaign was re-run in four
   self-contained groups. The committed bundles are complete and verified.
