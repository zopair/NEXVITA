# Evidence and Reproducibility

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

## 1. Bundle format

Every run writes one directory under `research/evidence/<run-id>/` (and, at run time,
under whatever `--out` directory is given). A run never overwrites an earlier run: the
runner refuses to start if the run directory exists.

| File | Contents |
|---|---|
| `environment.json` | classification, confidence, every raw indicator, missing host proof, unsupported capabilities, code version and commit |
| `experiment-config.json` | effective settings, environment classification, host experiment status |
| `raw-events.jsonl` | one JSON object per event, with `seq`, `ts_utc`, `event`, `incident_id`, `trial_id`, `data`, `prev_hash`, `hash` |
| `process-identities.json` | every process identity recorded, with role (`initial`, `after_recovery`) |
| `incident-records.json` | one record per incident, derived from the event log |
| `heartbeat-records.json` | heartbeat samples and the checks that were evaluated |
| `recovery-records.json` | restart attempts, health verification, new identity |
| `metrics.json` | per-scenario and total statistics, with the method used |
| `evidence-manifest.json` | SHA-256 and size of every file, plus a manifest digest |
| `verification-report.json` | the independent verifier's report |

No passwords, tokens, private keys, personal data or environment secrets are written.
The bundle contains process facts (pid, start time, boot id, run id), file hashes and
timings.

## 2. The hash chain

Each event's `hash` is `SHA-256` over a canonical JSON serialisation of the event with
its `prev_hash`, and the first event's `prev_hash` is 64 zeros. Editing an event breaks
its own hash; deleting one breaks the link of the next; reordering breaks both the
sequence and the links; duplicating breaks the sequence.

**What this proves:** the log has not been edited *relative to a trusted copy of the
chain head*.
**What it does not prove:** who produced the bundle, and it does not stop the account
owner from rewriting the events and the manifest together. A hash chain is not a
signature. Optional signing with a user-held key would close part of that gap and is
not implemented.

## 3. The independent verifier

`nexvita-evidence-verify` (`src/nexvita_evidence_verify/`) is a separate package. It
does not import `nexvita_immune`, and a test asserts that. It re-implements canonical
JSON, hashing, chain verification and the structural rules from the published format.

Checks it performs: required files present; manifest covers every file and every file
matches its digest and size; manifest digest recomputes; document schemas; event hashes
recompute; chain links hold; sequence is contiguous; timestamps never go backwards;
incident ids are unique; every event references a recorded incident; required stages
are present, in order, once each; process identities are complete and consistent with
recovery records; heartbeat records agree with their incident and come from the
expected identity; and no report contradicts its evidence (PASSED with a failed check,
a restart counted without verified health, `NO_ACTION` with a detected fault, metrics
that do not match the records).

```bash
python experiments/linux-host/verify_results.py research/evidence/20261217T074049Z-0ece6d1d
python -m pytest tests/test_evidence_verifier.py
```

The verifier is tested against a valid bundle and six corruptions: a deleted file,
edited bytes, reordered events, a duplicated event, a changed incident id and a
tampered SHA-256. Each corruption is rejected for the expected reason, and a success
report with contradictory evidence is rejected too.

## 4. Reproducing the campaign

```bash
git checkout research/linux-host-independent-validation-v1
python -m pip install --user --no-deps -e .
python -m pytest                                              # full suite
python experiments/linux-host/run_experiment.py \
    --config experiments/linux-host/config.example.json --out results --trials 30
python experiments/linux-host/verify_results.py results/<run-id>
```

The recorded campaign was executed in four groups so each execution call could finish:

```bash
python experiments/linux-host/run_experiment.py --config /tmp/cfg.json --out results --trials 25 \
    --scenario H01 --scenario H02 --scenario H03 --scenario H04 --scenario H05 --scenario H06
python experiments/linux-host/run_experiment.py --config /tmp/cfg.json --out results --trials 25 \
    --scenario H07 --scenario H08 --scenario H09 --scenario H10 --scenario H11
python experiments/linux-host/run_experiment.py --config /tmp/cfg.json --out results --trials 25 \
    --scenario H12 --scenario H13 --scenario H14 --scenario H15 --scenario H16
python experiments/linux-host/run_experiment.py --config /tmp/cfg.json --out results --trials 15 \
    --scenario H17 --scenario H18 --scenario H19 --scenario H20 --scenario H21
```

with `/tmp/cfg.json` = `config.example.json` plus
`observation_seconds: 0.08`, `stall_threshold_s: 0.25`, `heartbeat_interval_ms: 25`.

Each invocation is self-contained: it classifies the environment, runs the trials,
writes the bundle, builds the manifest and verifies it. The four committed bundles are
the four invocations above.

## 5. Verifying after the fact

```bash
python experiments/linux-host/verify_results.py research/evidence/20261217T074600Z-c4b568c9
```

A reader can also check the manifest by hand:

```bash
cd research/evidence/20261217T074600Z-c4b568c9
sha256sum -c <(python3 -c "import json;[print(f\"{f['sha256']}  {f['path']}\") for f in json.load(open('evidence-manifest.json'))['files']]")
```

## 6. Limits of the evidence

1. It is internally consistent and self-verifying, not authenticated. Anyone with write
   access to the directory can rewrite the events and the manifest together.
2. It describes synthetic processes the experiment started, not a production service.
3. The verifier checks consistency with the recorded rules. It cannot know that a
   scenario's expectation was reasonable, only that the report matches the events.
4. The bundles are committed as evidence; they are small (about 1.2 MB each) because
   per-trial workspaces are deleted after cleanup, so the workspace itself is not
   preserved, only its hashes and recorded facts.
