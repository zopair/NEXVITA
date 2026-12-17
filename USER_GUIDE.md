# NEXVITA Linux Runtime Immunity Tool — User Guide

**Tool:** `nexvita-immune` 1.0.0
**Platform:** Linux only (uses `/proc`, `/proc/<pid>/stat`, pidfd)
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This guide takes you from a clean checkout to a running proof, then to reading what
the tool recorded. Every command below was run on Ubuntu 22.04.5 with Python 3.10.12 as
an unprivileged user; the output shown is copied from that run.

The tool has no paid dependency, no network call, no service and no root requirement.
It needs Python 3.10 or newer and nothing else.

---

## 1. Install locally

No package index is needed and no dependency is downloaded.

```bash
git clone https://github.com/zopair/NEXVITA.git
cd NEXVITA
git checkout poc/linux-runtime-immune-tool-v1
```

**Run straight from the source tree (no install):**

```bash
PYTHONPATH=src python -m nexvita_immune.cli doctor
```

**Or install the `nexvita-immune` command for your user:**

```bash
python -m pip install --user --no-deps -e .
export PATH="$HOME/.local/bin:$PATH"
nexvita-immune --version
# nexvita-immune 1.0.0
```

If `pip` reports that the script went to a directory that is not on `PATH`, add that
directory as shown above. Nothing is installed system-wide, and no service is created.

## 2. Check what this machine can do

```bash
nexvita-immune doctor
```

```text
nexvita-immune 1.0.0 — environment report
  distribution      : Ubuntu 22.04.5 LTS (22.04)
  kernel            : 7.3.4 x86_64
  python            : 3.10.12 (CPython)
  user              : uid 1000 gid 1000 groups [1000]
  memory / disk     : 2040788 kB total, 532492193792 B free
  environment type  : container (proven=True)
    evidence        : PID 1 comm is 'runch-agent'; PID 1 is not a host init system; /proc/1/cgroup is '0::/'; cgroup v2 namespace root, no host slice path
  systemd           : present=True running=False
  capabilities      : CapEff=0000000000000000 no_new_privs=True
  pidfd available   : True
  /proc monitoring  : stat=True status=True boot_id=True children=True
  unsupported here  :
    - systemd unit supervision (no running systemd)
    - privileged operations (no effective capabilities)
    - root-only operations (running unprivileged)
    - network and firewall control (not attempted by design)
    - kernel parameter changes (not attempted by design)
```

Read the `unsupported here` list before expecting anything else. It is the tool
telling you what it will not pretend to do on this machine. `--json` prints the same
facts as JSON for your own tooling.

## 3. Create your first monitoring workspace

```bash
nexvita-immune init --workspace /tmp/demo
```

```text
workspace   : /tmp/demo
config      : /tmp/demo/immunity.json
baseline    : /tmp/demo/.immune/baseline.json (sha256 fd89a4f609fd115954f651083e389f60c292df1e3bb3d4baeeb9eaa7898efb1d)
monitored   : policy.json, state.json
evidence    : /tmp/demo/.immune/quarantine
next        : run `nexvita-immune run --workspace /tmp/demo`
```

What you now have:

| Path | Meaning |
|---|---|
| `/tmp/demo/immunity.json` | The configuration: monitored files, heartbeat interval, stall threshold, observation window, restart limits, containment policy |
| `/tmp/demo/agent/policy.json`, `state.json` | The monitored files, created by the synthetic agent |
| `/tmp/demo/.immune/baseline.json` | The sealed baseline: SHA-256, size and mode of each monitored file, plus the manifest hash |
| `/tmp/demo/.immune/clean-copy/files/` | The verified copy used to restore |
| `/tmp/demo/.immune/quarantine/` | Where evidence will be recorded |

Useful flags:

```bash
nexvita-immune init --workspace /tmp/lab --heartbeat-ms 100 --stall-threshold 1.0 \
                    --observation 1.0 --max-restarts 2 --containment report_only
```

