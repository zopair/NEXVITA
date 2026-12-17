# NEXVITA Linux Runtime Immunity Tool — Architecture

**Component:** `nexvita-immune` (package `src/nexvita_immune`)
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

## 1. Scope

The tool supervises **one process it started itself**. It watches a small,
explicitly configured set of files that process owns, and it keeps evidence of
what it saw. When the process or its files are damaged, it contains, restores,
restarts and proves the result.

It is not a system monitor, not an endpoint agent, not a supervisor for services it
did not start, and not a security product. Those boundaries are architectural, not
configuration.

**Non-goals, by design:** no `sudo`, no root, no system service, no boot
autostart, no network listener, no firewall or kernel change, no access to other
users' processes, no reading of personal data.

## 2. Components

| Module | Responsibility | Notes |
|---|---|---|
| `linux_env.py` | Read and classify the host: distribution, kernel, Python, ids, memory, cgroup, systemd state, capabilities, pidfd, `/proc` access, virtualisation evidence | Produces the `unsupported` list the reports quote |
| `runtime_agent.py` | The synthetic managed process: creates `policy.json` and `state.json`, writes a heartbeat carrying its own pid, start time and boot id, obeys `SIGTERM` | Also hosts the optional fault injections the scenarios use (`--stall-after`, `--privilege-attempt`, `--memory-pressure-mb`) |
| `runtime_baseline.py` | Sealed baseline manifest and the clean copy: hashes, sizes, modes, manifest hash, path-scope enforcement, clean-copy verification | Refuses paths outside the agent directory; independent clean-copy root |
| `runtime_monitor.py` | Integrity scan of the baseline file list: hash, mode, deletion, addition | Reads only; never repairs |
| `runtime_quarantine.py` | Append-only evidence vault with a hash chain | `quarantine()`, `verify_chain()`, `records()` |
| `runtime_healing.py` | Restore from the clean copy, then verify the restore | Refuses when the clean copy no longer matches the baseline |
| `runtime_supervisor.py` | Process identity, start/stop/restart, pidfd signalling, stop decisions, orphan detection, restart guard | The only module that sends a signal |
| `runtime_health.py` | Heartbeat parsing and validation, health observation over a window, the independent external health check | Strict validators; every check named in the report |
| `runtime_process_immunity.py` | One immunity cycle: detect → evidence → contain → restore → verify → restart → health → verdict | Owns the verdict rules |
| `runtime_scenarios.py` | Fault scenarios F01–F16 with recorded expectations | Also `inject_fault()` for the CLI |
| `runtime_report.py` | Assemble the incident report: environment, identities, timeline, hashes, attempts, checks, limits | No number in it is invented; empty sections stay empty |
| `cli.py` | The `nexvita-immune` command surface | Owns exit codes and the safe defaults |

Earlier PoC modules (`memory.py`, `ledger.py`, `provenance.py`, `maturity.py`,
`balance.py`, `experiment.py`, `runtime_immunity.py`) are unchanged by this branch.
`runtime_immunity.py` is the file-level cycle from the previous stage; the runtime
tool reuses its baseline, monitor, quarantine and healing modules rather than
re-implementing them.

## 3. Architecture diagram

```mermaid
flowchart TD
    subgraph CLI["nexvita-immune (cli.py)"]
        D[doctor]
        I[init]
        N[inspect]
        R[run]
        S[status]
        T[test]
        P[report]
        X[stop]
    end

    subgraph WS["Workspace (all writes stay here)"]
        CFG[immunity.json]
        AG[agent/policy.json + state.json]
        HB[agent/heartbeat.json]
        ST[.immune/baseline.json]
        CC[.immune/clean-copy/files]
        QV[.immune/quarantine]
        INC[.immune/incidents/*.json]
    end

    subgraph CORE["Cycle (runtime_process_immunity.py)"]
        DET[detect_runtime_faults]
        EVI[capture_process_evidence]
        CON[contain_process]
        RES[restore_from_clean_copy]
        RST[ProcessSupervisor.restart]
        HLT[observe_health]
    end

    subgraph SUPPORT["Support modules"]
        BASE[runtime_baseline]
        MON[runtime_monitor]
        VAULT[runtime_quarantine]
        HEAL[runtime_healing]
        SUP[runtime_supervisor]
        HEALTH[runtime_health]
        ENV[linux_env]
        REP[runtime_report]
    end

    PROC[["Managed process (synthetic agent)"]]

    R --> CORE
    I --> BASE
    I --> CFG
    DET --> MON
    DET --> HEALTH
    DET --> SUP
    EVI --> VAULT
    CON --> SUP
    RES --> HEAL
    RES --> BASE
    RST --> SUP
    HLT --> HEALTH
    CORE --> REP
    REP --> INC
    MON --> ST
    MON --> AG
    HEAL --> CC
    VAULT --> QV
    SUP -->|start / signal / wait| PROC
    PROC -->|heartbeat| HB
    ENV --> REP
```

