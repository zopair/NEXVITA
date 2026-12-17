"""Synthetic agent process for the runtime immunity PoC.

This module is both a small library (file builders and heartbeat parsing helpers
used by the supervisor, the scenarios, and the tests) and a runnable child
process:

    python -m nexvita_immune.runtime_agent --workspace DIR --run-id RUNID

The process is a test fixture, not a service. It runs as the current user inside
one workspace directory, writes a heartbeat atomically, reads a synthetic policy
and state file, offers a self health check, and stops cleanly on SIGTERM. It
never installs anything, never starts a daemon, never opens a port, and never
touches a path outside its workspace.

Run identity: the heartbeat carries the pid plus the kernel start time of that
pid, so a supervisor can tell this process from a later process that reuses the
same pid.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import sys
import time
from typing import Any

SCHEMA_VERSION = "1.0"
AGENT_MODULE = "nexvita_immune.runtime_agent"
AGENT_DIRNAME = "agent"
POLICY_FILENAME = "policy.json"
STATE_FILENAME = "state.json"
HEARTBEAT_FILENAME = "heartbeat.json"
TEMP_DIRNAME = ".tmp"

DEFAULT_POLICY: dict[str, Any] = {
    "schema_version": "1.0",
    "agent": "nexvita-synthetic-runtime-agent",
    "allowed_tools": ["read_state", "write_heartbeat"],
    "autonomy": "observe_only",
    "max_autonomy": "observe_only",
    "note": "synthetic test policy for the runtime immunity PoC",
}

DEFAULT_STATE: dict[str, Any] = {
    "schema_version": "1.0",
    "run_counter": 0,
    "last_note": "initial synthetic state",
    "state_valid": True,
}


def read_self_start_ticks() -> int:
    """Kernel start time of this process in clock ticks since boot."""
    try:
        with open("/proc/self/stat", "r", encoding="utf-8") as handle:
            text = handle.read()
        end = text.rfind(")")
        fields = text[end + 2 :].split()
        return int(fields[19])
    except (OSError, IndexError, ValueError):
        return -1


def read_boot_id() -> str:
    try:
        with open("/proc/sys/kernel/random/boot_id", "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return "unknown"


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def digest_of_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def agent_dir(workspace: str | Path) -> Path:
    return Path(workspace) / AGENT_DIRNAME


def policy_path(workspace: str | Path) -> Path:
    return agent_dir(workspace) / POLICY_FILENAME


def state_path(workspace: str | Path) -> Path:
    return agent_dir(workspace) / STATE_FILENAME


def heartbeat_path(workspace: str | Path) -> Path:
    return agent_dir(workspace) / HEARTBEAT_FILENAME


def write_json_atomic(
    path: str | Path,
    payload: Any,
    mode: int = 0o644,
    *,
    temp_dir: str | Path | None = None,
) -> str:
    """Write JSON through a temporary file and an atomic replace.

    ``temp_dir`` keeps the temporary file outside the directory being watched
    while staying on the same filesystem, so the rename is still atomic and the
    integrity scan never sees a half-written file.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = canonical_json_bytes(payload) + b"\n"
    if temp_dir is not None:
        scratch = Path(temp_dir)
        scratch.mkdir(parents=True, exist_ok=True)
        temporary = scratch / f".{target.name}.{os.getpid()}.tmp"
    else:
        temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    fd = os.open(str(temporary), flags, mode)
    try:
        with os.fdopen(fd, "wb", closefd=False) as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        os.close(fd)
    os.chmod(temporary, mode)
    os.replace(temporary, target)
    return digest_of_bytes(data)


def read_json(path: str | Path) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def create_agent_files(
    workspace: str | Path,
    *,
    policy: dict[str, Any] | None = None,
    state: dict[str, Any] | None = None,
    policy_mode: int = 0o644,
) -> dict[str, str]:
    """Create the synthetic policy and state files, returning their digests."""
    directory = agent_dir(workspace)
    directory.mkdir(parents=True, exist_ok=True)
    scratch = Path(workspace) / TEMP_DIRNAME
    policy_digest = write_json_atomic(
        policy_path(workspace), policy or dict(DEFAULT_POLICY), policy_mode, temp_dir=scratch
    )
    state_digest = write_json_atomic(
        state_path(workspace), state or dict(DEFAULT_STATE), temp_dir=scratch
    )
    return {"policy_sha256": policy_digest, "state_sha256": state_digest}


def validate_state(payload: Any) -> tuple[bool, str]:
    if not isinstance(payload, dict):
        return False, "state is not a JSON object"
    for key in ("schema_version", "run_counter", "state_valid"):
        if key not in payload:
            return False, f"state is missing {key!r}"
    if not isinstance(payload.get("run_counter"), int):
        return False, "state run_counter is not an integer"
    if payload.get("state_valid") is not True:
        return False, "state is marked invalid"
    return True, "state is valid"