`--containment report_only` means "never signal the process; capture evidence, repair
the files, and prove the running process is healthy". Use it when you want the safest
possible first run. `init` refuses to overwrite an existing configuration unless you
pass `--force`.

## 4. Run a safe experiment

A fault is injected on purpose so you can watch the whole cycle. Nothing outside the
workspace is touched.

```bash
nexvita-immune run --workspace /tmp/demo --fault policy_modified --incident INC-DEMO-1
```

```text
incident    : INC-DEMO-1
process     : pid 3257 start_ticks 63388 run nexvita-immune-20261217T064630Z
fault       : policy_modified -> /tmp/demo/agent/policy.json
detection   : policy_modified
evidence    : 2 record(s), chain intact=True
policy      : stop_and_restore
containment : contained
restore     : verified
restart     : 1 attempt(s), 1 successful
health      : passed
status      : PASSED
stop        : identity verified=True returncode=0
report      : /tmp/demo/.immune/incidents/INC-DEMO-1.json
```

Read it as a sequence: the process identity was recorded before anything else, the
fault was detected, evidence was written before repair, containment verified the
identity before signalling, the restore verified, one restart was attempted and
counted as successful only after the health observation passed.

Available faults: `policy_modified`, `policy_deleted`, `state_corrupted`,
`permissions_changed`, `process_kill`.

**A clean run** (no injected fault) shows that the tool does not raise false alarms:

```bash
nexvita-immune run --workspace /tmp/demo --duration 3 --incident INC-CLEAN
```

`--duration` is the observation window in seconds. Expect `detection : no fault` and
`status : NO_ACTION`.

**The full fault matrix** runs sixteen scenarios in their own temporary directories:

```bash
nexvita-immune test                    # all sixteen
nexvita-immune test --scenario F02 --scenario F10
```

**The experiment** reproduces the matrix, runs a longer clean run, repeats faults until
the restart ceiling, and checks that a process outside the tool is untouched:

```bash
python examples/run_operational_immunity_experiment.py --workspace /tmp/experiment
```

It prints a report path and that report's SHA-256, and exits non-zero if any section
fails. Results of the recorded run are in [EXPERIMENTAL_RESULTS.md](EXPERIMENTAL_RESULTS.md).

## 5. Read status, evidence and reports

**Status** answers "what is running, and what happened last":

```bash
nexvita-immune status --workspace /tmp/demo
```

```text
workspace   : /tmp/demo
monitoring  : policy.json, state.json
process     : pid 3258 run nexvita-immune-20261217T064630Z-r1 sequence 17 state stopped healthy False
heartbeat   : 0.104s old, identity match=False
incidents   : 1
last        : INC-DEMO-1 -> PASSED
```

A `run` stops the process it started before it exits, so after a run the last
heartbeat reads `state stopped`. `identity match=False` there is correct: the recorded
process is gone, and the tool will not claim a live process it cannot verify.

**Inspect** shows the configuration, the baseline hashes, the evidence chain and the
incident files:

```bash
nexvita-immune inspect --workspace /tmp/demo
```

**Report** prints one incident, the latest by default:

```bash
nexvita-immune report --workspace /tmp/demo
nexvita-immune report --workspace /tmp/demo --incident INC-DEMO-1 --json
```

```text
incident    : INC-DEMO-1
status      : PASSED
scenarios   : 1
restarts    : 1
evidence    : 2 file(s)
failures    : 0
file        : /tmp/demo/.immune/incidents/INC-DEMO-1.json
sha256      : 3a9eb5222d1fa54ca000ffb7ea809e03caf99fc4aafecebf96f5e1e40d0351f3
```

Inside the JSON report, the sections you will use most:

