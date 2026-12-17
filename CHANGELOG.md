# Changelog

All notable changes to NEXVITA are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Everything released so far is a research proof of concept. No release is a production security product, and no release carries a field-performance claim.

## [Unreleased]

Nothing yet.

## [0.1.0] - 2026-12-17

First tagged release. It bundles the Generation 2 execution safety gate with the presentation, documentation and enterprise-readiness layer built on top of it.

### Added

- **Execution safety gate** (commit `34223fb`, unchanged in this release): deterministic diagnosis with explicit confidence, the three-way safe abstention decision (`EXECUTE_LEAST_DESTRUCTIVE`, `REQUEST_SAFE_PROBE`, `ABSTAIN_AND_ESCALATE`), a functional verifier that treats exit code zero as non-authoritative, a SQLite evidence vault with a local SHA-256 chain and `verify_chain()`, the advisory `ExecutionGuard` agent wrapper, and a JSON abstention event serializer.
- **Synthetic four-arm benchmark** (`benchmarks/run_experiment.py`) over ten encoded scenarios and five paired deterministic seeds, with the committed raw report `reports/g2-execution-safety-benchmark.json` (200 observations) and the narrative `reports/G2_EXECUTION_SAFETY_BENCHMARK.md`.
- **Presentation layer** (commit `371380a`): rewritten README with the harm-prevention positioning, a hand-authored SVG banner, a Mermaid decision flow, a five-line quickstart, evidence and honest limits, three explicit non-claims, and the license state.
- **Machine-readable and citation files**: `llms.txt`, `REPRODUCIBILITY.md`, `CITATION.cff`, `NOTICE`, `SECURITY.md`.
- **Proprietary license structure**: `LICENSE` (all rights reserved, no use without a written license) and `LICENSING.md` (commercial and evaluation routes by written agreement, with no published price, term or service level). No open-source license is in force in this release.
- **Enterprise readiness**: a CI gate (`.github/workflows/ci.yml`) that runs the full test suite, the presentation verifier, the benchmark reproduction, the SBOM drift check and the release checksum check; `CONTRIBUTING.md`; `CODEOWNERS`; issue and pull-request templates that require an evidence label; `dependabot.yml` for actions only; a CycloneDX 1.5 SBOM in `sbom/`; `release/SHA256SUMS`; and the proprietary license files `LICENSE` and `LICENSING.md`.

### Changed

- `REPOSITORY_MAP.md` and `docs/README.md` now list the new files.
- The CI actions are pinned to `actions/checkout` v5 and `actions/setup-python` v6 by commit SHA, replacing the older pins that ran on the deprecated Node 20 runtime.

### Evidence status

- `VERIFIED`: 19 focused gate tests and the full test suite pass on CPython 3.11 in CI and on CPython 3.10 locally; the benchmark summary regenerates identically to the committed report; the presentation checks pass.
- `HISTORICAL RESULT`: the Generation 1 Linux-host campaign is indexed in `docs/archive/generation-1-index.md` and is not re-run or re-validated by this release.

### Known limits

- All comparison rates are synthetic scenario-oracle rates from this repository's simulator, not field or production measurements.
- The gate mediates only commands routed through `ExecutionGuard.execute`, which accepts exactly `systemctl restart <service>`.
- The SQLite hash chain is a local integrity check, not a signature, trusted timestamp or external trust anchor.

[Unreleased]: https://github.com/zopair/NEXVITA/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/zopair/NEXVITA/releases/tag/v0.1.0
