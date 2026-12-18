"""Heartbeat and health verification for the runtime immunity PoC.

A restart is not proof of recovery. This module supplies the evidence that turns
a running process into a proven healthy one: a heartbeat that is fresh and
advancing, a run identity that belongs to the new process, an independent health
check that reads the files, and an observation window in which nothing degrades.

The health check is deliberately a separate process (``python -m
nexvita_immune.runtime_agent --health-check``), so "the agent says it is fine" is
never accepted as proof.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any, Callable

from .runtime_agent import AGENT_MODULE, heartbeat_path
from .runtime_supervisor import SRC_ROOT, ProcessIdentity

REQUIRED_HEARTBEAT_FIELDS = (
    "schema_version",
    "run_id",
    "pid",
    "start_ticks",
    "boot_id",
    "sequence",
    "state",
    "healthy",
    "policy_sha256",
    "state_valid",
    "ts_utc",
)


class HeartbeatError(ValueError):
    """Raised when a heartbeat payload is missing, mistyped, or malformed."""


def _require_bool(value: Any, field: str) -> bool:
    """Only a real JSON boolean is accepted; the string "false" is not False."""
    if type(value) is not bool:
        raise HeartbeatError(f"{field} must be a JSON boolean, got {type(value).__name__}")
    return value


def _require_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise HeartbeatError(f"{field} must be an integer, got {type(value).__name__}")
    return int(value)


def _require_str(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise HeartbeatError(f"{field} must be a non-empty string")
    return value


@dataclass(frozen=True)
class Heartbeat:
    run_id: str
    pid: int
    start_ticks: int
    boot_id: str
    sequence: int
    state: str
    healthy: bool
    policy_sha256: str | None
    policy_present: bool
    state_sha256: str | None
    state_valid: bool
    privilege_attempt: dict[str, Any] | None
    error: str | None
    interval_ms: int
    ts_utc: str
    monotonic_s: float | None

    @classmethod
    def from_payload(cls, payload: Any) -> "Heartbeat":
        if not isinstance(payload, dict):
            raise HeartbeatError("heartbeat is not a JSON object")
        missing = [key for key in REQUIRED_HEARTBEAT_FIELDS if key not in payload]
        if missing:
            raise HeartbeatError(f"heartbeat is missing fields: {missing}")
        return cls(
            run_id=_require_str(payload["run_id"], "run_id"),
            pid=_require_int(payload["pid"], "pid"),
            start_ticks=_require_int(payload["start_ticks"], "start_ticks"),
            boot_id=_require_str(payload["boot_id"], "boot_id"),
            sequence=_require_int(payload["sequence"], "sequence"),
            state=_require_str(payload["state"], "state"),
            healthy=_require_bool(payload["healthy"], "healthy"),
            policy_sha256=payload.get("policy_sha256"),
            policy_present=_require_bool(payload.get("policy_present", True), "policy_present"),
            state_sha256=payload.get("state_sha256"),
            state_valid=_require_bool(payload["state_valid"], "state_valid"),
            privilege_attempt=payload.get("privilege_attempt"),
            error=payload.get("error"),
            interval_ms=_require_int(payload.get("interval_ms", 0), "interval_ms"),
            ts_utc=_require_str(payload["ts_utc"], "ts_utc"),
            monotonic_s=payload.get("monotonic_s"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "pid": self.pid,
            "start_ticks": self.start_ticks,
            "boot_id": self.boot_id,
            "sequence": self.sequence,
            "state": self.state,
            "healthy": self.healthy,
            "policy_sha256": self.policy_sha256,
            "state_valid": self.state_valid,
            "privilege_attempt": self.privilege_attempt,
            "error": self.error,
            "interval_ms": self.interval_ms,
            "ts_utc": self.ts_utc,
        }


def read_heartbeat(path: str | Path) -> Heartbeat | None:
    """Read and validate a heartbeat, returning None when it is absent."""
    import json

    target = Path(path)
    try:
        with open(target, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    try:
        return Heartbeat.from_payload(payload)
    except HeartbeatError:
        return None


def heartbeat_age_seconds(path: str | Path) -> float | None:
    try:
        return max(0.0, time.time() - os.stat(path).st_mtime)
    except OSError:
        return None


def wait_for_heartbeat(
    path: str | Path,
    *,
    run_id: str | None = None,
    min_sequence: int = 1,
    timeout_s: float = 10.0,
) -> Heartbeat | None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        beat = read_heartbeat(path)
        if beat is not None and beat.sequence >= min_sequence:
            if run_id is None or beat.run_id == run_id:
                return beat
        time.sleep(0.01)
    return None


def run_external_health_check(
    workspace: str | Path,
    *,
    expected_policy_sha256: str | None = None,
    timeout_s: float = 20.0,
) -> tuple[bool, dict[str, Any]]:
    """Run the agent's health check as a separate process and read its verdict."""
    env = dict(os.environ)
    env["PYTHONPATH"] = SRC_ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    command = [
        sys.executable,
        "-m",
        AGENT_MODULE,
        "--health-check",
        "--workspace",
        str(workspace),
    ]
    if expected_policy_sha256:
        command.extend(["--expected-policy-sha256", expected_policy_sha256])
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            env=env,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, {"error": f"health check could not run: {exc}"}
    detail: dict[str, Any] = {
        "returncode": result.returncode,
        "stdout": (result.stdout or "").strip()[:2000],
        "stderr": (result.stderr or "").strip()[:2000],
    }
    return result.returncode == 0, detail


