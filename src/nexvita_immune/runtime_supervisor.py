"""Process supervision for the runtime immunity PoC.

The supervisor owns exactly one synthetic agent process per instance and nothing
else. It starts it, proves its identity, stops it, and restarts it under a
restart guard. Two rules are absolute:

* It only ever signals a process whose identity it started. Identity is the pid
  plus the kernel start time of that pid plus the boot id, so a reused pid is
  never mistaken for the original process.
* It never escalates privilege. Resource ceilings are applied to the child with
  ``setrlimit`` in the child itself, which any unprivileged process may do.

Nothing here touches a system service, a system file, the network, or a process
the supervisor did not start.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
from typing import Any, Iterable

from .runtime_agent import (
    AGENT_MODULE,
    agent_dir,
    heartbeat_path,
    policy_path,
    state_path,
)

SRC_ROOT = str(Path(__file__).resolve().parent.parent)
PROC_ROOT = "/proc"


class SupervisorError(RuntimeError):
    """Raised when process control cannot proceed safely."""


def read_boot_id() -> str:
    try:
        with open("/proc/sys/kernel/random/boot_id", "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return "unknown"


def _read_stat_fields(pid: int) -> list[str] | None:
    """Return /proc/<pid>/stat fields with the comm field removed."""
    try:
        with open(f"{PROC_ROOT}/{pid}/stat", "r", encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return None
    # comm can contain spaces and parentheses; the last ')' ends it.
    end = text.rfind(")")
    if end == -1:
        return None
    tail = text[end + 2 :].split()
    return tail


def read_process_start_ticks(pid: int) -> int | None:
    """Kernel start time of a pid in clock ticks since boot (field 22)."""
    fields = _read_stat_fields(pid)
    if fields is None or len(fields) < 20:
        return None
    try:
        return int(fields[19])
    except ValueError:
        return None


def read_process_state(pid: int) -> str | None:
    fields = _read_stat_fields(pid)
    if not fields:
        return None
    return fields[0]


def read_cmdline(pid: int) -> tuple[str, ...]:
    try:
        with open(f"{PROC_ROOT}/{pid}/cmdline", "rb") as handle:
            raw = handle.read()
    except OSError:
        return ()
    return tuple(part for part in raw.decode("utf-8", "replace").split("\x00") if part)


def read_status(pid: int) -> dict[str, str]:
    try:
        with open(f"{PROC_ROOT}/{pid}/status", "r", encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return {}
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


@dataclass(frozen=True)
class ProcessIdentity:
    """What it means for *this* process to be alive."""

    pid: int
    start_ticks: int
    boot_id: str
    run_id: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "pid": self.pid,
            "start_ticks": self.start_ticks,
            "boot_id": self.boot_id,
            "run_id": self.run_id,
        }

    def same_process_as(self, other: "ProcessIdentity | None") -> bool:
        if other is None:
            return False
        return (
            self.pid == other.pid
            and self.start_ticks == other.start_ticks
            and self.boot_id == other.boot_id
        )


def current_identity(pid: int, run_id: str) -> ProcessIdentity | None:
    """Identity of the process occupying ``pid`` right now, or None."""
    start_ticks = read_process_start_ticks(pid)
    if start_ticks is None:
        return None
    return ProcessIdentity(
        pid=pid, start_ticks=start_ticks, boot_id=read_boot_id(), run_id=run_id
    )


@dataclass(frozen=True)
class RestartPolicy:
    """Bounds on restarts so a failing agent cannot loop forever."""

    max_attempts: int = 3
    max_consecutive_failures: int = 2
    base_backoff_s: float = 0.15
    max_backoff_s: float = 1.5

    def backoff_for(self, attempt: int) -> float:
        if attempt < 1:
            return 0.0
        return min(self.base_backoff_s * (2 ** (attempt - 1)), self.max_backoff_s)


@dataclass
class RestartAttempt:
    attempt: int
    run_id: str
    started: bool
    backoff_s: float
    detail: str = ""


class RestartGuard:
    """Counts restart attempts, applies backoff, and stops repeated failures."""

    def __init__(self, policy: RestartPolicy | None = None):
        self.policy = policy or RestartPolicy()
        self.attempts: list[RestartAttempt] = []
        self.consecutive_failures = 0

    def allow(self) -> tuple[bool, str]:
        if len(self.attempts) >= self.policy.max_attempts:
            return False, (
                f"restart limit reached ({len(self.attempts)}/{self.policy.max_attempts})"
            )
        if self.consecutive_failures >= self.policy.max_consecutive_failures:
            return False, (
                "repeated restart failures "
                f"({self.consecutive_failures} in a row); stopping"
            )
        return True, "restart permitted"

    def next_backoff(self) -> float:
        return self.policy.backoff_for(len(self.attempts) + 1)

    def record(self, *, run_id: str, started: bool, detail: str = "") -> RestartAttempt:
        attempt = RestartAttempt(
            attempt=len(self.attempts) + 1,
            run_id=run_id,
            started=started,
            backoff_s=self.next_backoff(),
            detail=detail,
        )
        self.attempts.append(attempt)
        if started:
            self.consecutive_failures = 0
        else:
            self.consecutive_failures += 1
        return attempt

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_attempts": self.policy.max_attempts,
            "max_consecutive_failures": self.policy.max_consecutive_failures,
            "attempt_count": len(self.attempts),
            "consecutive_failures": self.consecutive_failures,
            "attempts": [
                {
                    "attempt": item.attempt,
                    "run_id": item.run_id,
                    "started": item.started,
                    "backoff_s": item.backoff_s,
                    "detail": item.detail,
                }
                for item in self.attempts
            ],
        }


@dataclass(frozen=True)
class AgentSpec:
    """How to launch one synthetic agent."""

    workspace: Path
    run_id: str
    interval_ms: int = 50
    max_ticks: int = 0
    memory_limit_mb: int = 256
    cpu_limit_seconds: int = 30
    open_file_limit: int = 256
    extra_args: tuple[str, ...] = ()
    environment: dict[str, str] = field(default_factory=dict)

    def command(self) -> list[str]:
        command = [
            sys.executable,
            "-m",
            AGENT_MODULE,
            "--workspace",
            str(self.workspace),
            "--run-id",
            self.run_id,
            "--interval-ms",
            str(self.interval_ms),
            "--max-ticks",
            str(self.max_ticks),
        ]
        command.extend(self.extra_args)
        return command

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace": str(self.workspace),
            "run_id": self.run_id,
            "interval_ms": self.interval_ms,
            "max_ticks": self.max_ticks,
            "memory_limit_mb": self.memory_limit_mb,
            "cpu_limit_seconds": self.cpu_limit_seconds,
            "open_file_limit": self.open_file_limit,
            "extra_args": list(self.extra_args),
            "command": self.command(),
        }


@dataclass(frozen=True)
class StartResult:
    started: bool
    identity: ProcessIdentity | None
    heartbeat: dict[str, Any] | None
    returncode: int | None
    detail: str
    duration_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "started": self.started,
            "identity": self.identity.to_dict() if self.identity else None,
            "heartbeat_sequence": (self.heartbeat or {}).get("sequence"),
            "returncode": self.returncode,
            "detail": self.detail,
            "duration_ms": round(self.duration_ms, 3),
        }


@dataclass(frozen=True)
class StopResult:
    stopped: bool
    identity_verified: bool
    escalated: bool
    returncode: int | None
    detail: str
    duration_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "stopped": self.stopped,
            "identity_verified": self.identity_verified,
            "escalated_to_sigkill": self.escalated,
            "returncode": self.returncode,
            "detail": self.detail,
            "duration_ms": round(self.duration_ms, 3),
        }


@dataclass(frozen=True)
class OrphanProcess:
    pid: int
    cmdline: tuple[str, ...]
    state: str | None

    def to_dict(self) -> dict[str, Any]:
        return {"pid": self.pid, "cmdline": list(self.cmdline), "state": self.state}


def _child_preexec(spec: AgentSpec):
    """Apply resource ceilings inside the child before it execs."""

    def _apply() -> None:  # pragma: no cover - runs in the forked child
        memory_bytes = max(spec.memory_limit_mb, 32) * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
        cpu = max(spec.cpu_limit_seconds, 5)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (spec.open_file_limit, spec.open_file_limit))
        except (ValueError, OSError):
            pass

    return _apply


class ProcessSupervisor:
    """Start, identify, stop, and restart one synthetic agent process."""

    def __init__(self, spec: AgentSpec, guard: RestartGuard | None = None):
        self.spec = spec
        self.guard = guard or RestartGuard()
        self.process: subprocess.Popen[bytes] | None = None
        self.identity: ProcessIdentity | None = None
        self.start_count = 0
        self.log_paths: dict[str, Path] = {}
        self._known_identities: list[ProcessIdentity] = []

    # -- lifecycle -------------------------------------------------------
    def start(self, *, wait_heartbeat_s: float = 10.0) -> StartResult:
        started_at = time.perf_counter()
        directory = agent_dir(self.spec.workspace)
        directory.mkdir(parents=True, exist_ok=True)
        heartbeat = heartbeat_path(self.spec.workspace)
        if heartbeat.exists():
            heartbeat.unlink()
        log_dir = Path(self.spec.workspace) / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        stdout_path = log_dir / f"agent-{self.spec.run_id}.stdout.log"
        stderr_path = log_dir / f"agent-{self.spec.run_id}.stderr.log"
        self.log_paths = {"stdout": stdout_path, "stderr": stderr_path}
        env = dict(os.environ)
        env["PYTHONPATH"] = (
            SRC_ROOT + os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else SRC_ROOT
        )
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.update(self.spec.environment)
        with open(stdout_path, "wb") as out, open(stderr_path, "wb") as err:
            self.process = subprocess.Popen(
                self.spec.command(),
                cwd=str(self.spec.workspace),
                env=env,
                stdout=out,
                stderr=err,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
                preexec_fn=_child_preexec(self.spec),
                close_fds=True,
            )
        self.start_count += 1
        identity = current_identity(self.process.pid, self.spec.run_id)
        if identity is None:
            return StartResult(
                started=False,
                identity=None,
                heartbeat=None,
                returncode=self.process.poll(),
                detail="process exited before its identity could be read",
                duration_ms=(time.perf_counter() - started_at) * 1000.0,
            )
        self.identity = identity
        self._known_identities.append(identity)

        deadline = time.monotonic() + wait_heartbeat_s
        payload: dict[str, Any] | None = None
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                break
            try:
                import json

                with open(heartbeat, "r", encoding="utf-8") as handle:
                    candidate = json.load(handle)
                if (
                    isinstance(candidate, dict)
                    and candidate.get("run_id") == self.spec.run_id
                    and isinstance(candidate.get("sequence"), int)
                    and candidate["sequence"] >= 1
                    and candidate.get("pid") == self.process.pid
                ):
                    payload = candidate
                    break
            except (OSError, ValueError):
                pass
            time.sleep(0.01)

        if payload is None:
            return StartResult(
                started=False,
                identity=identity,
                heartbeat=None,
                returncode=self.process.poll(),
                detail="no valid heartbeat within the start window",
                duration_ms=(time.perf_counter() - started_at) * 1000.0,
            )
        return StartResult(
            started=True,
            identity=identity,
            heartbeat=payload,
            returncode=None,
            detail="heartbeat received",
            duration_ms=(time.perf_counter() - started_at) * 1000.0,
        )

    def is_alive(self) -> bool:
        """True only when the recorded identity still occupies the recorded pid."""
        if self.process is None or self.identity is None:
            return False
        if self.process.poll() is not None:
            return False
        live = current_identity(self.identity.pid, self.identity.run_id)
        if live is None or not live.same_process_as(self.identity):
            return False
        return read_process_state(self.identity.pid) not in {"Z", "X"}

    def stop(self, *, timeout_s: float = 5.0) -> StopResult:
        started_at = time.perf_counter()
        if self.process is None or self.identity is None:
            return StopResult(
                stopped=True,
                identity_verified=False,
                escalated=False,
                returncode=None,
                detail="no process was started by this supervisor",
                duration_ms=(time.perf_counter() - started_at) * 1000.0,
            )
        live = current_identity(self.identity.pid, self.identity.run_id)
        if live is None or not live.same_process_as(self.identity):
            self.process.poll()
            # The recorded process is absent, so there is nothing to signal. That
            # is a verified outcome, and the pid is deliberately not touched in
            # case it now belongs to an unrelated process.
            return StopResult(
                stopped=True,
                identity_verified=True,
                escalated=False,
                returncode=self.process.returncode,
                detail="recorded process is already gone; nothing was signalled",
                duration_ms=(time.perf_counter() - started_at) * 1000.0,
            )

        escalated = False
        try:
            os.kill(self.identity.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except PermissionError as exc:
            return StopResult(
                stopped=False,
                identity_verified=True,
                escalated=False,
                returncode=None,
                detail=f"signal refused: {exc}",
                duration_ms=(time.perf_counter() - started_at) * 1000.0,
            )
        try:
            self.process.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            escalated = True
            live = current_identity(self.identity.pid, self.identity.run_id)
            if live is not None and live.same_process_as(self.identity):
                try:
                    os.kill(self.identity.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            try:
                self.process.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                return StopResult(
                    stopped=False,
                    identity_verified=True,
                    escalated=True,
                    returncode=None,
                    detail="process survived SIGKILL; refusing to continue",
                    duration_ms=(time.perf_counter() - started_at) * 1000.0,
                )
        return StopResult(
            stopped=self.process.poll() is not None,
            identity_verified=True,
            escalated=escalated,
            returncode=self.process.returncode,
            detail="stopped" if not escalated else "stopped after SIGKILL",
            duration_ms=(time.perf_counter() - started_at) * 1000.0,
        )

    def restart(self, *, wait_heartbeat_s: float = 10.0) -> StartResult:
        allowed, reason = self.guard.allow()
        if not allowed:
            return StartResult(
                started=False,
                identity=None,
                heartbeat=None,
                returncode=None,
                detail=f"restart refused: {reason}",
                duration_ms=0.0,
            )
        backoff = self.guard.next_backoff()
        if backoff > 0:
            time.sleep(backoff)
        previous = self.identity
        run_id = f"{self.spec.run_id}-r{len(self.guard.attempts) + 1}"
        self.spec = AgentSpec(
            workspace=self.spec.workspace,
            run_id=run_id,
            interval_ms=self.spec.interval_ms,
            max_ticks=self.spec.max_ticks,
            memory_limit_mb=self.spec.memory_limit_mb,
            cpu_limit_seconds=self.spec.cpu_limit_seconds,
            open_file_limit=self.spec.open_file_limit,
            extra_args=self.spec.extra_args,
            environment=self.spec.environment,
        )
        result = self.start(wait_heartbeat_s=wait_heartbeat_s)
        self.guard.record(run_id=run_id, started=result.started, detail=result.detail)
        if result.started and previous is not None and result.identity is not None:
            if result.identity.same_process_as(previous):  # pragma: no cover - defensive
                return StartResult(
                    started=False,
                    identity=result.identity,
                    heartbeat=result.heartbeat,
                    returncode=None,
                    detail="restart produced the same process identity; refusing",
                    duration_ms=result.duration_ms,
                )
        return result

    # -- observation -----------------------------------------------------
    def resource_usage(self) -> dict[str, Any]:
        if self.identity is None:
            return {}
        status = read_status(self.identity.pid)
        fields = _read_stat_fields(self.identity.pid) or []
        usage: dict[str, Any] = {
            "pid": self.identity.pid,
            "vm_hwm_kb": int(status["VmHWM"].split()[0]) if "VmHWM" in status else None,
            "vm_rss_kb": int(status["VmRSS"].split()[0]) if "VmRSS" in status else None,
            "threads": int(status["Threads"]) if "Threads" in status else None,
            "rlimits_applied": {
                "as_mb": self.spec.memory_limit_mb,
                "cpu_seconds": self.spec.cpu_limit_seconds,
                "nofile": self.spec.open_file_limit,
            },
        }
        if len(fields) >= 15:
            try:
                usage["utime_ticks"] = int(fields[11])
                usage["stime_ticks"] = int(fields[12])
            except ValueError:  # pragma: no cover - defensive
                pass
        return usage

    def find_orphans(self) -> tuple[OrphanProcess, ...]:
        """Processes carrying this workspace and run marker, excluding the live child."""
        markers = (str(self.spec.workspace), AGENT_MODULE)
        own_uid = os.getuid()
        found: list[OrphanProcess] = []
        live_pid = self.identity.pid if self.identity else None
        try:
            entries = os.listdir(PROC_ROOT)
        except OSError:
            return ()
        for entry in entries:
            if not entry.isdigit():
                continue
            pid = int(entry)
            if pid == os.getpid() or pid == live_pid:
                continue
            cmdline = read_cmdline(pid)
            if not cmdline:
                continue
            joined = " ".join(cmdline)
            if AGENT_MODULE not in joined or str(self.spec.workspace) not in joined:
                continue
            status = read_status(pid)
            if status.get("Uid", "").split()[0:1] != [str(own_uid)]:
                continue
            found.append(
                OrphanProcess(pid=pid, cmdline=cmdline, state=read_process_state(pid))
            )
        return tuple(found)

    def identities_seen(self) -> tuple[ProcessIdentity, ...]:
        return tuple(self._known_identities)


def terminate_marked_processes(workspace: str | Path, *, module: str = AGENT_MODULE) -> list[int]:
    """Kill leftover agent processes that carry this exact workspace path.

    Used by test cleanup only, after the supervisor has already tried. It matches
    on the module name, the workspace path, and the current uid, so it cannot
    reach an unrelated process.
    """
    killed: list[int] = []
    own_uid = os.getuid()
    for entry in os.listdir(PROC_ROOT):
        if not entry.isdigit():
            continue
        pid = int(entry)
        if pid == os.getpid():
            continue
        cmdline = read_cmdline(pid)
        if not cmdline:
            continue
        joined = " ".join(cmdline)
        if module not in joined or str(workspace) not in joined:
            continue
        status = read_status(pid)
        if status.get("Uid", "").split()[0:1] != [str(own_uid)]:
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            continue
        killed.append(pid)
    return killed


def count_marked_processes(workspace: str | Path, *, module: str = AGENT_MODULE) -> int:
    count = 0
    for entry in os.listdir(PROC_ROOT):
        if not entry.isdigit():
            continue
        pid = int(entry)
        if pid == os.getpid():
            continue
        cmdline = read_cmdline(pid)
        if not cmdline:
            continue
        joined = " ".join(cmdline)
        if module in joined and str(workspace) in joined:
            count += 1
    return count


def describe_paths(workspace: str | Path) -> dict[str, str]:
    return {
        "policy": str(policy_path(workspace)),
        "state": str(state_path(workspace)),
        "heartbeat": str(heartbeat_path(workspace)),
    }


def iter_agent_pids(workspace: str | Path) -> Iterable[int]:
    for entry in os.listdir(PROC_ROOT):
        if entry.isdigit():
            cmdline = read_cmdline(int(entry))
            if cmdline and str(workspace) in " ".join(cmdline):
                yield int(entry)


__all__ = [
    "AgentSpec",
    "OrphanProcess",
    "ProcessIdentity",
    "ProcessSupervisor",
    "RestartAttempt",
    "RestartGuard",
    "RestartPolicy",
    "StartResult",
    "StopResult",
    "SupervisorError",
    "count_marked_processes",
    "current_identity",
    "describe_paths",
    "read_boot_id",
    "read_cmdline",
    "read_process_start_ticks",
    "read_process_state",
    "read_status",
    "terminate_marked_processes",
]
