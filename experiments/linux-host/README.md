# Linux Host Operational Immunity Experiment v1

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

Repeated-trial validation of the runtime immunity tool: it classifies the environment
from raw evidence, runs scenarios H01–H21 against processes it starts itself, writes one
evidence bundle per run, and verifies that bundle with an independent verifier.

## Commands

```bash
python -m pip install --user --no-deps -e .          # optional: gives nexvita-evidence-verify
python experiments/linux-host/run_experiment.py --out results --trials 30
python experiments/linux-host/verify_results.py results/<run-id>
```

With the example configuration (all settings explicit):

```bash
python experiments/linux-host/run_experiment.py \
    --config experiments/linux-host/config.example.json --out results --trials 30
```

A single scenario, for a quick check:

```bash
python experiments/linux-host/run_experiment.py --out results --trials 3 --scenario H04
```

## Files

| File | Purpose |
|---|---|
| `run_experiment.py` | Classifies the environment, runs the trials, writes the bundle, builds the SHA-256 manifest, runs the verifier |
| `host_scenarios.py` | Scenarios H01–H21: goal, method, expectation, actual result, evidence, failure cause |
| `verify_results.py` | Thin wrapper around the independent verifier (`nexvita_evidence_verify`) |
| `config.example.json` | Every setting, with the recorded campaign values |

## Behaviour you should expect

- A run never overwrites an earlier run: it refuses to start if the run directory exists.
- Every trial gets a unique run id, its own workspace, and its own child process.
- The tool signals only processes it started and recorded. A trial never touches anything
  outside its workspace.
- If the environment is not a proven Linux host, the bundle records the host experiment
  as `NOT EXECUTED` with the missing proof, and the results are labelled container
  results.
- Exit code 0 means every trial met its recorded expectation, the bundle verified, and no
  trial left a process behind.

## Cost

Measured on the recorded environment (1 CPU): about 0.5–0.9 s per trial, so 30 trials
across 21 scenarios needs roughly 8–10 minutes of wall time, which must be split across
several execution calls. Use `--scenario` to run a subset per call; each call writes its
own verified bundle.
