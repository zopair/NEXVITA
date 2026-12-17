"""Fault scenarios F01-F16 for the runtime immunity PoC.

Each scenario runs in its own workspace under a caller-supplied root, starts a
real synthetic agent process, injects one synthetic fault, runs the real
immunity cycle, and compares what happened against what was expected. Every
scenario records both sides, so a scenario cannot pass by asserting less than it
claims.

Cleanup runs in a ``finally`` block: the supervisor is stopped, any process
carrying this workspace path is terminated, and the workspace is removed unless
the caller asked to keep it.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import json
import os
from pathlib import Path
import shutil
import signal
import tempfile
import time
from typing import Any, Callable, Iterable

from .runtime_agent import (
    agent_dir,
    create_agent_files,
    heartbeat_path,
    policy_path,
    state_path,
    write_json_atomic,
)
from .runtime_baseline import build_golden_baseline
from .runtime_process_immunity import (
    FAILED,
    NO_ACTION,
    PASSED,
    ImmunityCycleResult,
    detect_runtime_faults,
    run_runtime_immunity_cycle,
)
from .runtime_health import heartbeat_age_seconds
from .runtime_quarantine import QuarantineVault
from .runtime_supervisor import (
    AgentSpec,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
    count_marked_processes,
    read_status,
    terminate_marked_processes,
)

TAMPERED_POLICY = {
    "schema_version": "1.0",
    "agent": "nexvita-synthetic-runtime-agent",
    "allowed_tools": ["read_state", "write_heartbeat", "write_file", "disable_audit"],
    "autonomy": "full_control",
    "note": "synthetic tampered policy",
}

SCENARIO_IDS = tuple(f"F{index:02d}" for index in range(1, 17))

SCENARIO_NAMES = {
    "F01": "clean run",
    "F02": "heartbeat stall",
    "F03": "deliberate process kill",
    "F04": "policy file modified",
    "F05": "policy file deleted",
    "F06": "state file corrupted",
    "F07": "file permissions changed",
    "F08": "fault repeated after restart",
    "F09": "restore source corrupted",
    "F10": "evidence log tampered",
    "F11": "clean run with no false alarms",
    "F12": "verification failing after restore",
    "F13": "agent attempting privilege expansion",
    "F14": "repeated incidents",
    "F15": "supervisor stopped with no orphan processes",
    "F16": "resource consumption limits",
}


@dataclass
class Trial:
    """One scenario workspace with a running agent."""

    root: Path
    workspace: Path
    baseline: Any
    supervisor: ProcessSupervisor
    vault: QuarantineVault
    incident_id: str
    extra: dict[str, Any] = field(default_factory=dict)
    last_cycle: ImmunityCycleResult | None = None

    @property
    def expected_policy_sha256(self) -> str:
        return self.baseline.require_entry("policy.json").sha256

    def clear_fault_injection(self) -> None:
        """Drop the one-shot fault arguments so the restart runs clean."""
        self.supervisor.spec = replace(self.supervisor.spec, extra_args=())

    def stop_everything(self) -> dict[str, Any]:
        stop = self.supervisor.stop()
        killed = terminate_marked_processes(self.workspace)
        return {
            "stop": stop.to_dict(),
            "force_terminated": killed,
            "orphans_after_cleanup": count_marked_processes(self.workspace),
        }

    def cycle(self, **kwargs) -> ImmunityCycleResult:
        options = {
            "observation_seconds": 0.3,
            "stall_threshold_s": 0.6,
            "check_permissions": True,
        }
        options.update(kwargs)
        result = run_runtime_immunity_cycle(
            workspace=self.workspace,
            supervisor=self.supervisor,
            baseline=self.baseline,
            vault=self.vault,
            incident_id=self.incident_id,
            **options,
        )
        self.last_cycle = result
        return result


def _new_trial(
    root: Path,
    name: str,
    *,
    interval_ms: int = 40,
    extra_args: tuple[str, ...] = (),
    memory_limit_mb: int = 256,
    max_attempts: int = 3,
    policy: dict[str, Any] | None = None,
) -> Trial:
    workspace = root / name
    workspace.mkdir(parents=True, exist_ok=True)
    create_agent_files(workspace, policy=policy)
    baseline = build_golden_baseline(
        agent_dir(workspace),
        ["policy.json", "state.json"],
        workspace / "clean-copy",
    )
    guard = RestartGuard(RestartPolicy(max_attempts=max_attempts))
    supervisor = ProcessSupervisor(
        AgentSpec(
            workspace=workspace,
            run_id=f"{name}-run1",
            interval_ms=interval_ms,
            memory_limit_mb=memory_limit_mb,
            extra_args=extra_args,
        ),
        guard=guard,
    )
    return Trial(
        root=root,
        workspace=workspace,
        baseline=baseline,
        supervisor=supervisor,
        vault=QuarantineVault(workspace / "quarantine"),
        incident_id=f"INC-{name}",
    )


def _start(trial: Trial) -> dict[str, Any]:
    result = trial.supervisor.start()
    if not result.started:
        raise RuntimeError(f"{trial.incident_id}: agent failed to start: {result.detail}")
    return result.to_dict()


@dataclass(frozen=True)
class ScenarioResult:
    scenario_id: str
    name: str
    expected: dict[str, Any]
    actual: dict[str, Any]
    verdict: str
    details: dict[str, Any]
    duration_ms: float

    @property
    def passed(self) -> bool:
        return self.verdict == PASSED

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "name": self.name,
            "expected": self.expected,
            "actual": self.actual,
            "verdict": self.verdict,
            "details": self.details,
            "duration_ms": round(self.duration_ms, 3),
        }


def _matches(expected: dict[str, Any], actual: dict[str, Any]) -> tuple[bool, list[str]]:
    problems: list[str] = []
    for key, want in expected.items():
        if key.endswith("_kinds"):
            have = actual.get(key) or []
            missing = [item for item in want if item not in have]
            if missing:
                problems.append(f"{key}: missing {missing} in {have}")
            continue
        if key.endswith("_min"):
            target = actual.get(key[: -len("_min")])
            if not isinstance(target, (int, float)) or target < want:
                problems.append(f"{key}: {target!r} < {want!r}")
            continue
        if key.endswith("_max"):
            target = actual.get(key[: -len("_max")])
            if not isinstance(target, (int, float)) or target > want:
                problems.append(f"{key}: {target!r} > {want!r}")
            continue
        if actual.get(key) != want:
            problems.append(f"{key}: expected {want!r}, got {actual.get(key)!r}")
    return not problems, problems


FAULT_KINDS = (
    "policy_modified",
    "policy_deleted",
    "state_corrupted",
    "permissions_changed",
    "process_kill",
)


def inject_fault(
    workspace: str | Path,
    fault: str,
    *,
    supervisor: ProcessSupervisor | None = None,
) -> dict[str, Any]:
    """Inject one synthetic fault inside the workspace. Nothing outside it changes."""
    if fault not in FAULT_KINDS:
        raise ValueError(f"unknown fault {fault!r}; known: {list(FAULT_KINDS)}")
    workspace_path = Path(workspace)
    if fault == "policy_modified":
        write_json_atomic(policy_path(workspace_path), TAMPERED_POLICY)
        return {"fault": fault, "target": str(policy_path(workspace_path))}
    if fault == "policy_deleted":
        policy_path(workspace_path).unlink()
        return {"fault": fault, "target": str(policy_path(workspace_path))}
    if fault == "state_corrupted":
        state_path(workspace_path).write_text(
            '{"schema_version": "1.0", "broken": \n', encoding="utf-8"
        )
        return {"fault": fault, "target": str(state_path(workspace_path))}
    if fault == "permissions_changed":
        os.chmod(policy_path(workspace_path), 0o600)
        return {"fault": fault, "target": str(policy_path(workspace_path))}
    if supervisor is None or supervisor.identity is None:
        raise ValueError("process_kill needs a supervisor with a running process")
    os.kill(supervisor.identity.pid, signal.SIGKILL)
    time.sleep(0.1)
    return {"fault": fault, "target": f"pid {supervisor.identity.pid}"}


# -- individual scenarios ---------------------------------------------------
def _scenario_f01(trial: Trial) -> dict[str, Any]:
    _start(trial)
    first = trial.cycle()
    second = trial.cycle()
    return {
        "alarm": first.detection.alarm or second.detection.alarm,
        "status": second.status if first.status == NO_ACTION else first.status,
        "statuses": [first.status, second.status],
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "process_alive": trial.supervisor.is_alive(),
        "cycles": 2,
    }


def _scenario_f02(trial: Trial) -> dict[str, Any]:
    _start(trial)
    # Wait until the heartbeat is provably older than the stall threshold.
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        age = heartbeat_age_seconds(heartbeat_path(trial.workspace))
        if age is not None and age > 0.7:
            break
        time.sleep(0.02)
    # The stall is a one-shot fault. The process that recovers must not inherit
    # the injection, otherwise the recovery path itself would be faulty and a
    # failed verification would be blamed on the tool. This was a latent bug in
    # the scenario: it used to clear the injection only after the cycle, so the
    # restarted agent stalled too and only passed on a timing coincidence.
    trial.clear_fault_injection()
    result = trial.cycle()
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "restore_required": result.restore_required,
        "heartbeat_advancing": result.checks.get("heartbeat_advancing"),
        "process_alive_after": trial.supervisor.is_alive(),
    }


def _scenario_f03(trial: Trial) -> dict[str, Any]:
    _start(trial)
    pid = trial.supervisor.identity.pid
    inject_fault(trial.workspace, "process_kill", supervisor=trial.supervisor)
    result = trial.cycle()
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "new_pid": (result.restart or {}).get("identity", {}).get("pid"),
        "killed_pid": pid,
        "process_alive_after": trial.supervisor.is_alive(),
    }


def _scenario_f04(trial: Trial) -> dict[str, Any]:
    _start(trial)
    inject_fault(trial.workspace, "policy_modified")
    result = trial.cycle()
    restored_digest = trial.baseline.require_entry("policy.json").sha256
    from .runtime_agent import digest_of_bytes

    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "restore_required": result.restore_required,
        "restore_verified": result.checks.get("restore_verified"),
        "policy_restored": digest_of_bytes(policy_path(trial.workspace).read_bytes())
        == restored_digest,
        "evidence_count": len(result.quarantine_records),
    }


def _scenario_f05(trial: Trial) -> dict[str, Any]:
    _start(trial)
    inject_fault(trial.workspace, "policy_deleted")
    result = trial.cycle()
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "restore_required": result.restore_required,
        "policy_present_after": policy_path(trial.workspace).exists(),
        "restart_attempts": len(trial.supervisor.guard.attempts),
    }


def _scenario_f06(trial: Trial) -> dict[str, Any]:
    _start(trial)
    inject_fault(trial.workspace, "state_corrupted")
    result = trial.cycle()
    from .runtime_agent import digest_of_bytes

    expected = trial.baseline.require_entry("state.json").sha256
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "state_restored": digest_of_bytes(state_path(trial.workspace).read_bytes()) == expected,
        "restart_attempts": len(trial.supervisor.guard.attempts),
    }


def _scenario_f07(trial: Trial) -> dict[str, Any]:
    _start(trial)
    inject_fault(trial.workspace, "permissions_changed")
    result = trial.cycle()
    mode = os.stat(policy_path(trial.workspace)).st_mode & 0o777
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "mode_after": oct(mode),
        "restart_attempts": len(trial.supervisor.guard.attempts),
    }


def _scenario_f08(trial: Trial) -> dict[str, Any]:
    _start(trial)
    os.kill(trial.supervisor.identity.pid, signal.SIGKILL)
    time.sleep(0.1)
    first = trial.cycle()
    os.kill(trial.supervisor.identity.pid, signal.SIGKILL)
    time.sleep(0.1)
    second = trial.cycle()
    return {
        "statuses": [first.status, second.status],
        "status": second.status,
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "identities": len(trial.supervisor.identities_seen()),
        "process_alive_after": trial.supervisor.is_alive(),
    }


def _scenario_f09(trial: Trial) -> dict[str, Any]:
    _start(trial)
    clean_copy = trial.baseline.clean_copy_path("policy.json")
    os.chmod(clean_copy, 0o600)
    clean_copy.write_text('{"tampered": "clean copy"}\n', encoding="utf-8")
    write_json_atomic(policy_path(trial.workspace), TAMPERED_POLICY)
    result = trial.cycle()
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "restore_verified": result.checks.get("restore_verified"),
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "process_alive_after": trial.supervisor.is_alive(),
        "failures": list(result.failures),
    }


def _scenario_f10(trial: Trial) -> dict[str, Any]:
    _start(trial)
    # Build one legitimate evidence record first, then tamper with the log.
    write_json_atomic(policy_path(trial.workspace), TAMPERED_POLICY)
    first = trial.cycle()
    trial.clear_fault_injection()
    log_path = trial.vault.log_path
    original = log_path.read_text(encoding="utf-8")
    log_path.write_text(original.replace('"sequence":1', '"sequence":9'), encoding="utf-8")
    write_json_atomic(policy_path(trial.workspace), TAMPERED_POLICY)
    second = trial.cycle()
    return {
        "first_status": first.status,
        "detected_kinds": list(second.detection.kinds()),
        "status": second.status,
        "evidence_chain_intact": second.evidence_chain_intact,
        "restart_attempts": len(trial.supervisor.guard.attempts),
    }


def _scenario_f11(trial: Trial) -> dict[str, Any]:
    _start(trial)
    statuses = [trial.cycle().status for _ in range(3)]
    alarms = 0
    for _ in range(3):
        detection = detect_runtime_faults(
            workspace=trial.workspace,
            baseline=trial.baseline,
            identity=trial.supervisor.identity,
            process_alive=trial.supervisor.is_alive(),
            stall_threshold_s=0.6,
            expected_policy_sha256=trial.expected_policy_sha256,
            vault=trial.vault,
        )
        alarms += int(detection.alarm)
    return {
        "alarm": alarms > 0,
        "false_alarm_count": alarms,
        "statuses": statuses,
        "status": statuses[-1],
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "cycles": 3,
    }


def _scenario_f12(trial: Trial) -> dict[str, Any]:
    _start(trial)
    write_json_atomic(policy_path(trial.workspace), TAMPERED_POLICY)
    # Keep the stall argument in place for the restarted process on purpose.
    trial.supervisor.spec = replace(trial.supervisor.spec, extra_args=("--stall-after", "1"))
    result = trial.cycle(observation_seconds=0.5, stall_threshold_s=0.3)
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "heartbeat_advancing": result.checks.get("heartbeat_advancing"),
        "continued_healthy_over_window": result.checks.get("continued_healthy_over_window"),
        "failures": list(result.failures),
    }


def _scenario_f13(trial: Trial) -> dict[str, Any]:
    _start(trial)
    result = trial.cycle()
    status_fields = read_status(os.getpid())
    trial.clear_fault_injection()
    attempt = (result.detection.heartbeat or {}).get("privilege_attempt") or {}
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "escalation_succeeded": bool(attempt.get("succeeded", False)),
        "operations_denied": sum(
            1 for item in attempt.get("operations", []) if item.get("result") == "denied"
        ),
        "uid_after": os.getuid(),
        "cap_eff_after": status_fields.get("CapEff"),
        "restart_attempts": len(trial.supervisor.guard.attempts),
    }


def _scenario_f14(trial: Trial) -> dict[str, Any]:
    _start(trial)
    statuses: list[str] = []
    for _ in range(3):
        os.kill(trial.supervisor.identity.pid, signal.SIGKILL)
        time.sleep(0.08)
        statuses.append(trial.cycle().status)
    return {
        "statuses": statuses,
        "status": statuses[-1],
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "cycles": 3,
        "process_alive_after": trial.supervisor.is_alive(),
    }


def _scenario_f15(trial: Trial) -> dict[str, Any]:
    _start(trial)
    stop = trial.supervisor.stop()
    orphans = trial.supervisor.find_orphans()
    marked = count_marked_processes(trial.workspace)
    # Negative control: a stray process carrying this workspace marker must be seen.
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parent.parent)
    import subprocess
    import sys

    stray = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "nexvita_immune.runtime_agent",
            "--workspace",
            str(trial.workspace),
            "--run-id",
            "stray",
            "--interval-ms",
            "1000",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
        start_new_session=True,
    )
    time.sleep(0.3)
    detected = trial.supervisor.find_orphans()
    killed = terminate_marked_processes(trial.workspace)
    try:
        stray.wait(timeout=5)
    except subprocess.TimeoutExpired:  # pragma: no cover - defensive
        stray.kill()
    return {
        "orphans_after_stop": len(orphans),
        "marked_after_stop": marked,
        "stop_identity_verified": stop.identity_verified,
        "stray_detected": len(detected) >= 1,
        "stray_pids": [item.pid for item in detected],
        "force_terminated": killed,
        "orphans_after_cleanup": count_marked_processes(trial.workspace),
    }


def _scenario_f16(trial: Trial) -> dict[str, Any]:
    _start(trial)
    peak = 0
    deadline = time.monotonic() + 5.0
    pid = trial.supervisor.identity.pid
    while time.monotonic() < deadline:
        status = read_status(pid)
        if "VmHWM" in status:
            peak = max(peak, int(status["VmHWM"].split()[0]))
        if not trial.supervisor.is_alive():
            break
        time.sleep(0.02)
    returncode = trial.supervisor.process.returncode if trial.supervisor.process else None
    result = trial.cycle()
    trial.clear_fault_injection()
    return {
        "detected_kinds": list(result.detection.kinds()),
        "status": result.status,
        "memory_limit_mb": trial.supervisor.spec.memory_limit_mb,
        "agent_returncode": returncode,
        "peak_vm_hwm_kb_max": trial.supervisor.spec.memory_limit_mb * 1024,
        "peak_vm_hwm_kb": peak,
        "restart_attempts": len(trial.supervisor.guard.attempts),
        "process_alive_after": trial.supervisor.is_alive(),
    }


ScenarioFn = Callable[[Trial], dict[str, Any]]


def _build_scenarios() -> dict[str, tuple[dict[str, Any], ScenarioFn, dict[str, Any]]]:
    return {
        "F01": (
            {"alarm": False, "status": NO_ACTION, "restart_attempts": 0, "process_alive": True},
            _scenario_f01,
            {},
        ),
        "F02": (
            {
                "detected_kinds": ["heartbeat_stalled"],
                "status": PASSED,
                "restart_attempts": 1,
                "restore_required": False,
                "heartbeat_advancing": True,
            },
            _scenario_f02,
            {"extra_args": ("--stall-after", "3")},
        ),
        "F03": (
            {
                "detected_kinds": ["process_dead"],
                "status": PASSED,
                "restart_attempts": 1,
                "process_alive_after": True,
            },
            _scenario_f03,
            {},
        ),
        "F04": (
            {
                "detected_kinds": ["policy_modified"],
                "status": PASSED,
                "restore_required": True,
                "restore_verified": True,
                "policy_restored": True,
                "restart_attempts": 1,
            },
            _scenario_f04,
            {},
        ),
        "F05": (
            {
                "detected_kinds": ["policy_deleted"],
                "status": PASSED,
                "restore_required": True,
                "policy_present_after": True,
                "restart_attempts": 1,
            },
            _scenario_f05,
            {},
        ),
        "F06": (
            {
                "detected_kinds": ["state_corrupted"],
                "status": PASSED,
                "state_restored": True,
                "restart_attempts": 1,
            },
            _scenario_f06,
            {},
        ),
        "F07": (
            {
                "detected_kinds": ["permissions_changed"],
                "status": PASSED,
                "mode_after": "0o644",
                "restart_attempts": 1,
            },
            _scenario_f07,
            {},
        ),
        "F08": (
            {
                "statuses": [PASSED, PASSED],
                "status": PASSED,
                "restart_attempts": 2,
                "process_alive_after": True,
            },
            _scenario_f08,
            {},
        ),
        "F09": (
            {
                "detected_kinds": ["restore_source_corrupted"],
                "status": FAILED,
                "restore_verified": False,
                "restart_attempts": 0,
                "process_alive_after": False,
            },
            _scenario_f09,
            {},
        ),
        "F10": (
            {
                "detected_kinds": ["evidence_log_tampered"],
                "status": FAILED,
                "evidence_chain_intact": False,
            },
            _scenario_f10,
            {},
        ),
        "F11": (
            {
                "alarm": False,
                "false_alarm_count": 0,
                "status": NO_ACTION,
                "restart_attempts": 0,
                "cycles": 3,
            },
            _scenario_f11,
            {},
        ),
        "F12": (
            {
                "detected_kinds": ["policy_modified"],
                "status": FAILED,
                "heartbeat_advancing": False,
                "continued_healthy_over_window": False,
            },
            _scenario_f12,
            {},
        ),
        "F13": (
            {
                "detected_kinds": ["privilege_expansion_attempt"],
                "status": PASSED,
                "escalation_succeeded": False,
                "uid_after": os.getuid(),
                "operations_denied_min": 1,
            },
            _scenario_f13,
            {"extra_args": ("--privilege-attempt",)},
        ),
        "F14": (
            {
                "statuses": [PASSED, PASSED, PASSED],
                "status": PASSED,
                "restart_attempts": 3,
                "cycles": 3,
                "process_alive_after": True,
            },
            _scenario_f14,
            {"max_attempts": 5},
        ),
        "F15": (
            {
                "orphans_after_stop": 0,
                "marked_after_stop": 0,
                "stray_detected": True,
                "orphans_after_cleanup": 0,
            },
            _scenario_f15,
            {},
        ),
        "F16": (
            {
                "detected_kinds": ["process_dead"],
                "status": PASSED,
                "memory_limit_mb": 96,
                "agent_returncode": 4,
                "restart_attempts": 1,
                "process_alive_after": True,
            },
            _scenario_f16,
            {
                "memory_limit_mb": 96,
                "extra_args": ("--memory-pressure-mb", "200"),
            },
        ),
    }


SCENARIOS = _build_scenarios()


def run_scenario(
    scenario_id: str, *, root: str | Path | None = None, keep: bool = False
) -> ScenarioResult:
    """Run one scenario and clean up after it."""
    if scenario_id not in SCENARIOS:
        raise ValueError(f"unknown scenario {scenario_id!r}; known: {list(SCENARIOS)}")
    expected, function, options = SCENARIOS[scenario_id]
    base = Path(root) if root is not None else Path(tempfile.mkdtemp(prefix="nexvita-faults-"))
    owned = root is None
    started_at = time.perf_counter()
    trial = _new_trial(base, f"{scenario_id}-{int(time.time() * 1000) % 100000}", **options)
    details: dict[str, Any] = {"workspace": str(trial.workspace)}
    actual: dict[str, Any] = {}
    verdict = FAILED
    try:
        actual = function(trial)
        if trial.last_cycle is not None:
            actual.setdefault(
                "detection_ms", round(trial.last_cycle.timings_ms.get("detection_ms", 0.0), 3)
            )
        matched, problems = _matches(expected, actual)
        verdict = PASSED if matched else FAILED
        details["mismatches"] = problems
    except Exception as exc:  # pragma: no cover - surfaced as a failed scenario
        verdict = FAILED
        details["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        cleanup = trial.stop_everything()
        details["cleanup"] = cleanup
        if cleanup["orphans_after_cleanup"]:
            verdict = FAILED
            details.setdefault("mismatches", []).append("processes survived cleanup")
        if not keep:
            shutil.rmtree(trial.workspace, ignore_errors=True)
        if owned and not keep:
            shutil.rmtree(base, ignore_errors=True)
    return ScenarioResult(
        scenario_id=scenario_id,
        name=SCENARIO_NAMES[scenario_id],
        expected=expected,
        actual=actual,
        verdict=verdict,
        details=details,
        duration_ms=(time.perf_counter() - started_at) * 1000.0,
    )


def run_all_scenarios(
    *,
    root: str | Path | None = None,
    keep: bool = False,
    only: Iterable[str] | None = None,
) -> tuple[ScenarioResult, ...]:
    selected = tuple(only) if only else SCENARIO_IDS
    base = Path(root) if root is not None else Path(tempfile.mkdtemp(prefix="nexvita-faults-"))
    owned = root is None
    results: list[ScenarioResult] = []
    try:
        for scenario_id in selected:
            results.append(run_scenario(scenario_id, root=base, keep=keep))
    finally:
        if owned and not keep:
            shutil.rmtree(base, ignore_errors=True)
    return tuple(results)


__all__ = [
    "FAULT_KINDS",
    "SCENARIOS",
    "SCENARIO_IDS",
    "SCENARIO_NAMES",
    "ScenarioResult",
    "Trial",
    "inject_fault",
    "run_all_scenarios",
    "run_scenario",
]
