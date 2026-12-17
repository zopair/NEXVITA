# NEXVITA Digital Resilience Lab — Quick Start

**Current scope:** deterministic synthetic research simulator only.

## Requirements

- Python 3.10 or newer
- pytest 8.x for tests
- No runtime third-party dependencies
- No API key, network service, GPU, or paid infrastructure

## The runtime immunity tool

    python -m pip install --user --no-deps -e .
    export PATH="$HOME/.local/bin:$PATH"

    nexvita-immune doctor
    nexvita-immune init --workspace /tmp/demo
    nexvita-immune run --workspace /tmp/demo --fault policy_modified
    nexvita-immune report --workspace /tmp/demo
    nexvita-immune stop --workspace /tmp/demo

Or without installing anything:

    PYTHONPATH=src python -m nexvita_immune.cli doctor

The full guide is [USER_GUIDE.md](USER_GUIDE.md); the architecture is
[ARCHITECTURE.md](ARCHITECTURE.md); the measured results are
[EXPERIMENTAL_RESULTS.md](EXPERIMENTAL_RESULTS.md).

## Run the tests

From the repository root:

    python -m pip install "pytest>=8,<9"
    python -m pytest

## Run the generation experiment

    PYTHONPATH=src python examples/run_generation_demo.py

The runner writes:
- artifacts/generation-experiment.json
- artifacts/SHA256SUMS.txt

The output is explicitly marked SIMULATION_ONLY. It contains one seeded run and ten independently seeded synthetic repetitions. Each run includes a SHA-256 scenario-manifest digest and reports known-pattern detection separately from benign lookalikes, mutated variants, and unseen families so aggregate metrics cannot conceal known weaknesses.

## Run the runtime self-healing scenario

    PYTHONPATH=src python examples/run_immune_runtime_scenario.py

It creates a temporary directory containing `agent_policy.json`, builds the golden
baseline, rewrites the policy to simulate a breach, detects the change, quarantines
the infected bytes as evidence, restores the original from the clean copy, verifies
the hash, and writes an immunity report. It prints each stage with timings, evidence
size, and memory peak, then reports whether the cycle succeeded.

    PYTHONPATH=src python examples/run_immune_runtime_scenario.py --file-count 100 --file-size-kb 64

The larger bounded run is for the performance figures. File count is capped at 200
and file size at 1024 KB. Pass `--workspace DIR` to keep the sandbox, or `--keep` to
keep the temporary directory.

Nothing outside the workspace directory is read or written. The scenario makes no
network connection, starts no subprocess, changes no privilege, and never touches a
real system file. The breach is a synthetic write performed by the script itself.
See `docs/DIGITAL_RESILIENCE_LAB_SPEC.md` section 13 for the design and section 13.7
for the trust limits, and `reports/IMMUNE_RUNTIME_POC_LINUX.md` for measured results.

## Run the runtime immunity PoC (process level)

    PYTHONPATH=src python examples/run_linux_runtime_immune_poc.py

It inspects the Linux environment, creates a temporary workspace, creates a synthetic
agent process with a policy, a state file, and an atomic heartbeat, builds a trusted
baseline, starts the process, injects one synthetic fault, detects it, records
evidence, contains the process, restores policy and state, restarts it, proves a new
advancing heartbeat with a passing independent health check, verifies the evidence
log, writes a JSON report, and cleans up. It exits non-zero when recovery or
verification did not pass.

    PYTHONPATH=src python examples/run_linux_runtime_immune_poc.py --fault process_kill --keep
    PYTHONPATH=src python examples/run_linux_runtime_immune_poc.py --skip-scenarios
    PYTHONPATH=src python -m pytest tests/test_linux_runtime_immunity.py -v

`--fault` selects one of `policy_modified`, `policy_deleted`, `state_corrupted`,
`permissions_changed`, `process_kill`, `heartbeat_stall`. By default the F01-F16
fault matrix also runs. `--keep` keeps the workspace, `--json-report PATH` chooses
where the run report goes.

Everything happens as the current unprivileged user inside one temporary workspace:
no sudo, no system file, no service, no network, no listening port, and every child
process is bounded by RLIMIT_AS, RLIMIT_CPU, and RLIMIT_NOFILE. See
`docs/DIGITAL_RESILIENCE_LAB_SPEC.md` section 17 for the design and
`reports/LINUX_RUNTIME_IMMUNITY_POC.md` for measured results.

## What the experiment does

1. Generation A receives synthetic training examples.
2. A candidate defense is checked against malicious examples and benign lookalikes.
3. Only a candidate passing the configured checks is admitted to in-memory defense memory.
4. Generation B inherits validated, hash-verified records.
5. Generation B and a no-memory control are evaluated against the same known-pattern cases.
6. Separate cohorts measure benign lookalikes, simple mutations, and unseen families.
7. The repeated runner summarizes cohort-level mean, minimum, and maximum metrics across bounded seeded runs.
8. The result records limitations rather than claiming generalization.

## Append-only GDM ledger

The standard-library AppendOnlyDefenseLedger stores local JSONL events for acquisition, revocation, and generation creation. Events are linked by SHA-256 hashes; a child generation records its parent manifest hash and a digest of the defense snapshot it inherits.

Example:

    from nexvita_immune import AppendOnlyDefenseLedger

    ledger = AppendOnlyDefenseLedger("artifacts/gdm-ledger.jsonl")
    ledger.create_generation("A", parent_generation=None)
    # Acquire only a DefenseRecord that passed validate_and_acquire(...)
    # ledger.acquire(validated_record)
    ledger.create_generation("B", parent_generation="A")
    ledger.verify()

Revocation appends a new event; it does not erase the original acquisition. Generation branches inherit the defense snapshot of their selected parent, not defenses added later to a sibling branch.

The ledger is a single-writer local PoC. Its hash chain is tamper-evident only while a trusted copy of the expected chain head is retained; it is not a digital signature, trusted timestamp, or protection against an attacker who can rewrite the entire file and recompute every hash. Concurrent writers are not supported.

## Important limitations

- The detector is a deterministic string-rule demonstrator, not machine learning.
- The evaluation sets are small and synthetic; repeated seeds diversify generated strings but do not create independent real-world evidence.
- The current rule intentionally exposes false positives on same-family benign lookalikes and does not generalize to simple mutations or unseen families.
- The ledger does not authenticate evidence provenance or signer identity.
- It does not monitor, isolate, repair, or protect a real computer.
- Passing unit tests proves the code's specified behavior, not real-world security effectiveness.

## Authorship

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