| Key | What it tells you |
|---|---|
| `timeline` | Ordered stages of the incident with cumulative offsets in ms, ending in the verdict |
| `detection_time` | Detection cost for the cycle |
| `containment_results` | What containment did, and whether the identity was verified first |
| `restart_count`, `restart_attempts` | How many attempts, which incident each belonged to, backoff, and whether health verified |
| `health_check_results` | Every named check with its true/false value |
| `evidence_sha256` | SHA-256 of each evidence file, so you can re-hash and compare |
| `important_file_sha256` | SHA-256 of the policy, state and heartbeat files |
| `file_hashes_before_after` | Baseline hash against the hash after recovery, and whether they match |
| `extra_notes.final_process_state` | Whether the process was stopped, its return code, and the orphan count |
| `extra_notes.stop_decisions` | Every signal decision: recorded identity, live identity, whether a pidfd was used |
| `unsupported_capabilities` | What this host could not support, carried into every report |
| `failures` | What failed, in the tool's own words |

## 6. Stop everything

```bash
nexvita-immune stop --workspace /tmp/demo
```

```text
stopped     : 0 registered process(es)
note        : only processes this tool started and registered are signalled
```

`stop` signals only processes this tool started and registered in this workspace. It
never kills by name, by user or by path. If a run is interrupted, run `stop` again;
then check `nexvita-immune inspect` for the evidence already written.

## 7. Exit codes

| Code | Meaning |
|---|---|
| 0 | Healthy, recovered, or nothing to do |
| 1 | Usage or configuration problem you can fix (bad path, missing `immunity.json`, unknown scenario) |
| 2 | A fault was detected and recovery or verification failed |
| 3 | A fault was detected, the process was contained, and recovery did not complete |

`--help` on any command prints its usage and exits 0.

## 8. Troubleshooting

| Symptom | Cause | What to do |
|---|---|---|
| `no immunity.json in /path; run nexvita-immune init --workspace /path first` | The workspace was never initialised, or the path is wrong | Run `init` for that exact path |
| `the configured monitored files differ from the trusted baseline` | `immunity.json` was edited after `init` | Re-initialise with `init --force` if the new file list is the trusted one; do not edit the config to make a run start |
| `immunity.json already exists; pass --force to re-initialise` | `init` will not overwrite a configuration silently | Add `--force` only when you mean to replace the baseline |
| `status` shows `state stopped` right after a run | The run stops the process it started | Expected. Start a new run to observe a live process |
| `health : not proven` and `status : FAILED` | A post-restart health check failed; the report lists which one | Open the report, read `health_check_results` and `failures` |
| `restart refused: restart limit reached (n/n)` | The restart ceiling was reached | That is the loop prevention. Investigate the fault, then start a new incident with a higher `--max-restarts` if justified |
| `doctor` lists `systemd unit supervision` as unsupported | No running systemd on this host | Expected in a container. The tool does not create services or boot entries |
| `report` says `no incidents recorded` | Nothing has run in that workspace yet | Run `nexvita-immune run --workspace ...` first |
| Everything looks healthy but nothing was monitored | `report_only` containment, or a clean run | `policy : report_only` means nothing is signalled; `NO_ACTION` means no fault was found |

## 9. What to read next

- [FEATURES.md](FEATURES.md) — what is verified, what is partial, what is unsupported
- [ARCHITECTURE.md](ARCHITECTURE.md) — how the cycle, evidence and recovery work
- [EXPERIMENTAL_RESULTS.md](EXPERIMENTAL_RESULTS.md) — the measured numbers
- [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) — where every file belongs

## 10. Limits you should know before trusting it

- It supervises only processes it started itself. It is not a general process manager.
- It cannot defend the workspace against someone who already has your Unix account: the
  baseline, clean copy and evidence are files you can write.
- It has never supervised a production service. The subject in every test is a
  synthetic agent written for this PoC.
- Detection is rule-based and deterministic; there is no learning component.
- Timing figures were measured in one container on one CPU. Do not read them as a
  performance guarantee.
