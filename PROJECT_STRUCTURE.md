# NEXVITA Linux Runtime Immunity Tool — Project Structure

**Component:** `nexvita-immune`
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This file maps the files that make up the runtime immunity tool. The repository-wide
map stays in [REPOSITORY_MAP.md](REPOSITORY_MAP.md); this page is the tool's own view
so a reader does not have to search the whole tree.

## 1. Where the tool lives

```text
NEXVITA/
├── README.md                          # entry point: problem, solution, quick start, status
├── FEATURES.md                        # feature register with evidence and limits
├── ARCHITECTURE.md                    # components, data flow, fault cycle, diagrams
├── PROJECT_STRUCTURE.md               # this file
├── EXPERIMENTAL_RESULTS.md            # measured test, scenario and experiment results
├── USER_GUIDE.md                      # install, first workspace, run, read, stop, troubleshooting
├── POC_QUICKSTART.md                  # shortest path to a running proof
│
├── src/nexvita_immune/
│   ├── cli.py                         # nexvita-immune: doctor init inspect run status test report stop
│   ├── linux_env.py                   # host facts, container evidence, capability/unsupported list
│   ├── runtime_agent.py               # the synthetic managed process and its heartbeat writer
│   ├── runtime_baseline.py            # sealed baseline manifest, clean copy, path scoping
│   ├── runtime_monitor.py             # integrity scan of the baseline file list
│   ├── runtime_quarantine.py          # append-only evidence vault with a hash chain
│   ├── runtime_healing.py             # verified restore from the clean copy
│   ├── runtime_supervisor.py          # identity, start/stop/restart, pidfd signals, restart guard
│   ├── runtime_health.py              # heartbeat validation, health observation, external check
│   ├── runtime_process_immunity.py    # the immunity cycle and its verdict rules
│   ├── runtime_scenarios.py           # F01-F16 fault scenarios and fault injection
│   ├── runtime_report.py              # incident report: timeline, hashes, attempts, checks
│   ├── runtime_immunity.py            # earlier file-level cycle (stage 1), unchanged
│   └── memory.py ledger.py provenance.py maturity.py balance.py experiment.py
│                                      # earlier GDM PoC modules, unchanged by this branch
│
├── examples/
│   ├── run_operational_immunity_experiment.py   # Operational Immunity Experiment v1
│   ├── run_linux_runtime_immune_poc.py          # the earlier single-cycle PoC runner
│   ├── run_immune_runtime_scenario.py           # file-level cycle demo
│   └── run_generation_demo.py                   # GDM generation demo
│
├── tests/
│   ├── test_runtime_tool_fixes.py     # 19 tests: identity, heartbeat, restart accounting
│   ├── test_runtime_tool_cli.py       # 39 tests: every command, exit codes, report contents
│   ├── test_linux_runtime_immunity.py # process-level cycle and the F01-F16 matrix
│   ├── test_runtime_self_healing.py   # file-level cycle from stage 1
│   └── ...                            # earlier GDM, healthcare, governance suites
│
├── reports/
│   ├── LINUX_RUNTIME_IMMUNITY_TOOL.md           # this delivery's report
│   ├── operational-immunity-experiment.json     # committed run report (machine readable)
│   ├── LINUX_RUNTIME_IMMUNITY_POC.md            # previous stage's report (historical)
│   └── linux-runtime-immunity-run.json          # previous stage's run report (historical)
│
├── docs/
│   ├── DIGITAL_RESILIENCE_LAB_SPEC.md # specification, updated with the tool surface
│   ├── IMPLEMENTATION_STATUS.md       # repository-wide implementation status
│   └── ...                            # subsystem specifications, unchanged
│
└── pyproject.toml                     # package metadata, console script, pytest configuration
```

## 2. Runtime layout the tool creates

Everything the tool writes lives inside the workspace you name:

```text
<workspace>/
├── immunity.json                  # configuration written by `init`
├── agent/
│   ├── policy.json                # monitored file (synthetic policy)
│   ├── state.json                 # monitored file (synthetic state)
│   └── heartbeat.json             # written by the managed process on every tick
└── .immune/
    ├── baseline.json              # sealed manifest: hashes, sizes, modes, manifest hash
    ├── clean-copy/files/          # verified copy used for restore
    ├── quarantine/                # append-only evidence records, hash chained
    └── incidents/<incident>.json  # one report per incident
```

`agent/heartbeat.json` is excluded from the baseline on purpose: it changes on every
tick, so it cannot be an integrity target.

## 3. Ownership rules for this area

1. One responsibility, one module. New behaviour goes into the module that already
   owns that responsibility; a second implementation of the same contract is a defect.
2. Only `runtime_supervisor.py` sends signals. Anything else that wants to stop a
   process calls the supervisor.
3. Only `runtime_baseline.py` decides what a trusted file is. Restore, monitor and the
   cycle consume that decision; they do not re-implement hashing rules.
4. `cli.py` owns user-facing text and exit codes. It contains no detection, recovery or
   health logic.
5. Every report field comes from a measurement. A section with nothing to report stays
   empty or `null`; it is never filled with a plausible value.
6. A capability that the host cannot support is recorded as `UNSUPPORTED` in
   `linux_env.py` and surfaced by `doctor` and the report. It is never simulated.

## 4. Test ownership

| File | Owns |
|---|---|
| `tests/test_runtime_tool_fixes.py` | Process identity and safe termination, heartbeat validation, restart accounting (the three engineering fixes) |
| `tests/test_runtime_tool_cli.py` | The command surface: help for every command, exit codes, `init`/`run`/`status`/`report`/`stop`/`test`, report contents, containment policy |
| `tests/test_linux_runtime_immunity.py` | The process-level cycle end to end, and the F01–F16 matrix |
| `tests/test_runtime_self_healing.py` | The file-level cycle from the previous stage |
| `tests/test_immune_memory.py`, `test_ledger.py`, `test_provenance.py`, `test_healthcare*.py`, `test_module_*.py`, `test_maturity.py`, `test_experiment*.py` | The earlier GDM, healthcare and governance PoC, unchanged |

## 5. Where a change goes

| You want to change | Edit |
|---|---|
| How a process is identified or stopped | `runtime_supervisor.py` (+ tests in `test_runtime_tool_fixes.py`) |
| What counts as a healthy heartbeat | `runtime_health.py` (+ same suite) |
| Restart limits or backoff | `RestartPolicy` / `RestartGuard` in `runtime_supervisor.py` |
| What the cycle does and in what order | `runtime_process_immunity.py` |
| A new fault scenario | `runtime_scenarios.py` (+ `test_linux_runtime_immunity.py`) |
| Report contents | `runtime_report.py` (+ `test_runtime_tool_cli.py`) |
| A command, its flags or its exit code | `cli.py` (+ `test_runtime_tool_cli.py`) |
| What the host can support | `linux_env.py` |
