"""Raw host evidence and environment classification.

The classifier never guesses. It collects raw facts from the kernel and the
filesystem, records each fact with its source and its interpretation, and then
decides between three outcomes:

* ``LINUX_HOST``    - a real Linux system: a host init is PID 1, the cgroup tree
                      belongs to the host, and no sandbox marker is present.
* ``LINUX_CONTAINER`` - a container or sandbox: the evidence shows an isolated
                      PID 1, a container cgroup root, or an explicit marker.
* ``UNSUPPORTED``   - neither case can be established from the available evidence.

``HOST`` is only returned when positive host evidence exists **and** no container
indicator was found. Anything weaker is reported as ``UNSUPPORTED`` with the exact
missing proof listed, because presenting container results as host results would
be a false claim.

This module is independent of the immunity cycle: it reads facts and returns a
verdict. It does not decide whether a scenario may run.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import shutil
import subprocess
from typing import Any, Iterable

HOST = "LINUX_HOST"
CONTAINER = "LINUX_CONTAINER"
UNSUPPORTED = "UNSUPPORTED"

# Init programs that mean "this PID 1 is a real host init".
HOST_INITS = frozenset(
    {"systemd", "init", "openrc-init", "runit", "s6-svscan", "busybox", "launchd", "procd"}
)
# Strings that appear in the kernel build string of known sandbox providers.
SANDBOX_BUILD_MARKERS = ("runch@", "modal.com", "gvisor", "firecracker", "katacontainers")


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read(path: str, limit: int = 4096) -> str | None:
    try:
        with open(path, "rb") as handle:
            return handle.read(limit).decode("utf-8", "replace")
    except OSError:
        return None


def _read_status(path: str) -> dict[str, str]:
    text = _read(path) or ""
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields


@dataclass(frozen=True)
class Indicator:
    """One raw fact, where it came from, and what it points to."""

    indicator: str
    source: str
    observed: Any
    points_to: str  # "container" | "host" | "neutral"
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "indicator": self.indicator,
            "source": self.source,
            "observed": self.observed,
            "points_to": self.points_to,
            "note": self.note,
        }


@dataclass
class EnvironmentVerdict:
    kind: str
    confidence: str
    collected_at_utc: str
    indicators: list[Indicator] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    missing_proof: list[str] = field(default_factory=list)
    host_indicators: int = 0
    container_indicators: int = 0

    @property
    def is_host(self) -> bool:
        return self.kind == HOST

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "collected_at_utc": self.collected_at_utc,
            "classification": self.kind,
            "confidence": self.confidence,
            "host_indicators": self.host_indicators,
            "container_indicators": self.container_indicators,
            "reasons": list(self.reasons),
            "missing_proof_for_host": list(self.missing_proof),
            "indicators": [item.to_dict() for item in self.indicators],
            "rule": (
                "LINUX_HOST requires at least two positive host indicators and zero "
                "container indicators; LINUX_CONTAINER requires at least two container "
                "indicators; anything else is UNSUPPORTED"
            ),
        }


def collect_raw_evidence(workspace: str | Path | None = None) -> dict[str, Any]:
    """Read the raw facts the classification is built from. No interpretation."""
    status_self = _read_status("/proc/self/status")
    status_pid1 = _read_status("/proc/1/status")
    pid1_comm = (_read("/proc/1/comm") or "").strip()
    version = (_read("/proc/version") or "").strip()
    mountinfo = _read("/proc/self/mountinfo", 200000) or ""
    mounts = [line for line in mountinfo.splitlines() if line.strip()]
    root_mount = mounts[0] if mounts else ""
    overlay_count = sum(1 for line in mounts if " - overlay " in line)
    systemctl = None
    systemctl_path = shutil.which("systemctl")
    if systemctl_path:
        try:
            completed = subprocess.run(
                [systemctl_path, "is-system-running"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            systemctl = {
                "returncode": completed.returncode,
                "stdout": completed.stdout.strip(),
                "stderr": completed.stderr.strip(),
            }
        except (OSError, subprocess.SubprocessError) as exc:  # pragma: no cover - host dependent
            systemctl = {"error": str(exc)}
    namespaces = {}
    for name in ("pid", "mnt", "net", "user", "cgroup", "uts", "ipc"):
        target = f"/proc/self/ns/{name}"
        try:
            namespaces[name] = os.readlink(target)
        except OSError:
            namespaces[name] = None
    pid1_namespace = {}
    for name in ("pid", "cgroup"):
        try:
            pid1_namespace[name] = os.readlink(f"/proc/1/ns/{name}")
        except OSError:
            pid1_namespace[name] = None
    return {
        "collected_at_utc": _stamp(),
        "workspace": str(workspace) if workspace else None,
        "kernel": {
            "uname": platform.uname()._asdict(),
            "proc_version": version,
            "ostype": (_read("/proc/sys/kernel/ostype") or "").strip(),
            "osrelease": (_read("/proc/sys/kernel/osrelease") or "").strip(),
        },
        "pid1": {
            "comm": pid1_comm,
            "status_subset": {
                key: status_pid1.get(key)
                for key in ("Name", "Pid", "PPid", "Uid", "Gid", "NSpid", "CapEff", "NoNewPrivs")
            },
            "cgroup": (_read("/proc/1/cgroup") or "").strip(),
        },
        "self": {
            "status_subset": {
                key: status_self.get(key)
                for key in ("Name", "Pid", "PPid", "Uid", "Gid", "NSpid", "CapEff", "NoNewPrivs", "Seccomp")
            },
            "cgroup": (_read("/proc/self/cgroup") or "").strip(),
            "namespaces": namespaces,
        },
        "namespaces": {"self": namespaces, "pid1": pid1_namespace},
        "filesystem": {
            "root_mount": root_mount,
            "mount_count": len(mounts),
            "overlay_mounts": overlay_count,
            "dockerenv": os.path.exists("/.dockerenv"),
            "containerenv": os.path.exists("/run/.containerenv"),
            "run_systemd_system": os.path.exists("/run/systemd/system"),
            "etc_os_release": (_read("/etc/os-release") or "").strip().splitlines(),
        },
        "systemd": {"systemctl_present": systemctl_path is not None, "is_system_running": systemctl},
        "processes_visible": _count_processes(),
        "identity": {"uid": os.getuid(), "gid": os.getgid(), "euid": os.geteuid()},
    }


def _count_processes() -> int | None:
    try:
        return len([name for name in os.listdir("/proc") if name.isdigit()])
    except OSError:  # pragma: no cover - defensive
        return None


def classify(raw: dict[str, Any]) -> EnvironmentVerdict:
    """Turn raw facts into a verdict, with the reason for every indicator."""
    indicators: list[Indicator] = []
    pid1 = raw["pid1"]
    self_info = raw["self"]
    fs = raw["filesystem"]
    kernel = raw["kernel"]
    systemd = raw["systemd"]

    def add(name: str, source: str, observed: Any, points_to: str, note: str = "") -> None:
        indicators.append(Indicator(name, source, observed, points_to, note))

    comm = (pid1.get("comm") or "").strip()
    if comm:
        if comm in HOST_INITS:
            add("pid1_identity", "/proc/1/comm", comm, "host", "PID 1 is a known host init")
        else:
            add(
                "pid1_identity",
                "/proc/1/comm",
                comm,
                "container",
                "PID 1 is not a host init program; a container or sandbox owns the PID namespace",
            )
    else:
        add("pid1_identity", "/proc/1/comm", None, "neutral", "unreadable")

    cgroup_pid1 = (pid1.get("cgroup") or "").strip()
    if cgroup_pid1:
        host_style = ":" in cgroup_pid1 and not cgroup_pid1.endswith(":/") and "system.slice" in cgroup_pid1
        if host_style:
            add("pid1_cgroup", "/proc/1/cgroup", cgroup_pid1, "host", "PID 1 sits in a host system slice")
        elif cgroup_pid1 == "0::/" or cgroup_pid1.endswith(":/"):
            add(
                "pid1_cgroup",
                "/proc/1/cgroup",
                cgroup_pid1,
                "container",
                "PID 1 is at the root of a private cgroup namespace",
            )
        else:
            add("pid1_cgroup", "/proc/1/cgroup", cgroup_pid1, "neutral", "cgroup v1 style path")

    run_systemd = bool(fs.get("run_systemd_system"))
    add(
        "run_systemd_system",
        "/run/systemd/system",
        run_systemd,
        "host" if run_systemd else "container",
        "a running systemd creates this directory" if run_systemd else "no running systemd",
    )

    running = (systemd.get("is_system_running") or {}).get("stdout") if isinstance(systemd.get("is_system_running"), dict) else None
    if running:
        add(
            "systemctl_is_system_running",
            "systemctl is-system-running",
            running,
            "host" if running not in {"offline", "unknown", ""} else "container",
            "offline means systemd is not managing this system",
        )

    for marker, present in (("/.dockerenv", fs.get("dockerenv")), ("/run/.containerenv", fs.get("containerenv"))):
        add(
            "container_marker_file",
            marker,
            bool(present),
            "container" if present else "neutral",
            "marker present" if present else "marker absent (absence alone proves nothing)",
        )

    root_mount = fs.get("root_mount") or ""
    overlay = " - overlay " in root_mount
    add(
        "root_mount_type",
        "/proc/self/mountinfo",
        root_mount,
        "container" if overlay else "neutral",
        "an overlay root is common in containers but also used on some hosts",
    )

    version = (kernel.get("proc_version") or "").lower()
    hit = next((marker for marker in SANDBOX_BUILD_MARKERS if marker in version), None)
    add(
        "kernel_build_string",
        "/proc/version",
        version,
        "container" if hit else "neutral",
        f"kernel build string carries sandbox provider marker {hit!r}" if hit else "no sandbox provider marker",
    )

    nspid_self = (self_info.get("status_subset") or {}).get("NSpid")
    add(
        "pid_namespace_visibility",
        "/proc/self/status NSpid",
        nspid_self,
        "neutral",
        "a single NSpid value means this process sees one PID namespace",
    )

    pid1_ns = (raw.get("namespaces") or {}).get("pid1", {}).get("pid")
    self_ns = (raw.get("namespaces") or {}).get("self", {}).get("pid")
    if pid1_ns and self_ns:
        same = pid1_ns == self_ns
        add(
            "pid_namespace_shared_with_pid1",
            "/proc/*/ns/pid",
            {"pid1": pid1_ns, "self": self_ns},
            "neutral",
            "same namespace as PID 1" if same else "different PID namespace from PID 1",
        )

    cap_eff = (self_info.get("status_subset") or {}).get("CapEff")
    add(
        "effective_capabilities",
        "/proc/self/status CapEff",
        cap_eff,
        "neutral",
        "zero effective capabilities means no privileged observation is possible",
    )

    visible = raw.get("processes_visible")
    add(
        "process_count_visible",
        "/proc",
        visible,
        "neutral",
        "a small visible process count is consistent with a sandbox, not proof of one",
    )

    host_count = sum(1 for item in indicators if item.points_to == "host")
    container_count = sum(1 for item in indicators if item.points_to == "container")
    reasons = [
        f"{item.indicator}: {item.note} (observed {item.observed!r})"
        for item in indicators
        if item.points_to != "neutral"
    ]

    if host_count >= 2 and container_count == 0:
        kind = HOST
        confidence = "high" if host_count >= 4 else "medium"
        missing: list[str] = []
    elif container_count >= 2:
        kind = CONTAINER
        confidence = "high" if container_count >= 4 else "medium"
        missing = [
            "a PID 1 that is a real host init (observed: %r)" % (comm or "unreadable"),
            "a host cgroup placement such as system.slice (observed: %r)" % (cgroup_pid1 or "unreadable"),
            "a running systemd or equivalent host service manager (observed: %r)" % (running,),
            "absence of sandbox markers in the kernel build string and filesystem",
        ]
    else:
        kind = UNSUPPORTED
        confidence = "low"
        missing = [
            "fewer than two positive host indicators and fewer than two container indicators",
            "cannot establish either classification from the evidence collected",
        ]

    return EnvironmentVerdict(
        kind=kind,
        confidence=confidence,
        collected_at_utc=raw.get("collected_at_utc") or _stamp(),
        indicators=indicators,
        reasons=reasons,
        missing_proof=missing,
        host_indicators=host_count,
        container_indicators=container_count,
    )


def classify_environment(workspace: str | Path | None = None) -> tuple[EnvironmentVerdict, dict[str, Any]]:
    raw = collect_raw_evidence(workspace)
    return classify(raw), raw


def unsupported_capabilities(verdict: EnvironmentVerdict, raw: dict[str, Any]) -> list[str]:
    """What this environment cannot support, stated as facts, not as guesses."""
    caps: list[str] = []
    if not verdict.is_host:
        caps.append(
            "real host validation: this process is not on a Linux host "
            f"(classification {verdict.kind}, confidence {verdict.confidence})"
        )
    cap_eff = ((raw.get("self") or {}).get("status_subset") or {}).get("CapEff")
    if cap_eff in {"0000000000000000", None}:
        caps.append("privileged observation (CapEff is zero: no ptrace, no other users' processes)")
    if not (raw.get("systemd") or {}).get("systemctl_present"):
        caps.append("systemd unit supervision (systemctl not present)")
    if (raw.get("filesystem") or {}).get("overlay_mounts"):
        caps.append("host filesystem semantics (root filesystem is an overlay)")
    return caps


__all__ = [
    "CONTAINER",
    "HOST",
    "UNSUPPORTED",
    "EnvironmentVerdict",
    "Indicator",
    "classify",
    "classify_environment",
    "collect_raw_evidence",
    "unsupported_capabilities",
]
