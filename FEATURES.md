# NEXVITA Linux Runtime Immunity Tool — Feature Register

**Component:** `nexvita-immune` (package `src/nexvita_immune`)
**Tool version:** 1.0.0
**Scope of this document:** feature register for the runtime CLI as delivered on
`poc/linux-runtime-immune-tool-v1`. Its 353-test count is a historical tool-branch baseline;
the later independent validation campaign and 379-test hosted PR validation run (#186) are
recorded in [STATISTICAL_RECONCILIATION.md](reports/STATISTICAL_RECONCILIATION.md),
[RELEASE_READINESS.md](RELEASE_READINESS.md), and [the technical attestation](docs/RELEASE_ATTESTATION.md).
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This register exists to stop the project from over-claiming. Every feature carries
a classification, the evidence that supports it, and the limit that evidence does
not cross.

## How to read the classifications

| Classification | Meaning |
|---|---|
| **IMPLEMENTED_AND_VERIFIED** | Code exists, automated tests exercise it, and a recorded run on this branch shows the behaviour. |
| **IMPLEMENTED_BUT_UNVERIFIED** | Code exists and runs, but no test or recorded run proves the claimed behaviour. |
| **PARTIAL** | Part of the behaviour exists; a named part is missing or only holds under conditions stated with it. |
| **PLANNED** | Designed and not built. No code. |
| **UNSUPPORTED** | Not available in this environment, or deliberately refused by design. |

"Verified" here means *verified inside one unprivileged Linux container against a
synthetic agent process this tool started itself*. It does not mean verified
against production services, privileged attackers, or real user workloads.

---

## 1. Environment and workspace

| # | Feature | Classification | Evidence |
|---|---|---|---|
| 1.1 | `doctor` reports distribution, kernel, Python, uid/gid, memory, disk, cgroup, systemd state, effective capabilities, pidfd availability, `/proc` readability, and the list of capabilities this host cannot support | IMPLEMENTED_AND_VERIFIED | `test_runtime_tool_cli.py::test_doctor_reports_capabilities_and_container`, `::test_doctor_json_is_parseable`; live output in [USER_GUIDE.md](USER_GUIDE.md) |
| 1.2 | Container detection from three independent signals (PID 1 identity, `/proc/1/cgroup`, absence of a host init) rather than from a single hint | IMPLEMENTED_AND_VERIFIED | `linux_env.collect_environment()`; the recorded run reports `container (proven=True)` with the evidence lines it used |
| 1.3 | `init` creates the workspace, the synthetic agent files, the configuration, the sealed baseline and the clean copy | IMPLEMENTED_AND_VERIFIED | `test_init_creates_config_and_baseline`, `::test_init_force_rebuilds_the_baseline` |
| 1.4 | `init` refuses to overwrite an existing configuration without `--force`, and refuses a monitored file that does not exist or a workspace that is a file | IMPLEMENTED_AND_VERIFIED | `::test_init_refuses_to_overwrite_without_force`, `::test_init_rejects_a_monitored_file_that_does_not_exist`, `::test_init_rejects_a_workspace_that_is_a_file` |
| 1.5 | `run` refuses to start when the configured monitored files differ from the trusted baseline, so a possibly compromised state is never silently re-baselined | IMPLEMENTED_AND_VERIFIED | `::test_run_refuses_a_configuration_that_diverges_from_the_baseline` |
| 1.6 | The tool writes only inside its workspace, never uses `sudo`, never touches a system file, never creates a service, never opens a port | IMPLEMENTED_BUT_UNVERIFIED as an absolute property | The code contains no such call and every test workspace is a temporary directory. The property is enforced by review and by the small, readable call surface, not by a sandbox that could stop a mistake. |

## 2. Integrity monitoring and evidence

| # | Feature | Classification | Evidence |
|---|---|---|---|
| 2.1 | SHA-256 baseline of an explicit file list, with size, permission bits, and a sealed manifest hash | IMPLEMENTED_AND_VERIFIED | `runtime_baseline.py`; `test_runtime_self_healing.py` (baseline tampering), F04–F07 |
| 2.2 | Clean copy of every monitored file, held outside the monitored directory and verified before use | IMPLEMENTED_AND_VERIFIED | `build_golden_baseline`, `clean_copy_status`; F09 corrupts the clean copy and the restore is refused |
| 2.3 | Detection of modification, deletion, corruption, permission change and unauthorised addition | IMPLEMENTED_AND_VERIFIED | F04, F05, F06, F07 in the reproduced matrix |
| 2.4 | Append-only evidence vault with a hash chain; a tampered record breaks the chain and the cycle then refuses to trust its own evidence | IMPLEMENTED_AND_VERIFIED | F10 (evidence log tampered); `QuarantineVault.verify_chain()` |
| 2.5 | Process evidence captured before any repair: pid, start time, boot id, cmdline, `/proc` status subset, resource use, heartbeat, findings, identity history | IMPLEMENTED_AND_VERIFIED | `capture_process_evidence()`; every incident report carries the evidence file hashes |
| 2.6 | Verified restore from the clean copy, refused when the clean copy no longer matches the baseline | IMPLEMENTED_AND_VERIFIED | F09, F12; `test_runtime_self_healing.py` |
| 2.7 | Evidence survives a failed recovery and a repeated incident | IMPLEMENTED_AND_VERIFIED | F14 (three consecutive incidents), `test_runtime_self_healing.py` repeated-incident case |

## 3. Process identity and safe termination

| # | Feature | Classification | Evidence |
|---|---|---|---|
| 3.1 | Every process this tool creates is recorded with pid, `/proc/<pid>/stat` start time, boot id, run id and cmdline | IMPLEMENTED_AND_VERIFIED | `ProcessIdentity`, `ProcessIdentityRegistry`; `test_runtime_tool_fixes.py` |
| 3.2 | Identity is re-verified immediately before each signal, and every decision is logged with the recorded and the live identity | IMPLEMENTED_AND_VERIFIED | `ProcessSupervisor._signal()`; incident reports carry `stop_decisions` |
| 3.3 | A process the test did not create and record is never signalled, even when it matches a name or a workspace marker | IMPLEMENTED_AND_VERIFIED | `test_runtime_tool_fixes.py` (foreign-process refusal), F15 negative control |
| 3.4 | PID reuse is detected: a recycled pid with a different start time is not the recorded process | IMPLEMENTED_AND_VERIFIED | `test_runtime_tool_fixes.py` (pid reuse), `test_linux_runtime_immunity.py` |
| 3.5 | A process that exits during identity verification is handled without signalling anything | IMPLEMENTED_AND_VERIFIED | `test_runtime_tool_fixes.py` |
| 3.6 | Signals go through a pidfd where the kernel supports it, with a verified-pid fallback where it does not | IMPLEMENTED_AND_VERIFIED on this host (pidfd available, used in every recorded stop) | `stop_decisions[].used_pidfd`; `pidfd_supported()`; fallback path covered by unit test with the probe forced off |
| 3.7 | SIGTERM first; SIGKILL only after a second identity verification and a timeout, and recorded as an escalation | IMPLEMENTED_AND_VERIFIED | `StopDecision.escalated`; escalation test in `test_runtime_tool_fixes.py` |
| 3.8 | Orphan detection for processes carrying this workspace marker, with a negative control proving the detector can see one | IMPLEMENTED_AND_VERIFIED | F15; `count_marked_processes()` |

## 4. Heartbeat and health validation

| # | Feature | Classification | Evidence |
|---|---|---|---|
| 4.1 | Strict type validation of every heartbeat field; a string `"false"` is rejected, not read as a boolean | IMPLEMENTED_AND_VERIFIED | `test_runtime_tool_fixes.py` (wrong-typed boolean) |
| 4.2 | The heartbeat carries the writer's pid, start time and boot id; the pid is verified in every sample | IMPLEMENTED_AND_VERIFIED | `Heartbeat.start_ticks`, `.boot_id`; stale-pid test |
| 4.3 | The heartbeat identity is compared with the restarted process identity, so a heartbeat from a different process is rejected | IMPLEMENTED_AND_VERIFIED | heartbeat-from-a-different-process test |
| 4.4 | Sequence numbers must advance; duplicate and stale samples are rejected | IMPLEMENTED_AND_VERIFIED | duplicate/stalled-heartbeat test |
| 4.5 | A stalled heartbeat (no advance within the threshold) and a stopped heartbeat are distinguished and both detected | IMPLEMENTED_AND_VERIFIED | F02 (stall), F03 (process killed) |
| 4.6 | State and policy hash are re-validated on every cycle, and the independent health check runs as a separate process | IMPLEMENTED_AND_VERIFIED | `observe_health()` checks list in every incident report |
| 4.7 | A sample whose origin cannot be proven fails the observation instead of counting as healthy | IMPLEMENTED_AND_VERIFIED | `heartbeat_origin_verified` check; clean-run report shows it `true` for the verified case |

## 5. Restart accounting and loop prevention

| # | Feature | Classification | Evidence |
|---|---|---|---|
| 5.1 | A restart counts as successful only after every post-restart health check passes | IMPLEMENTED_AND_VERIFIED | `RestartAttempt.health_verified`/`.success`; successful-start-then-failed-health test |
| 5.2 | A failed health check after a restart is a failed recovery cycle, not a success | IMPLEMENTED_AND_VERIFIED | same test; F12 (verification failing after restore) |
| 5.3 | Maximum attempt count is enforced; further faults are refused with a stated reason | IMPLEMENTED_AND_VERIFIED | repeated-faults experiment: attempts 1, 2, 3 then `restart limit reached (3/3)` |
| 5.4 | Backoff between attempts is bounded and recorded per attempt | IMPLEMENTED_AND_VERIFIED | recorded backoffs 0.15 s, 0.30 s, 0.60 s |
| 5.5 | Each incident gets its own id, and attempts are attributed to the incident that caused them | IMPLEMENTED_AND_VERIFIED | `RestartGuard.begin_incident()`; `incident_id` on every attempt |
| 5.6 | Recovery after an earlier success still respects the ceiling (a success does not reset the loop counter for the same incident) | IMPLEMENTED_AND_VERIFIED | `test_runtime_tool_fixes.py` recovery-failing-after-an-earlier-success case |

## 6. Containment policy

| # | Feature | Classification | Evidence |
|---|---|---|---|
| 6.1 | `stop_and_restore` (default): verify identity, contain the process, restore files, restart, prove health | IMPLEMENTED_AND_VERIFIED | F01–F16; CLI run example |
| 6.2 | `report_only`: never signal the managed process; capture evidence, repair the files, then prove the process that kept running is healthy | IMPLEMENTED_AND_VERIFIED | `test_run_with_report_only_containment_never_signals_the_process`; containment recorded as `null`, restart attempts `0` |
| 6.3 | An unknown containment policy is rejected instead of silently falling back to a default | IMPLEMENTED_AND_VERIFIED | `ValueError` in `run_runtime_immunity_cycle`, `init --containment` restricted to the known values |

## 7. Command line tool

| # | Feature | Classification | Evidence |
|---|---|---|---|
| 7.1 | `nexvita-immune` console entry point plus `python -m nexvita_immune.cli`, same behaviour | IMPLEMENTED_AND_VERIFIED | `test_module_entry_point_runs`, `::test_console_script_is_declared` |
| 7.2 | Subcommands `doctor`, `init`, `inspect`, `run`, `status`, `test`, `report`, `stop`, each with its own `--help` | IMPLEMENTED_AND_VERIFIED | parametrised help test over all eight commands |
| 7.3 | Documented exit codes: 0 healthy/recovered, 1 usage or configuration problem, 2 recovery or verification failed, 3 detected and contained but not recovered | IMPLEMENTED_AND_VERIFIED | CLI tests; argparse usage errors are mapped to 1 so a bare 2 never means "bad arguments" |
| 7.4 | Every command works on an uninitialised workspace by failing with one clear sentence and exit 1 | IMPLEMENTED_AND_VERIFIED | `test_commands_need_an_initialised_workspace` |
| 7.5 | One incident report per incident: timeline, stage timings, SHA-256 of evidence and important files, restart attempt list, every check result, final process state | IMPLEMENTED_AND_VERIFIED | `test_incident_report_has_a_timeline_attempts_and_final_state` |
| 7.6 | `test` runs the F01–F16 matrix, or a named subset, and exits non-zero when a scenario fails | IMPLEMENTED_AND_VERIFIED | `test_test_runs_a_single_scenario`, `::test_test_rejects_an_unknown_scenario` |
| 7.7 | `stop` signals only processes this tool started and registered | IMPLEMENTED_AND_VERIFIED | `terminate_registered_processes()`; `test_stop_with_nothing_registered_is_safe` |

## 8. Experiment and fault matrix

| # | Feature | Classification | Evidence |
|---|---|---|---|
| 8.1 | Sixteen fault scenarios, each with recorded expectations compared against recorded actuals | IMPLEMENTED_AND_VERIFIED | 16/16 reproduced in the current run, 18 197 ms total |
| 8.2 | Operational Immunity Experiment v1: historical / reproduced / new / non-reproducible sections, a longer clean run, repeated faults, restart-limit blocking, bystander non-interference, orphan count | IMPLEMENTED_AND_VERIFIED | `examples/run_operational_immunity_experiment.py`, `reports/operational-immunity-experiment.json` |
| 8.3 | Resource limits on the managed process (`RLIMIT_AS`, CPU seconds) with the peak observed | IMPLEMENTED_AND_VERIFIED | F16: 96 MB limit, agent asks for 200 MB, agent is killed, cycle restarts it |
| 8.4 | Privilege-expansion attempt recorded and the uid/capabilities proven unchanged | PARTIAL | F13 records the attempt and shows `CapEff` unchanged. Detection of the attempt depends on the managed agent's own report in its heartbeat, so an agent that hides the attempt is not caught by this path. |

## 9. Not available here, or refused by design

| # | Item | Classification | Reason |
|---|---|---|---|
| 9.1 | systemd unit supervision / automatic start on boot | UNSUPPORTED | `doctor` reports `systemd present=True running=False`; no unit is created and no boot integration exists. Recorded as unsupported rather than simulated. |
| 9.2 | Privileged operations, root-only checks, capability grants | UNSUPPORTED | effective capabilities are `0000000000000000`, uid 1000. The tool never requests or needs them. |
| 9.3 | Firewall, network isolation, kernel parameter changes | UNSUPPORTED | Not attempted by design. The tool opens no port and changes no global setting. |
| 9.4 | Defence against an attacker who controls the same Unix account | UNSUPPORTED | The baseline, clean copy and evidence vault are writable by that account. A same-account attacker can rewrite all three. This is a stated limit, not a bug. |
| 9.5 | More than one managed process per workspace | PLANNED | One supervisor per workspace today. |
| 9.6 | Kernel-level integrity (IMA/EVM, eBPF tracing), tamper-evident remote evidence store | PLANNED | Design only. |
| 9.7 | Machine-learning anomaly detection | PLANNED | Detection is rule-based and deterministic. |
| 9.8 | macOS and Windows support | UNSUPPORTED | The identity, `/proc` and pidfd logic is Linux-specific. |
| 9.9 | "Complete immunity system", guaranteed prevention, production readiness | UNSUPPORTED | Never claimed. See the limits section of [README.md](README.md). |

## 10. What this register does not establish

- That the tool is safe to point at a production service. It has only ever supervised
  a synthetic agent it created.
- That the timings generalise. They were measured on one container with one CPU.
- That the evidence is forensically complete. It is a bounded, hashed snapshot of
  the facts the tool could read at detection time.
- That the classification of the sixteen scenarios is independent. The same author
  wrote the scenarios and the code they exercise.