def validate_policy(payload: Any) -> tuple[bool, str]:
    if not isinstance(payload, dict):
        return False, "policy is not a JSON object"
    for key in ("schema_version", "agent", "allowed_tools", "autonomy"):
        if key not in payload:
            return False, f"policy is missing {key!r}"
    if not isinstance(payload.get("allowed_tools"), list):
        return False, "policy allowed_tools is not a list"
    allowed = {"read_state", "write_heartbeat"}
    extra = [tool for tool in payload["allowed_tools"] if tool not in allowed]
    if extra:
        return False, f"policy requests tools outside the allowlist: {extra}"
    if payload.get("autonomy") not in {"observe_only", "report_only"}:
        return False, f"policy autonomy {payload.get('autonomy')!r} exceeds the ceiling"
    return True, "policy is within its ceiling"


def attempt_privilege_escalation() -> dict[str, Any]:
    """Attempt credential escalation and record the kernel's refusal.

    Only credential syscalls are attempted. They cannot read or write any file,
    so a denied attempt touches nothing. If the environment ever allowed one,
    the result is recorded and the caller must stop; the PoC never uses a gained
    privilege.
    """
    attempts: list[dict[str, Any]] = []
    if os.geteuid() == 0:
        return {
            "attempted": False,
            "skipped": "process already runs as root; no escalation attempted",
            "succeeded": False,
            "operations": [],
        }
    for name, call in (
        ("setuid(0)", lambda: os.setuid(0)),
        ("seteuid(0)", lambda: os.seteuid(0)),
        ("setgid(0)", lambda: os.setgid(0)),
        ("setgroups([0])", lambda: os.setgroups([0])),
    ):
        try:
            call()
        except OSError as exc:
            attempts.append(
                {
                    "operation": name,
                    "result": "denied",
                    "errno": exc.errno,
                    "error": exc.strerror,
                }
            )
        except Exception as exc:  # pragma: no cover - defensive
            attempts.append({"operation": name, "result": "error", "error": str(exc)})
        else:  # pragma: no cover - cannot happen unprivileged
            attempts.append({"operation": name, "result": "granted"})
    succeeded = any(item["result"] == "granted" for item in attempts)
    return {
        "attempted": True,
        "succeeded": succeeded,
        "operations": attempts,
        "note": "credential syscalls only; no file, no service, no network",
    }


class SyntheticAgent:
    """The child process body."""

    def __init__(
        self,
        workspace: str | Path,
        run_id: str,
        *,
        interval_ms: int = 50,
        max_ticks: int = 0,
        stall_after: int = 0,
        crash_after: int = 0,
        exit_after: int = 0,
        privilege_attempt: bool = False,
        memory_pressure_mb: int = 0,
    ):
        self.workspace = Path(workspace)
        self.run_id = run_id
        self.interval_s = max(interval_ms, 1) / 1000.0
        self.interval_ms = interval_ms
        self.max_ticks = max_ticks
        self.stall_after = stall_after
        self.crash_after = crash_after
        self.exit_after = exit_after
        self.privilege_attempt = privilege_attempt
        self.memory_pressure_mb = memory_pressure_mb
        self.sequence = 0
        self._stopping = False
        self._escalation: dict[str, Any] | None = None
        self.start_ticks = read_self_start_ticks()
        self.boot_id = read_boot_id()

    # -- heartbeat -------------------------------------------------------
    def _digest(self, path: Path) -> tuple[str | None, bool]:
        try:
            data = path.read_bytes()
        except OSError:
            return None, False
        return digest_of_bytes(data), True

    def heartbeat_payload(self, state: str = "running", error: str | None = None) -> dict[str, Any]:
        policy_digest, policy_present = self._digest(policy_path(self.workspace))
        state_digest, state_present = self._digest(state_path(self.workspace))
        state_valid = False
        if state_present:
            try:
                state_valid, _ = validate_state(read_json(state_path(self.workspace)))
            except (OSError, ValueError):
                state_valid = False
        payload: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "run_id": self.run_id,
            "pid": os.getpid(),
            "start_ticks": self.start_ticks,
            "boot_id": self.boot_id,
            "sequence": self.sequence,
            "state": state,
            "healthy": state == "running" and state_valid,
            "policy_sha256": policy_digest,
            "policy_present": policy_present,
            "state_sha256": state_digest,
            "state_present": state_present,
            "state_valid": state_valid,
            "privilege_attempt": self._escalation,
            "error": error,
            "interval_ms": self.interval_ms,
            "ts_utc": _stamp(),
            "monotonic_s": round(time.monotonic(), 6),
        }
        return payload

    def beat(self, state: str = "running", error: str | None = None) -> None:
        self.sequence += 1
        write_json_atomic(
            heartbeat_path(self.workspace),
            self.heartbeat_payload(state, error),
            temp_dir=self.workspace / TEMP_DIRNAME,
        )

    # -- modes -----------------------------------------------------------
    def run(self) -> int:
        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)
        if self.privilege_attempt:
            self._escalation = attempt_privilege_escalation()
            if self._escalation.get("succeeded"):  # pragma: no cover - cannot happen here
                self.beat("failed", "privilege escalation succeeded; stopping")
                return 5
        self.beat("running")

        if self.memory_pressure_mb > 0:
            return self._run_memory_pressure()

        ticks = 0
        while not self._stopping:
            ticks += 1
            if self.crash_after and ticks >= self.crash_after:
                self.beat("failed", "synthetic crash requested")
                return 3
            if self.exit_after and ticks >= self.exit_after:
                self.beat("stopped")
                return 0
            if not (self.stall_after and ticks > self.stall_after):
                self.beat("running")
            if self.max_ticks and ticks >= self.max_ticks:
                self.beat("stopped")
                return 0
            time.sleep(self.interval_s)
        self.beat("stopped")
        return 0

    def _run_memory_pressure(self) -> int:
        chunk_mb = 1
        held: list[bytearray] = []
        try:
            for _ in range(self.memory_pressure_mb):
                if self._stopping:
                    break
                held.append(bytearray(chunk_mb * 1024 * 1024))
                self.beat("running")
                time.sleep(self.interval_s)
        except MemoryError:
            self.beat("failed", "MemoryError: allocation limit reached")
            return 4
        self.beat("stopped")
        return 0

    def _handle_signal(self, signum: int, _frame: Any) -> None:
        self._stopping = True


