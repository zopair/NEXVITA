# Artifacts

**Status:** Generated-output location; not a source-code or canonical-document directory.

## Purpose
Hold local or CI-generated experiment outputs such as JSON reports, scenario manifests, checksums, and diagnostic logs.

## Rules
- Do not commit bulky, transient, or sensitive generated files.
- Keep reproducible generation instructions in the experiment's canonical protocol.
- Store only small, intentionally versioned evidence artifacts when they materially support review.
- Never put secrets, personal data, production logs, or unreviewed external data here.

The current demo writes `artifacts/generation-experiment.json` and `artifacts/SHA256SUMS.txt` locally.
