# NEXVITA Digital Resilience Lab — Quick Start

**Current scope:** deterministic synthetic research simulator only.

## Requirements

- Python 3.10 or newer
- pytest 8.x for tests
- No runtime third-party dependencies
- No API key, network service, GPU, or paid infrastructure

## Run the tests

From the repository root:

    python -m pip install "pytest>=8,<9"
    python -m pytest

## Run the generation experiment

    PYTHONPATH=src python examples/run_generation_demo.py

The runner writes:
- artifacts/generation-experiment.json
- artifacts/SHA256SUMS.txt

The output is explicitly marked SIMULATION_ONLY. It compares one inherited defense against an empty-memory control using a small fixed set of synthetic strings.

## What the first experiment does

1. Generation A receives synthetic training examples.
2. A candidate defense is checked against malicious examples and benign lookalikes.
3. Only a candidate passing the configured checks is admitted to its defense memory.
4. Generation B inherits validated, hash-verified records.
5. Generation B and a no-memory control are evaluated on the same synthetic cases.
6. The runner reports recall, precision, false-positive rate, and inheritance gain.

## Important limitations

- The detector is a deterministic string-rule demonstrator, not machine learning.
- The evaluation set is small and synthetic.
- It tests a previously validated pattern, not novel-threat generalization.
- It does not monitor, isolate, repair, or protect a real computer.
- Passing unit tests proves the code's specified behavior, not real-world security effectiveness.

## Authorship

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
