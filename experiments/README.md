# Experiments

**Status:** One synthetic immune-memory experiment family is partially implemented.

## Purpose
Store reproducible experiment protocols and harnesses that test hypotheses across the four systems.

## Required experiment definition
Hypothesis, objective, baseline/control, independent variables, fixed conditions, scenario/data provenance, seed, metrics, predeclared pass thresholds, safety boundaries, procedure, raw outputs, limitations, and artifact hashes.

## Existing canonical references and code
- `docs/POC_AND_EXPERIMENTS.md`
- `docs/DIGITAL_RESILIENCE_LAB_SPEC.md`
- `src/nexvita_immune/experiment.py`
- `examples/run_generation_demo.py`
- `tests/test_experiment.py`

Do not build a second experiment runner. Extend the existing runner only when the experiment protocol and metrics require it.