## 4. Data flow of one run

1. `run` loads `immunity.json`, and either loads the sealed baseline or, only when
   none exists, builds one. A configured file list that differs from the sealed
   baseline is a hard error.
2. `ProcessSupervisor.start()` creates the agent, records its identity, and applies
   `RLIMIT_AS` and a CPU limit.
3. The cycle runs once, over a configured observation window.
4. The report is written to `.immune/incidents/<incident>.json`.
5. The supervisor stops the process it started. The final stop is the only signal
   in a clean run.

## 5. The fault cycle

Seven stages, in this order, for one incident:

| Stage | What happens | What it refuses to do |
|---|---|---|
| 1. Detect | Compare the baseline against the files, read the heartbeat, check the process identity, check the evidence chain | It does not trust a heartbeat whose origin it cannot prove |
| 2. Evidence | Write process evidence, quarantine every damaged file with its observed and expected hash | It does not repair before the evidence is written |
| 3. Contain | Verify identity immediately before each signal; `SIGTERM`, then `SIGKILL` only after a second verification and a timeout | It does not signal a process it did not record |
| 4. Restore | Copy the clean copy back, verify each restored file against the baseline | It does not restore from a clean copy that fails verification |
| 5. Verify state | Re-scan the repaired state before anything is started again | It does not restart onto a state that still fails the scan |
| 6. Restart | Start a new process, prove the identity changed, run the full health observation | It does not count a start as a success |
| 7. Verdict | `PASSED`, `FAILED`, `UNVERIFIED`, `NO_ACTION` | It does not turn a missing check into a pass |

```mermaid
sequenceDiagram
    autonumber
    participant CLI as nexvita-immune run
    participant CYC as Immunity cycle
    participant SUP as Supervisor
    participant FS as Workspace files
    participant VAULT as Evidence vault

    CLI->>SUP: start() → identity (pid, start_ticks, boot_id, run_id)
    SUP-->>FS: agent writes policy.json, state.json, heartbeat.json
    CLI->>CYC: run cycle (observation window)
    CYC->>FS: scan baseline files
    CYC->>SUP: is_alive(), current_identity()
    CYC->>CYC: detect findings (or NO_ACTION if clean)
    CYC->>SUP: capture process evidence
    CYC->>VAULT: quarantine evidence + damaged files (hash chain)
    CYC->>SUP: stop() → verify identity → pidfd SIGTERM
    SUP-->>FS: process exits
    CYC->>FS: restore from clean copy, verify hashes
    CYC->>FS: re-scan repaired state
    CYC->>SUP: restart() → new identity
    CYC->>SUP: confirm_restart(health_verified=…)
    CYC->>FS: observe heartbeat over the window
    CYC-->>CLI: verdict + checks + timeline
    CLI->>SUP: stop() (final, recorded)
```

## 6. Process identity and safe termination

Identity is a record, not a name:

```
ProcessIdentity(pid, start_ticks, boot_id, run_id, cmdline_sha256)
```

- `start_ticks` comes from field 22 of `/proc/<pid>/stat` and is stable for the life
  of the process. A recycled pid has a different value.
- `boot_id` distinguishes two boots that could otherwise produce the same pair.
- `run_id` is assigned by the supervisor, so two processes started by two runs are
  never confused even if pid and start time somehow matched.
- `cmdline_sha256` is a supporting fact, never the deciding one. A copied command
  line cannot impersonate a recorded process.

`ProcessSupervisor._signal()` re-reads the live identity, compares it with the
recorded one, and only then signals. Each decision is stored as a `StopDecision`
with `allowed`, `identity_verified`, `used_pidfd`, the recorded identity, the live
identity and a reason. Reports carry the list.

`terminate_marked_processes()` (cleanup) and `terminate_registered_processes()`
(`stop`) both go through the same registry. A process found by marker but absent
from the registry is reported, never signalled.

## 7. Evidence system

Evidence is a chain, not a folder:

- Every record stores the SHA-256 of the file it captured, the observed and expected
  hashes when they exist, its own sequence number, and the hash of the previous
  record.
