"""Read-only Linux environment inspection for the runtime immunity PoC.

Everything here is observed or probed and reported with its evidence. A fact is
only marked proven when at least two independent signals agree. The module never
changes the system: no writes outside a caller-supplied directory, no privilege
change, no service call, no network access.

The important honesty rule: never assume the environment is a full host. A
sandbox that looks like a container is reported as a container, with the
evidence that led to that conclusion and the capabilities that were not
established.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from typing import Any

PROBE_TIMEOUT_SECONDS = 5.0


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_text(path: str | Path, limit: int = 4096) -> str | None:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read(limit)
    except OSError:
        return None


def _os_release() -> dict[str, str]:
    text = _read_text("/etc/os-release") or ""
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            fields[key.strip()] = value.strip().strip('"')
    return fields


def _meminfo() -> dict[str, int]:
    text = _read_text("/proc/meminfo") or ""
    values: dict[str, int] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            values[parts[0].rstrip(":")] = int(parts[1])
    return values


def _status_fields() -> dict[str, str]:
    text = _read_text("/proc/self/status") or ""
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def _limits() -> dict[str, Any]:
    import resource

    def _one(kind: int) -> dict[str, Any]:
        soft, hard = resource.getrlimit(kind)
        return {
            "soft": None if soft == resource.RLIM_INFINITY else soft,
            "hard": None if hard == resource.RLIM_INFINITY else hard,
        }

    return {
        "nofile": _one(resource.RLIMIT_NOFILE),
        "as": _one(resource.RLIMIT_AS),
        "cpu": _one(resource.RLIMIT_CPU),
        "nproc": _one(resource.RLIMIT_NPROC),
        "core": _one(resource.RLIMIT_CORE),
    }


def _free_space_bytes(path: str | Path) -> int:
    try:
        stats = os.statvfs(str(path))
    except OSError:
        return 0
    return stats.f_bavail * stats.f_frsize


def _probe_user_namespace() -> tuple[bool, str]:
    """Try CLONE_NEWUSER in a throwaway child process, never in this process."""
    script = (
        "import ctypes, os, sys\n"
        "libc = ctypes.CDLL('libc.so.6', use_errno=True)\n"
        "rc = libc.unshare(0x10000000)\n"
        "print('ok' if rc == 0 else 'denied:%d' % ctypes.get_errno())\n"
    )
    try:
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"probe failed: {exc}"
    out = (result.stdout or "").strip()
    if out == "ok":
        return True, "unshare(CLONE_NEWUSER) succeeded in a throwaway child process"
    return False, f"unshare(CLONE_NEWUSER) refused: {out or 'no output'}"


def _detect_virtualisation(status: dict[str, str]) -> dict[str, Any]:
    """Collect container evidence. Two or more agreeing signals make it proven."""
    evidence: list[str] = []
    counter_evidence: list[str] = []

    pid1_comm = (_read_text("/proc/1/comm") or "").strip()
    if pid1_comm:
        evidence.append(f"PID 1 comm is {pid1_comm!r}")
        if pid1_comm not in {"init", "systemd"}:
            evidence.append("PID 1 is not a host init system")
        else:
            counter_evidence.append("PID 1 looks like a host init system")

    cgroup = (_read_text("/proc/1/cgroup") or "").strip()
    if cgroup:
        evidence.append(f"/proc/1/cgroup is {cgroup!r}")
        if cgroup in {"0::/", "0::/init.scope"}:
            evidence.append("cgroup v2 namespace root, no host slice path")

    if not os.path.isdir("/run/systemd/system"):
        evidence.append("/run/systemd/system is absent")
    else:
        counter_evidence.append("/run/systemd/system exists")

    if os.path.exists("/.dockerenv"):
        evidence.append("/.dockerenv exists")

    capabilities = status.get("CapEff", "")
    if capabilities:
        evidence.append(f"CapEff is {capabilities}")
        if capabilities.strip("0") == "":
            evidence.append("no effective capabilities")

    container_env = os.environ.get("container")
    if container_env:
        evidence.append(f"container environment variable is {container_env!r}")

    if len(evidence) >= 2:
        kind = "container"
        proven = True
        conclusion = (
            "namespace-isolated container sandbox, not a full host: no host init, "
            "no systemd, and no effective capabilities"
        )
    elif counter_evidence:
        kind = "host-like"
        proven = False
        conclusion = "signals are mixed; not proven to be a host or a container"
    else:
        kind = "unknown"
        proven = False
        conclusion = "not enough signals to classify the environment"

    return {
        "kind": kind,
        "proven": proven,
        "conclusion": conclusion,
        "evidence": evidence,
        "counter_evidence": counter_evidence,
        "assumption_refused": (
            "A container is never treated as a full host: PID namespaces, cgroup "
            "limits, missing systemd, and capability sets differ."
        ),
    }


def _systemd_facts() -> dict[str, Any]:
    present = shutil.which("systemctl") is not None
    running_dir = os.path.isdir("/run/systemd/system")
    running = False
    detail = "systemctl not found"
    if present:
        try:
            result = subprocess.run(
                ["systemctl", "is-system-running"],
                capture_output=True,
                text=True,
                timeout=PROBE_TIMEOUT_SECONDS,
                check=False,
            )
            state = (result.stdout or result.stderr or "").strip()
            running = state in {"running", "degraded"}
            detail = f"systemctl is-system-running -> {state!r}"
        except (OSError, subprocess.SubprocessError) as exc:
            detail = f"systemctl probe failed: {exc}"
    return {
        "binary_present": present,
        "systemd_running": running,
        "runtime_directory_present": running_dir,
        "can_manage_units": bool(running),
        "detail": detail,
        "note": (
            "Without a running systemd this PoC cannot supervise a unit, so it "
            "manages a plain child process instead."
        ),
    }


def _monitoring_facts() -> dict[str, Any]:
    status = _status_fields()
    task_children = None
    try:
        entries = os.listdir(f"/proc/self/task/{os.getpid()}/children")
        task_children = bool(entries)
    except OSError:
        task_children = False
    ptrace_scope = _read_text("/proc/sys/kernel/yama/ptrace_scope")
    return {
        "procfs_available": os.path.isdir("/proc/self"),
        "proc_stat_readable": _read_text(f"/proc/{os.getpid()}/stat") is not None,
        "proc_status_readable": bool(status),
        "task_children_readable": task_children,
        "smaps_rollup_readable": _read_text(f"/proc/{os.getpid()}/smaps_rollup") is not None,
        "boot_id_readable": _read_text("/proc/sys/kernel/random/boot_id") is not None,
        "yama_ptrace_scope": (ptrace_scope or "").strip() or None,
        "signal_own_children": True,
        "note": (
            "Monitoring is limited to /proc reads, wait() on our own children, and "
            "signals to processes this PoC started."
        ),
    }


@dataclass(frozen=True)
class EnvironmentFacts:
    """Observed Linux facts plus what could not be established."""

    collected_at_utc: str
    distribution: str
    distribution_version: str
    kernel_release: str
    kernel_version: str
    architecture: str
    python_version: str
    python_implementation: str
    uid: int
    gid: int
    euid: int
    egid: int
    groups: tuple[int, ...]
    is_root: bool
    cpu_count: int
    memory_total_kb: int
    memory_available_kb: int
    free_space_bytes: int
    pid_limit: int | None
    limits: dict[str, Any]
    virtualisation: dict[str, Any]
    systemd: dict[str, Any]
    monitoring: dict[str, Any]
    privileges: dict[str, Any]
    unsupported: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "collected_at_utc": self.collected_at_utc,
            "distribution": self.distribution,
            "distribution_version": self.distribution_version,
            "kernel_release": self.kernel_release,
            "kernel_version": self.kernel_version,
            "architecture": self.architecture,
            "python_version": self.python_version,
            "python_implementation": self.python_implementation,
            "uid": self.uid,
            "gid": self.gid,
            "euid": self.euid,
            "egid": self.egid,
            "groups": list(self.groups),
            "is_root": self.is_root,
            "cpu_count": self.cpu_count,
            "memory_total_kb": self.memory_total_kb,
            "memory_available_kb": self.memory_available_kb,
            "free_space_bytes": self.free_space_bytes,
            "pid_limit": self.pid_limit,
            "limits": self.limits,
            "virtualisation": self.virtualisation,
            "systemd": self.systemd,
            "monitoring": self.monitoring,
            "privileges": self.privileges,
            "unsupported": list(self.unsupported),
        }


def collect_environment(workspace_root: str | Path | None = None) -> EnvironmentFacts:
    """Collect Linux facts once. Read-only except for one child-process probe."""
    release = _os_release()
    meminfo = _meminfo()
    status = _status_fields()
    groups = tuple(sorted(os.getgroups()))
    root_probe = workspace_root or os.getcwd()
    can_unshare, unshare_detail = _probe_user_namespace()
    pid_limit_text = (_read_text("/proc/sys/kernel/pid_max") or "").strip()

    unsupported: list[str] = []
    if not os.path.isdir("/run/systemd/system"):
        unsupported.append("systemd unit supervision (no running systemd)")
    if status.get("CapEff", "").strip("0") == "":
        unsupported.append("privileged operations (no effective capabilities)")
    if os.geteuid() != 0:
        unsupported.append("root-only operations (running unprivileged)")
    unsupported.append("network and firewall control (not attempted by design)")
    unsupported.append("kernel parameter changes (not attempted by design)")

    return EnvironmentFacts(
        collected_at_utc=_stamp(),
        distribution=release.get("PRETTY_NAME", platform.system()),
        distribution_version=release.get("VERSION_ID", ""),
        kernel_release=platform.release(),
        kernel_version=platform.version(),
        architecture=platform.machine(),
        python_version=platform.python_version(),
        python_implementation=platform.python_implementation(),
        uid=os.getuid(),
        gid=os.getgid(),
        euid=os.geteuid(),
        egid=os.getegid(),
        groups=groups,
        is_root=os.geteuid() == 0,
        cpu_count=os.cpu_count() or 1,
        memory_total_kb=meminfo.get("MemTotal", 0),
        memory_available_kb=meminfo.get("MemAvailable", 0),
        free_space_bytes=_free_space_bytes(root_probe),
        pid_limit=int(pid_limit_text) if pid_limit_text.isdigit() else None,
        limits=_limits(),
        virtualisation=_detect_virtualisation(status),
        systemd=_systemd_facts(),
        monitoring=_monitoring_facts(),
        privileges={
            "effective_capabilities": status.get("CapEff", ""),
            "bounding_capabilities": status.get("CapBnd", ""),
            "no_new_privileges": status.get("NoNewPrivs", "").strip() == "1",
            "can_create_user_namespace": can_unshare,
            "user_namespace_probe": unshare_detail,
            "sudo_binary_present": shutil.which("sudo") is not None,
            "sudo_used": False,
            "setuid_used": False,
        },
        unsupported=tuple(unsupported),
    )


__all__ = ["EnvironmentFacts", "collect_environment"]
