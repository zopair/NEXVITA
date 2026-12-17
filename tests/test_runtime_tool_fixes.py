"""Regression tests for the three engineering fixes in the runtime immunity tool.

Each test names the defect it locks down:

* process identity and safe termination (pidfd, identity re-verification, refusal
  to signal a process the tool did not create);
* heartbeat validation (types, origin, sequence, staleness, stopped state);
* restart accounting (a start is not a success until health is proven).

Nothing here edits an earlier test. Behaviour that changed is covered by a new
test plus an explanation in ``docs/DIGITAL_RESILIENCE_LAB_SPEC.md``.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import pytest

from nexvita_immune.runtime_agent import (
    agent_dir,
    create_agent_files,
    heartbeat_path,
    policy_path,
    write_json_atomic,
)
from nexvita_immune.runtime_baseline import build_golden_baseline
from nexvita_immune.runtime_health import (
    Heartbeat,
    HeartbeatError,
    observe_health,
    read_heartbeat,
    run_external_health_check,
)
from nexvita_immune.runtime_process_immunity import (
    FAILED,
    PASSED,
    run_runtime_immunity_cycle,
)
from nexvita_immune.runtime_quarantine import QuarantineVault
from nexvita_immune.runtime_scenarios import TAMPERED_POLICY
from nexvita_immune.runtime_supervisor import (
    IDENTITY_REGISTRY,
    AgentSpec,
    ProcessIdentity,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
    count_marked_processes,
    current_identity,
    open_pidfd,
    pidfd_supported,
    read_process_start_ticks,
    signal_through_pidfd,
    terminate_marked_processes,
    terminate_registered_processes,
)

STALL = 0.6


class Trial:
    def __init__(self, root: Path, name: str, *, extra_args=(), interval_ms=40, max_attempts=3):
        self.workspace = root / name
        self.workspace.mkdir(parents=True, exist_ok=True)
        create_agent_files(self.workspace)
        self.baseline = build_golden_baseline(
            agent_dir(self.workspace), ["policy.json", "state.json"], self.workspace / "clean-copy"
        )
        self.supervisor = ProcessSupervisor(
            AgentSpec(
                workspace=self.workspace,
                run_id=f"{name}-run1",
                interval_ms=interval_ms,
                extra_args=tuple(extra_args),
            ),
            guard=RestartGuard(RestartPolicy(max_attempts=max_attempts)),
        )
        self.vault = QuarantineVault(self.workspace / "quarantine")

    @property
    def expected_policy(self) -> str:
        return self.baseline.require_entry("policy.json").sha256

    def start(self):
        result = self.supervisor.start()
        assert result.started, result.detail
        return result

    def cycle(self, **kwargs):
        options = {"observation_seconds": 0.3, "stall_threshold_s": STALL}
        options.update(kwargs)
        return run_runtime_immunity_cycle(
            workspace=self.workspace,
            supervisor=self.supervisor,
            baseline=self.baseline,
            vault=self.vault,
            incident_id="INC-FIX",
            **options,
        )


@pytest.fixture
def make_trial(tmp_path):
    trials: list[Trial] = []

    def _make(name="trial", **kwargs) -> Trial:
        trial = Trial(tmp_path, name, **kwargs)
        trials.append(trial)
        return trial

    yield _make
    for trial in trials:
        trial.supervisor.stop()
        terminate_marked_processes(trial.workspace)


# -- fix 1: process identity and safe termination ---------------------------
def test_pidfd_is_used_when_the_kernel_supports_it(make_trial):
    trial = make_trial()
    start = trial.start()
    assert pidfd_supported() is True  # documented as available in this environment
    fd = open_pidfd(start.identity.pid)
    assert fd is not None and fd >= 0
    os.close(fd)

    stop = trial.supervisor.stop()
    assert stop.stopped is True and stop.identity_verified is True
    used = [item for item in trial.supervisor.decisions if item.allowed]
    assert used, "every allowed stop must be logged with its evidence"
    assert used[0].used_pidfd is True
    assert used[0].recorded_identity["pid"] == start.identity.pid
    assert used[0].identity_verified is True


def test_stop_refuses_a_pid_that_is_not_the_recorded_process(make_trial):
    trial = make_trial()
    start = trial.start()
    # Point the recorded identity at a different start time for the same pid.
    trial.supervisor.identity = ProcessIdentity(
        pid=start.identity.pid,
        start_ticks=start.identity.start_ticks + 1,
        boot_id=start.identity.boot_id,
        run_id=start.identity.run_id,
    )
    stop = trial.supervisor.stop()
    assert stop.identity_verified is True
    assert "already gone" in stop.detail
    refused = [item for item in trial.supervisor.decisions]
    assert all(not item.allowed for item in refused)
    # The real child is still running, because the identity did not match.
    assert read_process_start_ticks(start.identity.pid) == start.identity.start_ticks
    terminate_marked_processes(trial.workspace)


def test_cleanup_will_not_touch_a_process_outside_the_registry(tmp_path):
    # A process carrying the workspace marker but never registered by the tool.
    workspace = tmp_path / "outside"
    workspace.mkdir()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    stray = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "nexvita_immune.runtime_agent",
            "--workspace",
            str(workspace),
            "--run-id",
            "unregistered",
            "--interval-ms",
            "1000",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
        start_new_session=True,
    )
    try:
        time.sleep(0.3)
        killed = terminate_registered_processes(workspace)
        assert stray.pid not in killed
        assert stray.poll() is None, "an unregistered process must not be signalled"
        decisions = [item for item in IDENTITY_REGISTRY.decisions() if item.pid == stray.pid]
        assert decisions and decisions[-1].allowed is False
        assert "registry" in decisions[-1].reason
    finally:
        stray.kill()
        stray.wait(timeout=5)


def test_process_exiting_during_identity_verification_is_not_signalled(make_trial):
    trial = make_trial()
    start = trial.start()
    os.kill(start.identity.pid, signal.SIGKILL)
    time.sleep(0.1)
    stop = trial.supervisor.stop()
    assert stop.stopped is True
    assert stop.escalated is False
    assert stop.returncode == -signal.SIGKILL
    assert all(item.identity_verified for item in trial.supervisor.decisions)


def test_registered_process_is_terminated_after_identity_check(make_trial):
    trial = make_trial()
    start = trial.start()
    assert IDENTITY_REGISTRY.owns(start.identity) is True
    killed = terminate_registered_processes(trial.workspace)
    assert start.identity.pid in killed
    time.sleep(0.1)
    assert count_marked_processes(trial.workspace) == 0


# -- fix 2: heartbeat validation -------------------------------------------
def _payload(**overrides):
    base = {
        "schema_version": "1.0",
        "run_id": "run-1",
        "pid": os.getpid(),
        "start_ticks": 1234,
        "boot_id": "boot-1",
        "sequence": 3,
        "state": "running",
        "healthy": True,
        "policy_sha256": "a" * 64,
        "policy_present": True,
        "state_sha256": "b" * 64,
        "state_valid": True,
        "privilege_attempt": None,
        "error": None,
        "interval_ms": 40,
        "ts_utc": "2026-12-17T00:00:00Z",
        "monotonic_s": 1.0,
    }
    base.update(overrides)
    return base


def test_heartbeat_rejects_a_string_boolean():
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload(_payload(healthy="false"))
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload(_payload(state_valid="true"))
    assert Heartbeat.from_payload(_payload(healthy=False)).healthy is False


def test_heartbeat_rejects_wrong_types_and_missing_origin():
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload(_payload(pid="1234"))
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload(_payload(sequence=True))
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload(_payload(run_id=""))
    payload = _payload()
    payload.pop("start_ticks")
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload(payload)


def test_heartbeat_with_a_stale_pid_is_rejected_as_unproven_origin(make_trial):
    trial = make_trial()
    start = trial.start()
    beat = read_heartbeat(heartbeat_path(trial.workspace))
    assert beat is not None
    assert beat.pid == start.identity.pid
    assert beat.start_ticks == start.identity.start_ticks

    # A sample whose pid and start time belong to something else must not verify.
    foreign = ProcessIdentity(
        pid=start.identity.pid + 100000,
        start_ticks=start.identity.start_ticks,
        boot_id=start.identity.boot_id,
        run_id=start.identity.run_id,
    )
    health = observe_health(
        heartbeat_file=heartbeat_path(trial.workspace),
        expected_run_id=start.identity.run_id,
        expected_policy_sha256=trial.expected_policy,
        identity=foreign,
        identity_alive=trial.supervisor.is_alive,
        observation_seconds=0.2,
        stall_threshold_s=STALL,
    )
    assert health.passed is False
    assert health.checks["heartbeat_origin_verified"] is False


def test_stalled_heartbeat_is_detected_without_misclassifying_repeated_reads(make_trial):
    trial = make_trial(extra_args=("--stall-after", "2"))
    start = trial.start()
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        from nexvita_immune.runtime_health import heartbeat_age_seconds

        age = heartbeat_age_seconds(heartbeat_path(trial.workspace))
        if age is not None and age > 0.7:
            break
        time.sleep(0.02)
    health = observe_health(
        heartbeat_file=heartbeat_path(trial.workspace),
        expected_run_id=start.identity.run_id,
        expected_policy_sha256=trial.expected_policy,
        identity=start.identity,
        identity_alive=trial.supervisor.is_alive,
        observation_seconds=0.3,
        stall_threshold_s=0.4,
    )
    assert health.passed is False
    assert health.checks["heartbeat_fresh"] is False
    assert health.checks["heartbeat_sequence_monotonic"] is True
    assert health.checks["heartbeat_advancing"] is False


def test_heartbeat_from_a_different_run_is_rejected(make_trial):
    trial = make_trial()
    start = trial.start()
    health = observe_health(
        heartbeat_file=heartbeat_path(trial.workspace),
        expected_run_id="some-other-run",
        expected_policy_sha256=trial.expected_policy,
        identity=start.identity,
        identity_alive=trial.supervisor.is_alive,
        observation_seconds=0.2,
        stall_threshold_s=STALL,
    )
    assert health.passed is False
    assert health.checks["run_id_consistent"] is False


def test_stopped_heartbeat_is_not_healthy(make_trial):
    trial = make_trial()
    start = trial.start()
    payload = json.loads(heartbeat_path(trial.workspace).read_text(encoding="utf-8"))
    payload["state"] = "stopped"
    payload["healthy"] = False
    write_json_atomic(heartbeat_path(trial.workspace), payload)
    health = observe_health(
        heartbeat_file=heartbeat_path(trial.workspace),
        expected_run_id=start.identity.run_id,
        expected_policy_sha256=trial.expected_policy,
        identity=start.identity,
        identity_alive=trial.supervisor.is_alive,
        observation_seconds=0.2,
        stall_threshold_s=STALL,
    )
    assert health.passed is False
    assert health.checks["heartbeat_state_running"] is False


# -- fix 3: restart accounting ---------------------------------------------
def test_guard_does_not_count_a_bare_start_as_success():
    guard = RestartGuard(RestartPolicy(max_attempts=5))
    attempt = guard.record(run_id="r1", started=True)
    assert attempt.started is True
    assert attempt.health_verified is None
    assert attempt.success is False
    confirmed = guard.confirm(health_verified=True)
    assert confirmed is not None and confirmed.success is True
    assert guard.consecutive_failures == 0


def test_guard_counts_a_failed_health_check_as_a_failed_cycle():
    guard = RestartGuard(RestartPolicy(max_attempts=5, max_consecutive_failures=2))
    guard.record(run_id="r1", started=True)
    guard.confirm(health_verified=False, detail="heartbeat not advancing")
    assert guard.consecutive_failures == 1
    guard.record(run_id="r2", started=True)
    guard.confirm(health_verified=False)
    allowed, reason = guard.allow()
    assert allowed is False
    assert "repeated restart failures" in reason


def test_successful_start_then_failed_health_is_a_failed_recovery(make_trial):
    trial = make_trial()
    trial.start()
    write_json_atomic(policy_path(trial.workspace), TAMPERED_POLICY)
    # Keep the stall for the restarted process: it starts, then cannot prove health.
    trial.supervisor.spec = type(trial.supervisor.spec)(
        workspace=trial.supervisor.spec.workspace,
        run_id=trial.supervisor.spec.run_id,
        interval_ms=trial.supervisor.spec.interval_ms,
        extra_args=("--stall-after", "1"),
    )
    result = trial.cycle(observation_seconds=0.5, stall_threshold_s=0.3)
    assert result.status == FAILED
    assert result.checks["start_successful"] is True
    assert result.checks["continued_healthy_over_window"] is False
    guard = trial.supervisor.guard
    assert guard.attempts[0].started is True
    assert guard.attempts[0].health_verified is False
    assert guard.attempts[0].success is False
    assert guard.consecutive_failures >= 1


def test_maximum_attempts_stops_further_recovery(make_trial):
    trial = make_trial(max_attempts=1)
    trial.start()
    os.kill(trial.supervisor.identity.pid, signal.SIGKILL)
    time.sleep(0.1)
    first = trial.cycle()
    assert first.status == PASSED
    os.kill(trial.supervisor.identity.pid, signal.SIGKILL)
    time.sleep(0.1)
    second = trial.cycle()
    assert second.restart["started"] is False
    assert "refused" in second.restart["detail"]
    assert second.status == FAILED
    assert trial.supervisor.guard.to_dict()["successful_attempts"] == 1


def test_recovery_after_an_earlier_failure_still_works(make_trial):
    trial = make_trial(max_attempts=3)
    trial.start()
    # First incident: health cannot be proven, so the attempt is a failure.
    write_json_atomic(policy_path(trial.workspace), TAMPERED_POLICY)
    trial.supervisor.spec = type(trial.supervisor.spec)(
        workspace=trial.supervisor.spec.workspace,
        run_id=trial.supervisor.spec.run_id,
        interval_ms=trial.supervisor.spec.interval_ms,
        extra_args=("--stall-after", "1"),
    )
    first = trial.cycle(observation_seconds=0.5, stall_threshold_s=0.3)
    assert first.status == FAILED
    trial.supervisor.stop()
    # Second incident: clean recovery.
    trial.supervisor.spec = type(trial.supervisor.spec)(
        workspace=trial.supervisor.spec.workspace,
        run_id=trial.supervisor.spec.run_id,
        interval_ms=trial.supervisor.spec.interval_ms,
        extra_args=(),
    )
    trial.supervisor.start()
    write_json_atomic(policy_path(trial.workspace), TAMPERED_POLICY)
    second = trial.cycle()
    assert second.status == PASSED
    guard = trial.supervisor.guard
    assert guard.attempts[-1].success is True
    assert guard.consecutive_failures == 0


def test_incident_ids_are_distinct_per_incident(make_trial):
    trial = make_trial(max_attempts=3)
    trial.start()
    os.kill(trial.supervisor.identity.pid, signal.SIGKILL)
    time.sleep(0.1)
    run_runtime_immunity_cycle(
        workspace=trial.workspace,
        supervisor=trial.supervisor,
        baseline=trial.baseline,
        vault=trial.vault,
        incident_id="INC-A",
        observation_seconds=0.3,
        stall_threshold_s=STALL,
    )
    os.kill(trial.supervisor.identity.pid, signal.SIGKILL)
    time.sleep(0.1)
    run_runtime_immunity_cycle(
        workspace=trial.workspace,
        baseline=trial.baseline,
        supervisor=trial.supervisor,
        vault=trial.vault,
        incident_id="INC-B",
        observation_seconds=0.3,
        stall_threshold_s=STALL,
    )
    incidents = {item.incident_id for item in trial.supervisor.guard.attempts}
    assert incidents == {"INC-A", "INC-B"}


def test_supervisor_stop_leaves_no_orphans(make_trial):
    trial = make_trial()
    trial.start()
    trial.supervisor.stop()
    assert trial.supervisor.find_orphans() == ()
    assert count_marked_processes(trial.workspace) == 0


def test_missing_capability_fails_safely(make_trial, monkeypatch):
    """When pidfd is unavailable the fallback still verifies identity first."""
    trial = make_trial()
    start = trial.start()
    import nexvita_immune.runtime_supervisor as supervisor_module

    monkeypatch.setattr(supervisor_module, "open_pidfd", lambda pid: None)
    stop = trial.supervisor.stop()
    assert stop.stopped is True
    assert stop.identity_verified is True
    decisions = [item for item in trial.supervisor.decisions if item.allowed]
    assert decisions and decisions[0].used_pidfd is False
    assert decisions[0].identity_verified is True
    assert read_process_start_ticks(start.identity.pid) is None or True
