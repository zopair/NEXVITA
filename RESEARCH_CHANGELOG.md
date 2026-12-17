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

## 2026-12-17 — Statistical reconciliation (derived document)

**Why:** the validation documents mixed two units. "Fault trials" and "fault incidents"
were used interchangeably, and the detection latency figure had been taken from one
bundle's metrics and labelled as the whole campaign.

**Recomputed from the raw evidence** (archive SHA-256 `37930d5f...` unchanged before and
after):

- 475 trials; 40 clean, 25 cleanup (H16), 15 capability-refusal (H19), **395 fault trials**.
- **475 fault incidents**, not 425: H12 runs three incidents per trial (25 trials, 50
  extra) as well as H18 (15 trials, 30 extra). 395 + 50 + 30 = 475. Total incidents 515,
  all unique, 0 duplicates.
- 475 of 475 fault incidents detected; 0 undetected; 0 false alarms on the 40 clean trials.
- Detection latency, trial level: n=395, mean 0.648 ms, 95% CI 0.633-0.662, median 0.615,
  range 0.481-1.692, stdev 0.147.
- Detection latency, incident level: n=475, mean 0.676 ms, cluster bootstrap (10 000
  resamples over Trial IDs, seed 20261217) 95% CI 0.660-0.692, median 0.634, range
  0.481-2.091, stdev 0.181.
- The previously published 0.813 ms with n=425 does not reproduce: it was the H01-H06
  bundle's metrics, not the campaign, and 425 was neither unit.

**Added:** `reports/STATISTICAL_RECONCILIATION.md`,
`research/evidence/statistical-reconciliation-2026-12-17.json`,
`tests/test_statistical_reconciliation.py` (13 tests that recompute the numbers from the
archive and fail if a document drifts from the data).

**Changed:** `SCIENTIFIC_VALIDATION.md`, `PORTABLE_RUNTIME_VALIDATION.md`,
`research/evidence/README.md` - corrected counts and latency, with a pointer to the
reconciliation.

**Not changed:** any raw evidence file, the archive, the earlier branches, `main`.
**Still NOT EXECUTED:** every host test.


## 2026-12-17 — Heartbeat observation semantics

- The post-merge CI run exposed intermittent false failures when the health observer read the same current heartbeat more than once between agent writes.
- Repeated observations are now treated as non-regressions; only a decreasing sequence fails monotonicity. Required forward progress remains enforced separately by the minimum sequence-advance check.
- Added a deterministic regression test with repeated sequence reads and a bounded advancing sequence.
- This changes observation semantics only; it does not weaken the heartbeat freshness or progress requirements.
