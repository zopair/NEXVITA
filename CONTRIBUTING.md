# Contributing

NEXVITA is a research proof of concept with a strict evidence bar. A change that adds a capability without a way to verify it is not ready, and a change that makes a claim the repository cannot prove is rejected.

## Ground rules

1. **No runtime dependencies.** The gate and the tools import only the Python standard library and `sqlite3`. A pull request that adds a runtime dependency needs the owner's agreement first, and the answer is usually no.
2. **No unproven claims.** No production-readiness, certification, firewall, field-performance or superiority claim. Results from the synthetic simulator are labelled synthetic wherever they appear.
3. **No historical evidence edits.** Files under `reports/`, `research/evidence/` and `docs/archive/` record what was measured on a specific commit and environment. Add a new report instead of editing an old one.
4. **Label the evidence.** Every pull request picks one label from the template: `VERIFIED`, `NOT VERIFIED`, `NOT EXECUTED`, `HISTORICAL RESULT` or `PROPOSAL`. The label is a statement about what you actually ran.
5. **One capability, one owner.** Extend the existing module, contract or document. Do not create a second version of an existing specification.

## Run the checks before you open a pull request

```bash
PYTHONPATH=src python3 -m pytest                       # full test suite (needs pytest, a test-only dependency)
python3 scripts/verify_presentation.py                 # banner, citation, internal links, README contract
PYTHONPATH=src python3 benchmarks/run_experiment.py --output /tmp/g2-benchmark.json
python3 scripts/generate_sbom.py --check               # SBOM drift
python3 scripts/release_checksums.py --check           # release checksum drift
```

All five run in CI on every pull request. If a generated file changes, regenerate it in the same commit rather than letting CI fail:

```bash
python3 scripts/generate_sbom.py
python3 scripts/release_checksums.py
```

## Test rules

- A behaviour change comes with a test in `tests/` that fails before the change and passes after it.
- The tests use `unittest` assertions; `pytest` is only the runner.
- A test that needs a host, a network or a service is marked and must not run in the default suite.

## Evidence rules for reports

A committed report states: the exact commit, the environment, the command that produced it, the raw numbers, and the limits of what the numbers mean. If a number cannot be reproduced by a command in `REPRODUCIBILITY.md` or in the report itself, it does not go in a report.

## Commit messages

Write the change and its limit, not the marketing. Reference the evidence: a test name, a report, or a command. Keep the commit author as the repository's existing identity.

## License

This repository is proprietary; see `LICENSE` and `LICENSING.md`. Contributions are accepted only with the copyright holder's written agreement in advance, and only on terms that allow the project to keep licensing the code commercially. Opening a pull request does not by itself grant that agreement; a maintainer will ask before a contribution is merged.

