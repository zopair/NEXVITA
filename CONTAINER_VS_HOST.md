# Container versus Host

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

This page compares two environments honestly: the container this work ran in, and the
Linux host it could not run on. It also maps every host test to the portable test that
was executed instead, and states what each substitution does and does not prove.

## 1. The environments side by side

| Property | This container (measured) | A real host (required) |
|---|---|---|
| PID 1 | `runch-agent`, a sandbox agent | `systemd` or another real init |
| cgroup placement | `0::/` (private namespace root) | a host slice such as `system.slice` |
| Service manager | systemd binary present, `is-system-running = offline` | running systemd |
| Kernel identity | `7.3.4`, build string carries `runch@modal.com` | distribution kernel, no sandbox marker |
| Root filesystem | `ext4 /dev/root` | host filesystem (may be LVM, btrfs, ext4…) |
| CPU / memory | 1 CPU, 2 040 788 kB total, shared | dedicated or at least not shared with other tenants |
| Effective capabilities | `0000000000000000` | whatever the operator grants, under authorization |
| Other users' processes | not observable | observable with the right privilege |
| Users / services | one unprivileged user, no services | real services and users |
| Latency meaning | indicative only | representative for that machine |

Any comparison of latency between the two would be a comparison of hardware and
isolation, not of the software. That is why no host latency is reported at all.

## 2. What was executed, and what it is called

| Campaign | Status | Trials | Where the numbers are |
|---|---|---|---|
| Container replication of H01–H21 (Portable Runtime Validation) | EXECUTED | 475 | [PORTABLE_RUNTIME_VALIDATION.md](PORTABLE_RUNTIME_VALIDATION.md) |
| Linux host campaign H01–H21 | **NOT EXECUTED** | 0 | [LINUX_HOST_RESULTS.md](LINUX_HOST_RESULTS.md) |

## 3. Host test → portable alternative mapping

Every host-dependent test has a portable alternative. The equivalence class is stated
plainly: **PARTIAL** means the shared property was tested but not the host-specific
mechanism; **NOT EQUIVALENT** means the host property was not tested at all.

| Host test | Why it could not run here | Portable alternative | Shared property | What the alternative proved | What it did not prove | Class | Requirements to run the host test |
|---|---|---|---|---|---|---|---|
| H01–H12, H17, H18, H20, H21 as host results | the environment is a container (see classification) | H01–H12, H17, H18, H20, H21 executed in the container | the immunity cycle: detection, evidence, containment, restore, restart, health, verdict | every stage works against a real child process on a real kernel | nothing about host-level service management, host cgroups or host load | **PARTIAL** | a Linux host with a real init and a host cgroup placement |
| Supervision under systemd | `systemctl is-system-running = offline` | H16 stop and cleanup, H08 restart | process stop, restart and cleanup leave no orphan | the tool stops only what it started and leaves nothing behind | that the tool integrates with a service manager, unit files, or restart policies | **NOT EQUIVALENT** | running systemd and authorization to register a unit |
| Privileged observation (other users' processes) | `CapEff = 0000000000000000`, no ptrace | H19 capability failure, fail closed | the tool records the missing capability and refuses to act | it fails closed instead of pretending | that it can observe or contain another user's process | **NOT EQUIVALENT** | a privileged collector under operator control, or a granted capability with authorization |
| Host-wide non-interference | one user, no services | H15 bystander process | a process outside the test scope is untouched | a full recovery cycle left an unrelated process alive | that no other service or user on a real host would be affected | **PARTIAL** | a host with real services and a before/after service inventory |
| Load and latency under contention | one shared CPU, no real workload | H21 load, latency and stability | the cost of one supervised cycle is measured, not guessed | cycle wall time, supervisor CPU time and agent peak RSS are recorded | production-representative latency or throughput | **PARTIAL** | a host with a realistic workload and a controlled measurement window |
| Host kernel-level protection (IMA/EVM, eBPF) | not implemented and not privileged | none | none | nothing | nothing | **NOT EQUIVALENT** (no portable substitute exists) | a host, a privileged collector and new code |

## 4. Rules this page enforces

1. A container result is never counted as a host result, in any document, report,
   metrics file or claim.
2. A PARTIAL substitution is described as partial, with the property that was and was
   not tested.
3. Where no portable substitute exists, the cell says so instead of offering a weaker
   test as if it were the same thing.
4. No latency, throughput or reliability figure is compared across the two
   environments, because the difference would measure the hardware, not the software.