- `verify_chain()` walks the chain. A tampered record makes the chain fail, and the
  cycle then treats its own evidence as untrusted (`evidence_log_tampered`), which
  blocks restart.
- The report lists the SHA-256 of every evidence file and of the important workspace
  files, so a reader can re-hash and compare.

## 8. Recovery and restart

Restore and restart are gated. A restart happens only when **all** of these hold:
containment completed, the evidence chain is intact, the repaired state passes the
scan, and the restore verified. Anything else is a recorded failure with a reason.

The restart guard counts attempts, not starts:

```
RestartPolicy(max_attempts, max_consecutive_failures, backoff_base_s, backoff_max_s)
RestartAttempt(attempt, started, health_verified, success, incident_id, backoff_s, detail)
```

A `RestartAttempt.success` is true only when the process started **and** every
post-restart health check passed. Backoff is `base × 2^(attempt-1)`, capped. When
the ceiling is reached the guard refuses with a stated reason, the cycle returns
`FAILED`, and the report says so. The recorded sequence from the repeated-fault
experiment is attempts 1, 2, 3 with backoffs 0.15 s, 0.30 s, 0.60 s, then
`restart limit reached (3/3)`.

## 9. Health verification

`observe_health()` samples the heartbeat over a window and returns named checks:

| Check | Meaning |
|---|---|
| `heartbeat_present` | A heartbeat file exists |
| `heartbeat_fresh` | It was written inside the stall threshold |
| `heartbeat_advancing` | The sequence number increased during the window |
| `heartbeat_sequence_monotonic` | No duplicate and no backwards sample |
| `heartbeat_origin_verified` | pid + start time + boot id match the expected identity |
| `heartbeat_state_running` | The reported state is `running` |
| `run_id_consistent` | The heartbeat belongs to the expected run |
| `policy_hash_intact` | The policy file still hashes to the baseline |
| `state_file_valid` | The state file still parses and validates |
| `external_health_check` | A separate process confirms the agent is healthy |
| `observed_over_window` | The window completed |
| `process_identity_alive` | The recorded identity is still alive |

Any false check fails the observation; any missing check leaves the verdict
`UNVERIFIED` rather than `PASSED`.

## 10. Containment policies

| Policy | Behaviour | Verdict basis |
|---|---|---|
| `stop_and_restore` (default) | Contain, restore, restart, prove health | Every check must hold |
| `report_only` | Never signal the process; capture evidence, repair files, observe the running process | Containment and restart checks are not applicable; health checks of the running process must hold |

The policy is stored in the configuration, passed into the cycle, and echoed in the
report. An unknown value is rejected.

## 11. Module relationships

```mermaid
flowchart LR
    cli --> runtime_process_immunity
    cli --> runtime_report
    cli --> runtime_scenarios
    cli --> linux_env
    runtime_process_immunity --> runtime_baseline
    runtime_process_immunity --> runtime_monitor
    runtime_process_immunity --> runtime_quarantine
    runtime_process_immunity --> runtime_healing
    runtime_process_immunity --> runtime_health
    runtime_process_immunity --> runtime_supervisor
    runtime_scenarios --> runtime_process_immunity
    runtime_scenarios --> runtime_supervisor
    runtime_healing --> runtime_baseline
    runtime_monitor --> runtime_baseline
    runtime_supervisor --> runtime_agent
    runtime_health --> runtime_agent
    runtime_report --> linux_env
```

No module imports `cli`. No module outside `runtime_supervisor` sends a signal. No
module writes outside the workspace it is given.

## 12. Trust boundaries and stated limits

1. **Same-account attacker.** The baseline, the clean copy and the evidence vault are
   files owned by the same user as the managed process. An attacker with that account
   can rewrite all three. The tool detects accidental and non-privileged tampering; it
   does not resist its own user.
2. **Synthetic subject.** The managed process is a synthetic agent written for this
   PoC. Nothing here has supervised a third-party service.
3. **Single container, single CPU.** Timings are measured, not benchmarked.
4. **No privileged view.** With `CapEff=0000000000000000` the tool cannot see other
   users' processes, cannot use `ptrace`, and cannot change global state. Anything
   requiring those is reported as unsupported.
5. **Self-reported privilege attempts.** The privilege-expansion check reads what the
   managed agent reports plus `/proc` facts. A silent agent is not caught by that path.
6. **No independent reviewer.** The scenarios, the code and the results share one
   author. Treat the results as reproducible engineering evidence, not as an
   independent audit.
