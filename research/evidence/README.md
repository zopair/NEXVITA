# Committed evidence bundles

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

`portable-runtime-validation-2026-12-17.tar.gz` holds the four verified bundles from the
Portable Runtime Validation campaign (475 trials, 21 scenarios, 2026-12-17):

| Bundle | Trials | Scenarios |
|---|---|---|
| `20261217T074049Z-0ece6d1d` | 150 | H01–H06 |
| `20261217T074211Z-62ff0f5e` | 125 | H07–H11 |
| `20261217T074315Z-1c518570` | 125 | H12–H16 |
| `20261217T074600Z-c4b568c9` | 75 | H17–H21 |

The bundles are archived rather than committed file by file because each bundle holds
about ten files of raw events; the archive keeps the repository reviewable while
preserving every byte of the evidence.

## Verify them

```bash
mkdir -p /tmp/evidence && tar -xzf research/evidence/portable-runtime-validation-2026-12-17.tar.gz -C /tmp/evidence
for d in /tmp/evidence/*/; do python experiments/linux-host/verify_results.py "$d"; done
```

Each bundle contains `environment.json`, `experiment-config.json`, `raw-events.jsonl`,
`process-identities.json`, `incident-records.json`, `heartbeat-records.json`,
`recovery-records.json`, `metrics.json`, `evidence-manifest.json` and
`verification-report.json`. Every file's SHA-256 is in `evidence-manifest.json`.

## Statistical reconciliation

`statistical-reconciliation-2026-12-17.json` is a derived document: it recomputes the
trial and incident counts and the detection statistics from these bundles, records the
archive's SHA-256 before and after, and states which earlier published number did not
reproduce and why. The narrative version is
[`reports/STATISTICAL_RECONCILIATION.md`](../../reports/STATISTICAL_RECONCILIATION.md).

## What verification means here

The verifier recomputes every hash, re-walks the event chain, checks stage order,
incident ids, identity and heartbeat consistency, and looks for contradictions between
reports and evidence. A pass means the bundle is internally consistent and matches its
manifest. It does not prove who produced it, and it does not stop the account owner from
rewriting the log and the manifest together.