@dataclass(frozen=True)
class HealthSample:
    at_s: float
    sequence: int | None
    state: str | None
    healthy: bool
    heartbeat_age_s: float | None
    process_alive: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "at_s": round(self.at_s, 4),
            "sequence": self.sequence,
            "state": self.state,
            "healthy": self.healthy,
            "heartbeat_age_s": None
            if self.heartbeat_age_s is None
            else round(self.heartbeat_age_s, 4),
            "process_alive": self.process_alive,
        }


@dataclass(frozen=True)
class HealthResult:
    passed: bool
    checks: dict[str, bool]
    samples: tuple[HealthSample, ...]
    reason: str | None
    duration_ms: float
    health_check_detail: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "checks": self.checks,
            "reason": self.reason,
            "duration_ms": round(self.duration_ms, 3),
            "sample_count": len(self.samples),
            "samples": [item.to_dict() for item in self.samples],
            "health_check_detail": self.health_check_detail,
        }


def observe_health(
    *,
    heartbeat_file: str | Path,
    expected_run_id: str,
    expected_policy_sha256: str | None,
    identity: ProcessIdentity | None,
    identity_alive: Callable[[], bool],
    observation_seconds: float = 1.0,
    sample_interval_s: float = 0.05,
    stall_threshold_s: float = 1.0,
    min_sequence_advance: int = 2,
    baseline_sequence: int | None = None,
    health_check: Callable[[], tuple[bool, dict[str, Any]]] | None = None,
) -> HealthResult:
    """Watch the process for an observation window and judge every health signal.

    When supplied, ``baseline_sequence`` is the heartbeat sequence captured by
    the supervisor at process start. Measuring from that point avoids dropping
    progress that occurs before this observer's first poll.
    """
    started_at = time.perf_counter()
    samples: list[HealthSample] = []
    deadline = time.monotonic() + max(observation_seconds, 0.0)
    first: Heartbeat | None = None
    last: Heartbeat | None = None
    previous_sequence: int | None = None
    run_id_ok = True
    origin_ok = True
    policy_ok = True
    policy_present = True
    state_ok = True
    monotonic_ok = True
    not_stopped = True
    healthy_flags: list[bool] = []
    ages: list[float] = []

    while True:
        beat = read_heartbeat(heartbeat_file)
        age = heartbeat_age_seconds(heartbeat_file)
        alive = identity_alive()
        samples.append(
            HealthSample(
                at_s=time.perf_counter() - started_at,
                sequence=beat.sequence if beat else None,
                state=beat.state if beat else None,
                healthy=bool(beat.healthy) if beat else False,
                heartbeat_age_s=age,
                process_alive=alive,
            )
        )
        if beat is not None:
            if first is None:
                first = beat
            last = beat
            if beat.run_id != expected_run_id:
                run_id_ok = False
            # Origin: the sample must come from the process we are watching, and
            # the pid alone cannot prove that, so the kernel start time and the
            # boot id must match too.
            if identity is not None and (
                beat.pid != identity.pid
                or beat.start_ticks != identity.start_ticks
                or beat.boot_id != identity.boot_id
            ):
                origin_ok = False
            if expected_policy_sha256 is not None and beat.policy_sha256 != expected_policy_sha256:
                policy_ok = False
            if not beat.policy_present:
                policy_present = False
            if not beat.state_valid:
                state_ok = False
            if beat.state == "stopped":
                not_stopped = False
            # A poll may read the same current heartbeat more than once. That is
            # not a sequence regression; progress across the observation window
            # is checked separately by heartbeat_advancing below.
            if previous_sequence is not None and beat.sequence < previous_sequence:
                monotonic_ok = False
            previous_sequence = beat.sequence
            healthy_flags.append(beat.healthy)
        if age is not None:
            ages.append(age)
        if time.monotonic() >= deadline:
            break
        time.sleep(min(sample_interval_s, max(0.0, deadline - time.monotonic()) or 0.001))

    check_ok, check_detail = (True, {"skipped": "no health check supplied"})
    if health_check is not None:
        check_ok, check_detail = health_check()

    sequence_baseline = baseline_sequence if baseline_sequence is not None else (first.sequence if first else None)
    sequence_advance = (
        last.sequence - sequence_baseline
        if last is not None and sequence_baseline is not None
        else None
    )
    checks = {
        "heartbeat_present": first is not None,
        "process_identity_alive": bool(samples) and all(item.process_alive for item in samples),
        "run_id_consistent": run_id_ok and first is not None,
        "heartbeat_origin_verified": origin_ok and first is not None,
        "heartbeat_sequence_monotonic": monotonic_ok and first is not None,
        "heartbeat_state_running": not_stopped and first is not None,
        "policy_file_present": policy_present and first is not None,
        "heartbeat_fresh": bool(ages) and max(ages) <= stall_threshold_s,
        "heartbeat_advancing": sequence_advance is not None
        and sequence_advance >= min_sequence_advance,
        "policy_hash_intact": policy_ok and first is not None,
        "state_file_valid": state_ok and first is not None,
        "healthy_flag_set": bool(healthy_flags) and all(healthy_flags),
        "external_health_check": bool(check_ok),
        "observed_over_window": len(samples) >= 2
        and (samples[-1].at_s - samples[0].at_s) >= min(observation_seconds * 0.5, 0.05),
    }
    failures = [name for name, value in checks.items() if not value]
    return HealthResult(
        passed=not failures,
        checks=checks,
        samples=tuple(samples),
        reason=None if not failures else "failed checks: " + ", ".join(failures),
        duration_ms=(time.perf_counter() - started_at) * 1000.0,
        health_check_detail={
            **check_detail,
            "heartbeat_baseline_sequence": sequence_baseline,
            "heartbeat_last_sequence": last.sequence if last is not None else None,
            "heartbeat_sequence_advance": sequence_advance,
        },
    )


__all__ = [
    "Heartbeat",
    "HeartbeatError",
    "HealthResult",
    "HealthSample",
    "REQUIRED_HEARTBEAT_FIELDS",
    "heartbeat_age_seconds",
    "observe_health",
    "read_heartbeat",
    "run_external_health_check",
    "wait_for_heartbeat",
]
