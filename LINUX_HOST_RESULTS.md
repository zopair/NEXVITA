# Linux Host Results

**Status: NOT EXECUTED.**
**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

No real Linux host was available to this work, so no host result is reported. This
page records why, exactly what is missing, and what would be required to run the host
campaign. Nothing in this repository may be read as a host validation.

## 1. The verdict, with its evidence

The classifier in `src/nexvita_immune/host_evidence.py` returned
**LINUX_CONTAINER** with **high** confidence: 5 container indicators, 0 host
indicators. The rule is explicit: a host verdict needs at least two positive host
indicators and zero container indicators.

| Check | Observed | Interpretation |
|---|---|---|
| PID 1 command | `runch-agent` | not a host init; a sandbox owns the PID namespace |
| PID 1 cgroup | `0::/` | PID 1 is at the root of a private cgroup namespace |
| `/run/systemd/system` | absent | no running systemd |
| `systemctl is-system-running` | `offline` | systemd is present as a binary but manages nothing here |
| Kernel build string | `Linux version 7.3.4 (runch@modal.com/careers)` | the kernel was built by a sandbox provider |
| Root mount | `ext4 /dev/root` | neutral: not an overlay, so this alone proves nothing either way |
| `/.dockerenv`, `/run/.containerenv` | absent | neutral: absence of a marker is not evidence of a host |
| `CapEff` | `0000000000000000` | no privileged observation is possible |

The container verdict rests on five independent facts, three of which are decisive on
their own (PID 1 identity, cgroup root, no systemd). It is not a guess from a single
indicator, and it was not worked around: the experiment reports the classification in
every bundle and in every report.

## 2. What is missing for a host run

To run H01–H21 as host results, all of the following are required:

1. A Linux machine where PID 1 is a real init (`systemd` or equivalent), with
   `/run/systemd/system` present and `systemctl is-system-running` reporting `running`
   or `degraded`.
2. A cgroup placement that belongs to the host, for example a path under
   `system.slice` or `user.slice`, rather than a private cgroup namespace root.
3. No sandbox build marker in the kernel identity, and no container runtime markers in
   the filesystem.
4. A stable, non-shared CPU and memory allocation, so latency figures mean something.
5. For the privileged observation cases: either a user with `CAP_SYS_PTRACE`/`CAP_SYS_ADMIN`
   and the explicit authorization to use it, or a separate privileged collector that the
   operator controls. The PoC deliberately never asks for root.
6. Written authorization to supervise a real service process, because every scenario
   stops and restarts the process it manages.

## 3. What a host run would add

| Property | Why the container cannot show it | Host scenario |
|---|---|---|
| Supervision of a process started by a service manager | no running systemd here | H08/H16 under systemd |
| Behaviour under a real host cgroup and CPU contention | single sandbox CPU, no host slices | H21 load |
| Observation of processes owned by other users | `CapEff=0`, no ptrace | H19 |
| Host-wide non-interference across users and services | no other users, no services | H15 |
| Latency under realistic load | one shared CPU, no real workload | H21 |

## 4. What was done instead

The same scenarios were executed as **Portable Runtime Validation** on this container:
475 trials across 21 scenarios, all meeting their recorded expectation, with four
independently verified evidence bundles. See
[PORTABLE_RUNTIME_VALIDATION.md](PORTABLE_RUNTIME_VALIDATION.md) and the mapping table
in [CONTAINER_VS_HOST.md](CONTAINER_VS_HOST.md).

Those results are **container results**. They do not become host results by being
repeated, and they are never labelled as such in any document, report or claim in this
repository.