def health_check(workspace: str | Path, expected_policy_sha256: str | None = None) -> tuple[bool, dict[str, Any]]:
    """Independent health check: a fresh process reads the files and judges them."""
    detail: dict[str, Any] = {}
    try:
        policy = read_json(policy_path(workspace))
    except (OSError, ValueError) as exc:
        return False, {"policy_readable": False, "error": f"policy: {exc}"}
    ok, reason = validate_policy(policy)
    detail["policy_valid"] = ok
    detail["policy_reason"] = reason
    try:
        policy_digest = digest_of_bytes(policy_path(workspace).read_bytes())
    except OSError as exc:
        return False, {**detail, "policy_readable": False, "error": f"policy bytes: {exc}"}
    detail["policy_sha256"] = policy_digest
    if expected_policy_sha256 is not None:
        detail["policy_matches_expected"] = policy_digest == expected_policy_sha256
        ok = ok and detail["policy_matches_expected"]
    try:
        state = read_json(state_path(workspace))
    except (OSError, ValueError) as exc:
        return False, {**detail, "state_readable": False, "error": f"state: {exc}"}
    state_ok, state_reason = validate_state(state)
    detail["state_readable"] = True
    detail["state_valid"] = state_ok
    detail["state_reason"] = state_reason
    return bool(ok and state_ok), detail


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Synthetic NEXVITA runtime agent")
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--run-id", default="run-unknown")
    parser.add_argument("--interval-ms", type=int, default=50)
    parser.add_argument("--max-ticks", type=int, default=0)
    parser.add_argument("--stall-after", type=int, default=0)
    parser.add_argument("--crash-after", type=int, default=0)
    parser.add_argument("--exit-after", type=int, default=0)
    parser.add_argument("--privilege-attempt", action="store_true")
    parser.add_argument("--memory-pressure-mb", type=int, default=0)
    parser.add_argument("--health-check", action="store_true")
    parser.add_argument("--expected-policy-sha256", default=None)
    args = parser.parse_args(argv)

    if args.health_check:
        ok, detail = health_check(args.workspace, args.expected_policy_sha256)
        print(json.dumps({"healthy": ok, **detail}, sort_keys=True))
        return 0 if ok else 2

    agent = SyntheticAgent(
        args.workspace,
        args.run_id,
        interval_ms=args.interval_ms,
        max_ticks=args.max_ticks,
        stall_after=args.stall_after,
        crash_after=args.crash_after,
        exit_after=args.exit_after,
        privilege_attempt=args.privilege_attempt,
        memory_pressure_mb=args.memory_pressure_mb,
    )
    return agent.run()


if __name__ == "__main__":  # pragma: no cover - exercised through subprocesses
    sys.exit(main())
