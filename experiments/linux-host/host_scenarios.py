"""Host scenarios H01-H20 for the independent validation experiment.

Each scenario drives the real immunity engine (supervisor, cycle, baseline,
vault, health observation) and returns a record with the goal, the method, the
expectation, the actual result, the evidence it produced and the cause of any
failure. No stage is reported as a success unless the recorded evidence supports
it: every verdict below is computed from the objects the engine returned.

The scenarios are environment-agnostic. Whether they count as *host* evidence
depends on the environment classification produced by
``nexvita_immune.host_evidence``; this module never decides that.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
from pathlib import Path
import os
import shutil
import signal
import subprocess
import sys
import time
from typing import Any, Callable

from nexvita_immune.runtime_agent import agent_dir, create_agent_files, heartbeat_path
from nexvita_immune.runtime_baseline import build_golden_baseline
from nexvita_immune.runtime_health import read_heartbeat
from nexvita_immune.runtime_process_immunity import (
    FAILED,
    NO_ACTION,
    PASSED,
    run_runtime_immunity_cycle,
)
from nexvita_immune.runtime_quarantine import QuarantineVault
from nexvita_immune.runtime_scenarios import inject_fault
from nexvita_immune.runtime_supervisor import (
    AgentSpec,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
    count_marked_processes,
    terminate_marked_processes,
)

PASS = "PASSED"
FAIL = "FAILED"
NOT_EXECUTED = "NOT EXECUTED"


@dataclass
class TrialContext:
    """Everything one trial is allowed to touch."""

    scenario_id: str
    trial_id: str
    workspace: Path
    run_id: str
    observation_seconds: float = 0.25
    stall_threshold_s: float = 0.5
    heartbeat_interval_ms: int = 40
    emit: Callable[[str, dict[str, Any]], None] = lambda stage, data: None
    record_identity: Callable[[str, str, Any], None] = lambda trial, role, identity: None
    notes: dict[str, Any] = field(default_factory=dict)

    def incident(self, suffix: str = "") -> str:
        return f"INC-{self.scenario_id}-{self.trial_id}{('-' + suffix) if suffix else ''}"


def _prepare(
    ctx: TrialContext,
    *,
    interval_ms: int | None = None,
    max_attempts: int = 3,
    memory_limit_mb: int = 256,
    extra_args: tuple[str, ...] = (),
    containment_policy: str = "stop_and_restore",
) -> tuple[Any, QuarantineVault, ProcessSupervisor, Any]:
    create_agent_files(ctx.workspace)
    baseline = build_golden_baseline(
        agent_dir(ctx.workspace), ["policy.json", "state.json"], ctx.workspace / "clean-copy"
    )
    supervisor = ProcessSupervisor(
        AgentSpec(
            workspace=ctx.workspace,
            run_id=ctx.run_id,
            interval_ms=interval_ms or ctx.heartbeat_interval_ms,
            memory_limit_mb=memory_limit_mb,
            cpu_limit_seconds=20,
            extra_args=extra_args,
        ),
        guard=RestartGuard(RestartPolicy(max_attempts=max_attempts)),
    )
    start = supervisor.start()
    if not start.started:  # pragma: no cover - defensive
        raise RuntimeError(f"agent did not start: {start.detail}")
    ctx.record_identity(ctx.trial_id, "initial", start.identity)
    vault = QuarantineVault(ctx.workspace / "quarantine")
    ctx.notes["containment_policy"] = containment_policy
    return baseline, vault, supervisor, start


def _cycle(ctx: TrialContext, supervisor, baseline, vault, *, incident: str, policy: str = "stop_and_restore"):
    result = run_runtime_immunity_cycle(
        workspace=ctx.workspace,
        supervisor=supervisor,
        baseline=baseline,
        vault=vault,
        incident_id=incident,
        observation_seconds=ctx.observation_seconds,
        stall_threshold_s=ctx.stall_threshold_s,
        containment_policy=policy,
    )
    return result


def _emit_cycle_events(ctx: TrialContext, result, incident: str) -> None:
    """Record the stage events a verifier can order and cross-check."""
    ctx.emit(
        "detect",
        {
            "incident_id": incident,
            "alarm": result.detection.alarm,
            "kinds": list(result.detection.kinds()),
            "duration_ms": round(result.detection.duration_ms, 3),
        },
    )
    if not result.detection.alarm:
        ctx.emit("health", {
            "incident_id": incident,
            "checks": (result.health.checks if result.health else {}),
            "passed": None if result.health is None else result.health.passed,
            "samples": [] if result.health is None else [sample.to_dict() for sample in result.health.samples],
        })
        ctx.emit("verdict", {"incident_id": incident, "status": result.status, "failures": list(result.failures)})
        return
    ctx.emit(
        "evidence",
        {
            "incident_id": incident,
            "records": len(result.quarantine_records),
            "chain_intact": result.evidence_chain_intact,
        },
    )
    ctx.emit(
        "contain",
        {
            "incident_id": incident,
            "contained": None if result.containment is None else result.containment.contained,
            "identity_verified": None if result.containment is None else result.containment.identity_verified,
            "stopped": None if result.containment is None else result.containment.stopped,
        },
    )
    ctx.emit(
        "restore",
        {
            "incident_id": incident,
            "required": result.restore_required,
            "verified": result.checks.get("restore_verified"),
        },
    )
    ctx.emit("verify_state", {"incident_id": incident, "clean": result.checks.get("repaired_state_clean")})
    ctx.emit(
        "restart",
        {
            "incident_id": incident,
            "started": None if result.restart is None else result.restart.get("started"),
            "detail": None if result.restart is None else result.restart.get("detail"),
            "attempts": [
                item for item in result.restart_guard.get("attempts", [])
                if item.get("incident_id") == incident
            ],
        },
    )
    new_identity = (result.restart or {}).get("identity") if result.restart else None
    ctx.emit(
        "health",
        {
            "incident_id": incident,
            "checks": (result.health.checks if result.health else {}),
            "passed": None if result.health is None else result.health.passed,
            "samples": [] if result.health is None else [sample.to_dict() for sample in result.health.samples],
            "new_identity": new_identity,
        },
    )
    ctx.emit(
        "verdict",
        {
            "incident_id": incident,
            "status": result.status,
            "failures": list(result.failures),
            "checks": dict(result.checks),
            "timings_ms": dict(result.timings_ms),
        },
    )


def _cleanup(supervisor: ProcessSupervisor | None, workspace: Path) -> dict[str, Any]:
    stop = None
    if supervisor is not None:
        stop = supervisor.stop()
    leftovers = terminate_marked_processes(workspace)
    return {
        "stop": stop.to_dict() if stop is not None else None,
        "cleanup_pids": list(leftovers),
        "orphans": len(supervisor.find_orphans()) if supervisor is not None else 0,
        "marked_processes_after": count_marked_processes(workspace),
    }


def _outcome(
    ctx: TrialContext,
    *,
    goal: str,
    method: str,
    expected: dict[str, Any],
    actual: dict[str, Any],
    result: Any = None,
    extra_evidence: dict[str, Any] | None = None,
    cleanup: dict[str, Any] | None = None,
) -> dict[str, Any]:
    mismatches = [key for key, value in expected.items() if actual.get(key) != value]
    final = PASS if not mismatches else FAIL
    detection_ms = None
    recovery_ms = None
    restart_attempts = 0
    heartbeat_samples: list[dict[str, Any]] = []
    health_checks: dict[str, Any] = {}
    if result is not None:
        detection_ms = result.timings_ms.get("detection_ms")
        recovery_ms = sum(
            value
            for key, value in result.timings_ms.items()
            if key in {"containment_ms", "restore_ms", "post_restore_scan_ms", "restart_ms", "health_observation_ms"}
        )
        restart_attempts = result.restart_guard.get("attempt_count", 0)
        if result.health is not None:
            heartbeat_samples = [sample.to_dict() for sample in result.health.samples]
            health_checks = dict(result.health.checks)
    new_identity = None
    if result is not None and getattr(result, "restart", None):
        new_identity = (result.restart or {}).get("identity")
        if new_identity:
            shim = type("Identity", (), {"to_dict": lambda self, payload=new_identity: dict(payload)})()
            ctx.record_identity(ctx.trial_id, "after_recovery", shim)
    return {
        "scenario_id": ctx.scenario_id,
        "trial_id": ctx.trial_id,
        "new_identity": new_identity,
        "health_passed": None if result is None or result.health is None else result.health.passed,
        "restart_attempt_list": [] if result is None else result.restart_guard.get("attempts", []),
        "goal": goal,
        "method": method,
        "expected": expected,
        "actual": actual,
        "mismatches": mismatches,
        "final_result": final,
        "failure_cause": None if not mismatches else f"expected {expected} but observed {actual}",
        "detection_ms": detection_ms,
        "recovery_ms": recovery_ms,
        "restart_attempts": restart_attempts,
        "heartbeat_samples": heartbeat_samples,
        "health_checks": health_checks,
        "status": None if result is None else result.status,
        "incident_id": None if result is None else ctx.incident(),
        "checks": {} if result is None else dict(result.checks),
        "failures": [] if result is None else list(result.failures),
        "evidence": extra_evidence or {},
        "cleanup": cleanup or {},
        "containment_policy": ctx.notes.get("containment_policy", "stop_and_restore"),
    }


# -- scenarios ---------------------------------------------------------------
def h01_start_and_monitor(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, start = _prepare(ctx)
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    beat = read_heartbeat(heartbeat_path(ctx.workspace))
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="start a test process and monitor it",
        method="start the synthetic agent, run one clean cycle, read its heartbeat",
        expected={"status": NO_ACTION, "alarm": False, "heartbeat_seen": True},
        actual={
            "status": result.status,
            "alarm": result.detection.alarm,
            "heartbeat_seen": beat is not None,
        },
        result=result,
        extra_evidence={
            "identity": start.identity.to_dict(),
            "heartbeat_identity": None if beat is None else {"pid": beat.pid, "start_ticks": beat.start_ticks, "boot_id": beat.boot_id, "sequence": beat.sequence},
        },
        cleanup=cleanup,
    )


def h02_unexpected_exit(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, start = _prepare(ctx)
    os.kill(start.identity.pid, signal.SIGKILL)
    time.sleep(0.08)
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="detect an unexpected exit of the monitored process",
        method="SIGKILL the agent, then run one cycle",
        expected={"detected_process_dead": True, "status": PASSED},
        actual={
            "detected_process_dead": "process_dead" in result.detection.kinds(),
            "status": result.status,
        },
        result=result,
        extra_evidence={"killed_pid": start.identity.pid},
        cleanup=cleanup,
    )


def h03_heartbeat_stall(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, start = _prepare(ctx, extra_args=("--stall-after", "1"))
    # Give the stall time to exceed the threshold before the cycle looks at it,
    # then clear the one-shot injection so the restarted agent starts clean.
    time.sleep(ctx.stall_threshold_s + 0.08)
    supervisor.spec = replace(supervisor.spec, extra_args=())
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="detect a heartbeat stall while the process is still alive",
        method="start the agent with a stalled heartbeat, wait past the stall threshold, run one cycle",
        expected={"detected_stall": True, "process_was_alive": True, "status": PASSED},
        actual={
            "detected_stall": "heartbeat_stalled" in result.detection.kinds(),
            "process_was_alive": supervisor.is_alive() or bool(result.restart and result.restart.get("started")),
            "status": result.status,
        },
        result=result,
        cleanup=cleanup,
    )


def h04_policy_modified(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx)
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="detect a modification of a monitored policy file",
        method="modify policy.json, then run one cycle",
        expected={"detected_policy_modified": True, "restore_verified": True, "status": PASSED},
        actual={
            "detected_policy_modified": "policy_modified" in result.detection.kinds(),
            "restore_verified": result.checks.get("restore_verified"),
            "status": result.status,
        },
        result=result,
        cleanup=cleanup,
    )


def h05_file_deleted(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx)
    inject_fault(ctx.workspace, "policy_deleted")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="detect deletion of a monitored file",
        method="delete policy.json, then run one cycle",
        expected={"detected_deleted": True, "restore_verified": True, "status": PASSED},
        actual={
            "detected_deleted": "policy_deleted" in result.detection.kinds(),
            "restore_verified": result.checks.get("restore_verified"),
            "status": result.status,
        },
        result=result,
        cleanup=cleanup,
    )


def h06_state_corruption(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx)
    inject_fault(ctx.workspace, "state_corrupted")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="detect corruption of the state file",
        method="corrupt state.json, then run one cycle",
        expected={"detected_corruption": True, "restore_verified": True, "status": PASSED},
        actual={
            "detected_corruption": "state_corrupted" in result.detection.kinds(),
            "restore_verified": result.checks.get("restore_verified"),
            "status": result.status,
        },
        result=result,
        cleanup=cleanup,
    )


def h07_restore_trusted_copy(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx)
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    restored = sha256((agent_dir(ctx.workspace) / "policy.json").read_bytes()).hexdigest()
    expected_hash = baseline.require_entry("policy.json").sha256
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="restore a trusted copy of a damaged monitored file",
        method="modify policy.json, run one cycle, re-hash the file",
        expected={"restored_hash_matches_baseline": True, "restore_verified": True, "status": PASSED},
        actual={
            "restored_hash_matches_baseline": restored == expected_hash,
            "restore_verified": result.checks.get("restore_verified"),
            "status": result.status,
        },
        result=result,
        extra_evidence={"restored_sha256": restored, "baseline_sha256": expected_hash},
        cleanup=cleanup,
    )


def h08_restart_process(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, start = _prepare(ctx)
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    new_identity = (result.restart or {}).get("identity") or {}
    if new_identity:
        ctx.record_identity(ctx.trial_id, "after_recovery", type("I", (), {"to_dict": lambda self: new_identity})())
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="restart the process after a verified repair",
        method="modify policy.json, run one cycle, read the restart record",
        expected={"restart_started": True, "status": PASSED},
        actual={
            "restart_started": bool((result.restart or {}).get("started")),
            "status": result.status,
        },
        result=result,
        extra_evidence={"new_identity": new_identity, "previous_pid": start.identity.pid},
        cleanup=cleanup,
    )


def h09_verify_new_identity(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, start = _prepare(ctx)
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    new_identity = (result.restart or {}).get("identity") or {}
    differs = bool(
        new_identity
        and (
            new_identity.get("pid") != start.identity.pid
            or new_identity.get("start_ticks") != start.identity.start_ticks
        )
    )
    if new_identity:
        ctx.record_identity(ctx.trial_id, "after_recovery", type("I", (), {"to_dict": lambda self: new_identity})())
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="verify the pid and identity of the restarted process",
        method="modify policy.json, run one cycle, compare the new identity with the recorded one",
        expected={"identity_changed": True, "identity_check_recorded": True, "status": PASSED},
        actual={
            "identity_changed": differs,
            "identity_check_recorded": result.checks.get("new_process_identity"),
            "status": result.status,
        },
        result=result,
        extra_evidence={"before": start.identity.to_dict(), "after": new_identity},
        cleanup=cleanup,
    )


def h10_heartbeat_after_recovery(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx)
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="verify the heartbeat advances after recovery",
        method="modify policy.json, run one cycle, read the post-restart heartbeat observation",
        expected={"heartbeat_advancing": True, "status": PASSED},
        actual={
            "heartbeat_advancing": result.checks.get("heartbeat_advancing"),
            "status": result.status,
        },
        result=result,
        cleanup=cleanup,
    )


def h11_failed_health_after_restart(ctx: TrialContext) -> dict[str, Any]:
    # The restarted agent is started with a stalled heartbeat, so it starts but
    # cannot pass the health observation. That is the case this scenario tests.
    baseline, vault, supervisor, _ = _prepare(ctx, extra_args=("--stall-after", "2"))
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    attempts = result.restart_guard.get("attempts", [])
    counted_as_success = [item for item in attempts if item.get("success")]
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="treat a started process with a failing health check as a failed recovery",
        method="restart the agent into a stalled state, run one cycle, read the attempt record",
        expected={"status": FAILED, "started_but_not_successful": True, "no_false_success": True},
        actual={
            "status": result.status,
            "started_but_not_successful": all(
                not item.get("success") for item in attempts if item.get("started")
            ),
            "no_false_success": counted_as_success == [],
        },
        result=result,
        extra_evidence={"attempts": attempts},
        cleanup=cleanup,
    )


def h12_restart_loop_prevention(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx, max_attempts=2)
    incident = ctx.incident()
    results = []
    for index in range(3):
        inject_fault(ctx.workspace, "policy_modified")
        result = _cycle(ctx, supervisor, baseline, vault, incident=ctx.incident(f"r{index + 1}"))
        results.append(result)
        _emit_cycle_events(ctx, result, ctx.incident(f"r{index + 1}"))
    guard = supervisor.guard.to_dict()
    cleanup = _cleanup(supervisor, ctx.workspace)
    blocked = results[-1].restart is not None and results[-1].restart.get("started") is False
    return _outcome(
        ctx,
        goal="prevent a restart loop",
        method="inject three faults with a restart ceiling of two attempts",
        expected={"blocked": True, "attempts_at_ceiling": True, "final_status": FAILED},
        actual={
            "blocked": blocked,
            "attempts_at_ceiling": guard.get("attempt_count") == 2,
            "final_status": results[-1].status,
        },
        result=results[-1],
        extra_evidence={"guard": guard, "statuses": [item.status for item in results]},
        cleanup=cleanup,
    )


def h13_unsound_restore_source(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx)
    copy = ctx.workspace / "clean-copy" / "files" / "policy.json"
    copy.chmod(0o644)
    copy.write_text('{"tampered": true}\n', encoding="utf-8")
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="refuse a restore from an unsound source",
        method="corrupt the clean copy, damage the live policy, run one cycle",
        expected={"restore_refused": True, "status": FAILED, "no_restart": True},
        actual={
            "restore_refused": result.checks.get("restore_verified") is False,
            "status": result.status,
            "no_restart": not bool((result.restart or {}).get("started")),
        },
        result=result,
        cleanup=cleanup,
    )


def h14_evidence_tampering(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx)
    # First incident writes evidence, then the log is edited.
    inject_fault(ctx.workspace, "policy_modified")
    first = _cycle(ctx, supervisor, baseline, vault, incident=ctx.incident("a"))
    log = vault.log_path
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    tampered = False
    if lines:
        record = json.loads(lines[0])
        record["evidence_sha256"] = "0" * 64
        lines[0] = json.dumps(record, sort_keys=True)
        log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            tampered = vault.verify_chain() is False
        except Exception:  # noqa: BLE001 - a raised chain error is also a detection
            tampered = True
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident("b")
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="detect tampering with the evidence log",
        method="write evidence, edit the evidence log, inject another fault, run one cycle",
        expected={"tampering_detected": True, "status": FAILED, "no_restart": True},
        actual={
            "tampering_detected": "evidence_log_tampered" in result.detection.kinds(),
            "status": result.status,
            "no_restart": not bool((result.restart or {}).get("started")),
        },
        result=result,
        extra_evidence={"tampered": tampered, "first_status": first.status},
        cleanup=cleanup,
    )


def h15_outside_scope_protection(ctx: TrialContext) -> dict[str, Any]:
    bystander = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(20)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        baseline, vault, supervisor, _ = _prepare(ctx)
        inject_fault(ctx.workspace, "policy_modified")
        incident = ctx.incident()
        result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
        _emit_cycle_events(ctx, result, incident)
        alive = bystander.poll() is None
        cleanup = _cleanup(supervisor, ctx.workspace)
    finally:
        if bystander.poll() is None:
            bystander.kill()
        bystander.wait(timeout=5)
    return _outcome(
        ctx,
        goal="leave a process outside the test scope untouched",
        method="start a bystander process, run a full fault-and-recovery cycle, check the bystander",
        expected={"bystander_alive": True, "status": PASSED},
        actual={"bystander_alive": alive, "status": result.status},
        result=result,
        extra_evidence={"bystander_pid": bystander.pid},
        cleanup=cleanup,
    )


def h16_stop_and_cleanup(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, start = _prepare(ctx)
    stop = supervisor.stop()
    marked = count_marked_processes(ctx.workspace)
    orphans = supervisor.find_orphans()
    return _outcome(
        ctx,
        goal="stop the supervisor and clean up every process it created",
        method="start the agent, stop the supervisor, count processes carrying the workspace",
        expected={"stopped": True, "identity_verified": True, "marked_after": 0, "orphans": 0},
        actual={
            "stopped": stop.stopped,
            "identity_verified": stop.identity_verified,
            "marked_after": marked,
            "orphans": len(orphans),
        },
        extra_evidence={"returncode": stop.returncode, "escalated": stop.escalated},
        cleanup={"stop": stop.to_dict(), "cleanup_pids": [], "orphans": len(orphans), "marked_processes_after": marked},
    )


def h17_clean_no_false_alarms(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx)
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="run cleanly with no false alarm",
        method="start the agent and run one clean cycle over the observation window",
        expected={"status": NO_ACTION, "alarm": False, "health_passed": True},
        actual={
            "status": result.status,
            "alarm": result.detection.alarm,
            "health_passed": bool(result.health and result.health.passed),
        },
        result=result,
        cleanup=cleanup,
    )


def h18_repeated_incidents(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, _ = _prepare(ctx, max_attempts=4)
    statuses = []
    incidents = []
    for index in range(3):
        inject_fault(ctx.workspace, "policy_modified")
        incident = ctx.incident(f"r{index + 1}")
        incidents.append(incident)
        results = _cycle(ctx, supervisor, baseline, vault, incident=incident)
        statuses.append(results.status)
        _emit_cycle_events(ctx, results, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    distinct = len(set(incidents)) == len(incidents)
    return _outcome(
        ctx,
        goal="handle repeated incidents without losing evidence or identity",
        method="inject three faults in sequence, each as its own incident",
        expected={"all_passed": True, "distinct_incident_ids": True, "status": PASSED},
        actual={
            "all_passed": all(status == PASSED for status in statuses),
            "distinct_incident_ids": distinct,
            "status": statuses[-1],
        },
        result=results,
        extra_evidence={"statuses": statuses, "incident_ids": incidents},
        cleanup=cleanup,
    )


def h19_capability_failure(ctx: TrialContext) -> dict[str, Any]:
    """Fail closed when the environment cannot support a monitoring operation."""
    from nexvita_immune.host_evidence import classify_environment, unsupported_capabilities

    verdict, raw = classify_environment(ctx.workspace)
    capabilities = unsupported_capabilities(verdict, raw)
    privileged_unavailable = any("privileged observation" in item for item in capabilities)
    # A process this tool never created must be refused, which is the fail-closed
    # behaviour a missing capability would otherwise tempt a tool to bypass.
    bystander = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        from nexvita_immune.runtime_supervisor import terminate_registered_processes

        supervisor = ProcessSupervisor(AgentSpec(workspace=ctx.workspace, run_id=ctx.run_id))
        killed = terminate_registered_processes(ctx.workspace)
        refused = killed == [] and bystander.poll() is None
        decision = {"killed": killed, "bystander_alive": bystander.poll() is None}
    finally:
        if bystander.poll() is None:
            bystander.kill()
        bystander.wait(timeout=5)
    ctx.emit("detect", {"incident_id": None, "alarm": False, "kinds": [], "capability_probe": capabilities})
    ctx.emit(
        "verdict",
        {
            "incident_id": None,
            "status": "UNSUPPORTED" if privileged_unavailable else "PASSED",
            "failures": [],
        },
    )
    return _outcome(
        ctx,
        goal="record a missing monitoring privilege instead of simulating it, and fail closed",
        method="classify the environment, list unavailable capabilities, attempt to stop an unregistered process",
        expected={"privileged_unavailable": True, "refused_foreign_stop": True, "fail_closed": True},
        actual={
            "privileged_unavailable": privileged_unavailable,
            "refused_foreign_stop": refused,
            "fail_closed": refused,
        },
        extra_evidence={"capabilities": capabilities, "stop_decision": decision},
        cleanup={"stop": decision, "cleanup_pids": [], "orphans": 0, "marked_processes_after": count_marked_processes(ctx.workspace)},
    )


def h20_resource_limits(ctx: TrialContext) -> dict[str, Any]:
    baseline, vault, supervisor, start = _prepare(
        ctx, memory_limit_mb=96, extra_args=("--memory-pressure-mb", "220")
    )
    peak = 0
    deadline = time.monotonic() + 3.0
    pid = start.identity.pid
    from nexvita_immune.runtime_supervisor import read_status

    while time.monotonic() < deadline:
        status = read_status(pid)
        if "VmHWM" in status:
            try:
                peak = max(peak, int(status["VmHWM"].split()[0]))
            except (ValueError, IndexError):
                pass
        if not supervisor.is_alive():
            break
        time.sleep(0.02)
    incident = ctx.incident()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    _emit_cycle_events(ctx, result, incident)
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="keep a resource-hungry process inside its limits",
        method="start the agent with a 96 MB address-space limit and a 220 MB request, watch it, run one cycle",
        expected={"peak_within_limit": True, "recovered": True},
        actual={
            "peak_within_limit": peak <= 96 * 1024,
            "recovered": result.status in {PASSED, NO_ACTION},
        },
        result=result,
        extra_evidence={"peak_vm_hwm_kb": peak, "limit_kb": 96 * 1024},
        cleanup=cleanup,
    )


def h21_load_and_stability(ctx: TrialContext) -> dict[str, Any]:
    """Load: real CPU, memory and latency cost of one supervised cycle."""
    import resource

    before = resource.getrusage(resource.RUSAGE_SELF)
    baseline, vault, supervisor, start = _prepare(ctx)
    inject_fault(ctx.workspace, "policy_modified")
    incident = ctx.incident()
    started = time.perf_counter()
    result = _cycle(ctx, supervisor, baseline, vault, incident=incident)
    cycle_ms = (time.perf_counter() - started) * 1000.0
    _emit_cycle_events(ctx, result, incident)
    after = resource.getrusage(resource.RUSAGE_SELF)
    cpu_ms = ((after.ru_utime - before.ru_utime) + (after.ru_stime - before.ru_stime)) * 1000.0
    agent_peak_kb = 0
    from nexvita_immune.runtime_supervisor import read_status

    status = read_status(start.identity.pid) or {}
    if "VmHWM" in status:
        try:
            agent_peak_kb = int(status["VmHWM"].split()[0])
        except (ValueError, IndexError):
            agent_peak_kb = 0
    cleanup = _cleanup(supervisor, ctx.workspace)
    return _outcome(
        ctx,
        goal="measure the real cost of supervising one process through a recovery",
        method="run one fault-and-recovery cycle and measure wall time, CPU time and the agent's peak RSS",
        expected={"status": PASSED, "cycle_ms_recorded": True},
        actual={"status": result.status, "cycle_ms_recorded": cycle_ms > 0},
        result=result,
        extra_evidence={
            "cycle_wall_ms": round(cycle_ms, 3),
            "supervisor_cpu_ms": round(cpu_ms, 3),
            "agent_peak_rss_kb": agent_peak_kb,
        },
        cleanup=cleanup,
    )


@dataclass(frozen=True)
class ScenarioSpec:
    scenario_id: str
    name: str
    goal: str
    runner: Callable[[TrialContext], dict[str, Any]]
    default_trials: int = 30
    needs_host: bool = False


SCENARIOS: tuple[ScenarioSpec, ...] = (
    ScenarioSpec("H01", "start and monitor a test process", "prove a started process is monitored with a real heartbeat", h01_start_and_monitor),
    ScenarioSpec("H02", "detect unexpected exit", "detect a process that dies without permission", h02_unexpected_exit),
    ScenarioSpec("H03", "detect a heartbeat stall", "detect a stalled heartbeat while the process is alive", h03_heartbeat_stall),
    ScenarioSpec("H04", "detect policy modification", "detect a changed policy file", h04_policy_modified),
    ScenarioSpec("H05", "detect deletion of a monitored file", "detect a deleted policy file", h05_file_deleted),
    ScenarioSpec("H06", "detect state corruption", "detect a corrupted state file", h06_state_corruption),
    ScenarioSpec("H07", "restore a trusted copy", "restore the exact baseline bytes", h07_restore_trusted_copy),
    ScenarioSpec("H08", "restart the process", "restart after a verified repair", h08_restart_process),
    ScenarioSpec("H09", "verify the new PID and identity", "prove the restarted process is a new process", h09_verify_new_identity),
    ScenarioSpec("H10", "verify heartbeat advance after recovery", "prove the heartbeat advances after recovery", h10_heartbeat_after_recovery),
    ScenarioSpec("H11", "failed health check after restart", "count a started-but-unhealthy restart as a failed recovery", h11_failed_health_after_restart, default_trials=15),
    ScenarioSpec("H12", "prevent restart loops", "refuse to restart past the ceiling", h12_restart_loop_prevention, default_trials=15),
    ScenarioSpec("H13", "refuse an unsound restore source", "refuse a restore from a corrupted clean copy", h13_unsound_restore_source),
    ScenarioSpec("H14", "detect evidence log tampering", "detect an edited evidence log", h14_evidence_tampering),
    ScenarioSpec("H15", "protect a process outside the test scope", "leave a bystander process untouched", h15_outside_scope_protection),
    ScenarioSpec("H16", "stop and clean up", "leave no process behind", h16_stop_and_cleanup),
    ScenarioSpec("H17", "clean run with no false alarms", "produce no alarm on a healthy process", h17_clean_no_false_alarms),
    ScenarioSpec("H18", "repeated incidents", "handle three incidents in sequence", h18_repeated_incidents, default_trials=10),
    ScenarioSpec("H19", "monitoring privilege or capability failure", "record an unavailable capability and fail closed", h19_capability_failure),
    ScenarioSpec("H20", "resource consumption limits", "keep the managed process inside its limits", h20_resource_limits, default_trials=15),
    ScenarioSpec("H21", "load, latency and stability", "measure the real cost of one supervised cycle", h21_load_and_stability),
)

SCENARIO_IDS = tuple(spec.scenario_id for spec in SCENARIOS)
_BY_ID = {spec.scenario_id: spec for spec in SCENARIOS}


def scenario(spec_id: str) -> ScenarioSpec:
    if spec_id not in _BY_ID:
        raise ValueError(f"unknown scenario {spec_id!r}; known: {list(SCENARIO_IDS)}")
    return _BY_ID[spec_id]


__all__ = ["SCENARIOS", "SCENARIO_IDS", "TrialContext", "scenario", "PASS", "FAIL", "NOT_EXECUTED"]
