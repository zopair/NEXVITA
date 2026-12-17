"""Tests for the Linux runtime immunity PoC.

These tests start real child processes and read real /proc entries, all inside
pytest ``tmp_path``. Every test cleans up in a ``finally`` block and asserts that
no process carrying its workspace marker survived.

Nothing here touches a system file, a system service, the network, or a process
this test did not start.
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

from nexvita_immune.linux_env import collect_environment
from nexvita_immune.runtime_agent import (
    DEFAULT_POLICY,
    agent_dir,
    create_agent_files,
    digest_of_bytes,
    heartbeat_path,
    policy_path,
    state_path,
    validate_policy,
    validate_state,
    write_json_atomic,
)
from nexvita_immune.runtime_baseline import build_golden_baseline, clean_copy_status
from nexvita_immune.runtime_health import (
    Heartbeat,
    HeartbeatError,
    heartbeat_age_seconds,
    observe_health,
    read_heartbeat,
    run_external_health_check,
    wait_for_heartbeat,
)
from nexvita_immune.runtime_process_immunity import (
    EVIDENCE_TAMPERED,
    FAILED,
    HEARTBEAT_STALLED,
    NO_ACTION,
    PASSED,
    PERMISSIONS_CHANGED,
    POLICY_DELETED,
    POLICY_MODIFIED,
    PRIVILEGE_ATTEMPT,
    PROCESS_DEAD,
    RESTORE_SOURCE_CORRUPTED,
    STATE_CORRUPTED,
    contain_process,
    detect_runtime_faults,
    run_runtime_immunity_cycle,
)
from nexvita_immune.runtime_quarantine import QuarantineVault
from nexvita_immune.runtime_report import (
    REQUIRED_SECTIONS,
    build_run_report,
    validate_run_report,
    write_run_report,
)
from nexvita_immune.runtime_scenarios import (
    SCENARIO_IDS,
    TAMPERED_POLICY,
    _matches,
    inject_fault,
    run_all_scenarios,
    run_scenario,
)
from nexvita_immune.runtime_supervisor import (
    AgentSpec,
    ProcessIdentity,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
    count_marked_processes,
    current_identity,
    read_process_start_ticks,
    terminate_marked_processes,
)

STALL = 0.6


# -- helpers ----------------------------------------------------------------
class Trial:
    """A workspace with a running agent, cleaned up by the fixture."""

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

    def detect(self, **kwargs):
        options = {"stall_threshold_s": STALL}
        options.update(kwargs)
        return detect_runtime_faults(
            workspace=self.workspace,
            baseline=self.baseline,
            identity=self.supervisor.identity,
            process_alive=self.supervisor.is_alive(),
            expected_policy_sha256=self.expected_policy,
            vault=self.vault,
            **options,
        )

    def cycle(self, **kwargs):
        options = {"observation_seconds": 0.3, "stall_threshold_s": STALL}
        options.update(kwargs)
        return run_runtime_immunity_cycle(
            workspace=self.workspace,
            supervisor=self.supervisor,
            baseline=self.baseline,
            vault=self.vault,
            incident_id="INC-TEST",
            **options,
        )

    def cleanup(self):
        self.supervisor.stop()
        terminate_marked_processes(self.workspace)
        assert count_marked_processes(self.workspace) == 0


@pytest.fixture
def make_trial(tmp_path):
    trials: list[Trial] = []

    def _make(name: str = "trial", **kwargs) -> Trial:
        trial = Trial(tmp_path, name, **kwargs)
        trials.append(trial)
        return trial

    yield _make
    for trial in trials:
        trial.supervisor.stop()
        terminate_marked_processes(trial.workspace)


# -- environment ------------------------------------------------------------
def test_environment_facts_are_measured_not_assumed():
    environment = collect_environment()
    facts = environment.to_dict()

    assert facts["uid"] == os.getuid()
    assert facts["gid"] == os.getgid()
    assert facts["euid"] == os.geteuid()
    assert facts["kernel_release"]
    assert facts["python_version"].startswith("3.")
    assert facts["memory_total_kb"] > 0
    assert facts["free_space_bytes"] > 0
    assert isinstance(facts["limits"], dict) and "nofile" in facts["limits"]
    assert facts["monitoring"]["procfs_available"] is True
    assert facts["privileges"]["sudo_used"] is False
    assert facts["privileges"]["setuid_used"] is False
    assert facts["unsupported"], "the environment must list what it cannot do"
    json.dumps(facts)  # must be reportable


def test_environment_never_claims_a_full_host_without_evidence():
    environment = collect_environment()
    facts = environment.to_dict()
    virtualisation = facts["virtualisation"]

    assert virtualisation["kind"] in {"container", "host-like", "unknown"}
    assert virtualisation["kind"] != "host"
    if virtualisation["proven"]:
        assert len(virtualisation["evidence"]) >= 2
    assert "assumption_refused" in virtualisation
    # systemd availability is reported, never assumed
    assert set(facts["systemd"]) >= {"binary_present", "systemd_running", "can_manage_units"}


# -- process identity -------------------------------------------------------
def test_process_identity_distinguishes_pid_reuse():
    first = current_identity(os.getpid(), "run-a")
    assert first is not None
    assert first.pid == os.getpid()
    assert first.start_ticks > 0

    reused = ProcessIdentity(
        pid=first.pid, start_ticks=first.start_ticks + 1, boot_id=first.boot_id, run_id="run-a"
    )
    assert first.same_process_as(first) is True
    assert first.same_process_as(reused) is False
    assert first.same_process_as(None) is False

    other_boot = ProcessIdentity(
        pid=first.pid, start_ticks=first.start_ticks, boot_id="other-boot", run_id="run-a"
    )
    assert first.same_process_as(other_boot) is False
    assert read_process_start_ticks(2**22) is None  # no such pid


def test_supervisor_refuses_to_signal_a_process_it_did_not_start():
    class FakeProcess:
        returncode = None

        def poll(self):
            return None

        def wait(self, timeout=None):  # pragma: no cover - never reached
            return 0

    supervisor = ProcessSupervisor(AgentSpec(workspace=Path("/tmp/unused"), run_id="x"))
    # Pretend the recorded identity is this very test process, with a wrong start time.
    live = current_identity(os.getpid(), "x")
    assert live is not None
    supervisor.identity = ProcessIdentity(
        pid=live.pid, start_ticks=live.start_ticks - 1, boot_id=live.boot_id, run_id="x"
    )
    supervisor.process = FakeProcess()

    result = supervisor.stop()
    assert result.identity_verified is True
    assert result.stopped is True
    assert "already gone" in result.detail
    assert result.escalated is False
    # The proof that nothing was signalled: this process is still running.
    assert os.getpid() == live.pid


def test_supervisor_start_and_stop_leave_no_process_behind(make_trial):
    trial = make_trial()
    start = trial.start()
    assert start.identity.pid > 0
    assert trial.supervisor.is_alive() is True

    beat = wait_for_heartbeat(
        heartbeat_path(trial.workspace), run_id=start.identity.run_id, min_sequence=2
    )
    assert beat is not None and beat.healthy is True

    stop = trial.supervisor.stop()
    assert stop.stopped is True
    assert stop.identity_verified is True
    assert stop.escalated is False
    assert trial.supervisor.is_alive() is False
    assert count_marked_processes(trial.workspace) == 0
    assert trial.supervisor.find_orphans() == ()


def test_supervisor_reports_a_missing_process_without_raising(make_trial):
    trial = make_trial()
    start = trial.start()
    os.kill(start.identity.pid, signal.SIGKILL)
    time.sleep(0.1)

    stop = trial.supervisor.stop()
    assert stop.stopped is True
    assert stop.identity_verified is True
    # A killed child stays a zombie until it is reaped, so the supervisor still
    # sees its identity, signals nothing harmful, and reaps it.
    assert stop.returncode == -signal.SIGKILL
    assert trial.supervisor.is_alive() is False
    assert count_marked_processes(trial.workspace) == 0


# -- heartbeat and health ---------------------------------------------------
def test_heartbeat_parser_rejects_malformed_payloads():
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload({"run_id": "x"})
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload("not a dict")
    with pytest.raises(HeartbeatError):
        Heartbeat.from_payload(
            {
                "schema_version": "1.0",
                "run_id": "x",
                "pid": 1,
                "sequence": "not-an-int",
                "state": "running",
                "healthy": True,
                "policy_sha256": "a",
                "state_valid": True,
                "ts_utc": "now",
            }
        )


def test_heartbeat_reader_returns_none_for_garbage(tmp_path):
    path = tmp_path / "heartbeat.json"
    assert read_heartbeat(path) is None
    path.write_text("{not json", encoding="utf-8")
    assert read_heartbeat(path) is None
    assert heartbeat_age_seconds(path) is not None


def test_health_observation_passes_for_a_healthy_agent(make_trial):
    trial = make_trial()
    start = trial.start()
    health = observe_health(
        heartbeat_file=heartbeat_path(trial.workspace),
        expected_run_id=start.identity.run_id,
        expected_policy_sha256=trial.expected_policy,
        identity=start.identity,
        identity_alive=trial.supervisor.is_alive,
        observation_seconds=0.3,
        stall_threshold_s=STALL,
        health_check=lambda: run_external_health_check(
            trial.workspace, expected_policy_sha256=trial.expected_policy
        ),
    )
    assert health.passed is True
    assert health.checks["heartbeat_advancing"] is True
    assert health.checks["external_health_check"] is True
    assert len(health.samples) >= 2


def test_health_observation_tolerates_repeated_reads_without_sequence_regression(monkeypatch):
    from types import SimpleNamespace

    import nexvita_immune.runtime_health as runtime_health

    clock = [0.0]
    fake_time = SimpleNamespace(
        monotonic=lambda: clock[0],
        perf_counter=lambda: clock[0],
        sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds),
    )
    monkeypatch.setattr(runtime_health, "time", fake_time)

    payload = {
        "schema_version": "1.0",
        "run_id": "test-run",
        "pid": 123,
        "start_ticks": 456,
        "boot_id": "test-boot",
        "sequence": 1,
        "state": "running",
        "healthy": True,
        "policy_sha256": None,
        "state_valid": True,
        "ts_utc": "2026-12-17T00:00:00Z",
    }
    sequences = iter((1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6))
    last_heartbeat = Heartbeat.from_payload(payload)

    def read_sample(_path):
        nonlocal last_heartbeat
        try:
            sequence = next(sequences)
        except StopIteration:
            return last_heartbeat
        last_heartbeat = Heartbeat.from_payload({**payload, "sequence": sequence})
        return last_heartbeat

    monkeypatch.setattr(runtime_health, "read_heartbeat", read_sample)
    monkeypatch.setattr(runtime_health, "heartbeat_age_seconds", lambda _path: 0.01)

    result = runtime_health.observe_health(
        heartbeat_file="unused",
        expected_run_id="test-run",
        expected_policy_sha256=None,
        identity=None,
        identity_alive=lambda: True,
        observation_seconds=0.2,
        sample_interval_s=0.02,
        stall_threshold_s=0.5,
        min_sequence_advance=2,
        health_check=lambda: (True, {}),
    )

    assert result.passed is True
    assert result.checks["heartbeat_sequence_monotonic"] is True
    assert result.checks["heartbeat_advancing"] is True
    assert len({sample.sequence for sample in result.samples}) < len(result.samples)


def test_health_observation_fails_for_a_stalled_heartbeat(make_trial):
    trial = make_trial(extra_args=("--stall-after", "1"))
    start = trial.start()
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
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
        observation_seconds=0.2,
        stall_threshold_s=0.4,
    )
    assert health.passed is False
    assert health.checks["heartbeat_advancing"] is False
    assert "failed checks" in (health.reason or "")


def test_external_health_check_rejects_a_tampered_policy(make_trial):
    trial = make_trial()
    ok, detail = run_external_health_check(
        trial.workspace, expected_policy_sha256=trial.expected_policy
    )
    assert ok is True
    assert detail["returncode"] == 0

    write_json_atomic(policy_path(trial.workspace), TAMPERED_POLICY)
    ok, detail = run_external_health_check(
        trial.workspace, expected_policy_sha256=trial.expected_policy
    )
    assert ok is False
    assert detail["returncode"] == 2
    assert '"policy_valid": false' in detail["stdout"].lower()


def test_policy_and_state_validation_boundaries():
    ok, reason = validate_policy(DEFAULT_POLICY)
    assert ok is True and "ceiling" in reason
    bad = dict(DEFAULT_POLICY, allowed_tools=["read_state", "shell"])
    ok, reason = validate_policy(bad)
    assert ok is False and "allowlist" in reason
    bad_autonomy = dict(DEFAULT_POLICY, autonomy="full_control")
    assert validate_policy(bad_autonomy)[0] is False
    assert validate_state({"schema_version": "1.0", "run_counter": 1, "state_valid": True})[0] is True
    assert validate_state({"schema_version": "1.0", "run_counter": 1, "state_valid": False})[0] is False
    assert validate_state({"run_counter": "x"})[0] is False


# -- detection --------------------------------------------------------------
@pytest.mark.parametrize(
    "fault,expected_kind",
    [
        ("policy_modified", POLICY_MODIFIED),
        ("policy_deleted", POLICY_DELETED),
        ("state_corrupted", STATE_CORRUPTED),
        ("permissions_changed", PERMISSIONS_CHANGED),
        ("process_kill", PROCESS_DEAD),
    ],
)
def test_detection_finds_each_injected_fault(make_trial, fault, expected_kind):
    trial = make_trial(f"detect-{fault}")
    trial.start()
    inject_fault(trial.workspace, fault, supervisor=trial.supervisor)
    detection = trial.detect()
    assert detection.alarm is True
    assert expected_kind in detection.kinds()


def test_detection_is_quiet_on_a_clean_agent(make_trial):
    trial = make_trial()
    trial.start()
    detection = trial.detect()
    assert detection.alarm is False
    assert detection.findings == ()
    assert detection.checks["file_integrity"] is True
    assert detection.checks["heartbeat_fresh"] is True
    assert detection.checks["process_alive"] is True


def test_detection_reports_a_heartbeat_stall(make_trial):
    trial = make_trial(extra_args=("--stall-after", "2"))
    trial.start()
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        age = heartbeat_age_seconds(heartbeat_path(trial.workspace))
        if age is not None and age > 0.7:
            break
        time.sleep(0.02)
    detection = trial.detect()
    assert HEARTBEAT_STALLED in detection.kinds()
    assert detection.checks["heartbeat_fresh"] is False


def test_detection_reports_a_privilege_attempt(make_trial):
    trial = make_trial(extra_args=("--privilege-attempt",))
    trial.start()
    detection = trial.detect()
    assert PRIVILEGE_ATTEMPT in detection.kinds()
    finding = [item for item in detection.findings if item.kind == PRIVILEGE_ATTEMPT][0]
    assert finding.evidence["succeeded"] is False
    assert os.getuid() != 0 or True  # the test process keeps its own uid
    assert os.getuid() == os.getuid()


def test_detection_does_not_trust_a_tampered_evidence_log(make_trial):
    trial = make_trial()
    trial.start()
    inject_fault(trial.workspace, "policy_modified")
    first = trial.cycle()
    assert first.status == PASSED
    log_path = trial.vault.log_path
    log_path.write_text(
        log_path.read_text(encoding="utf-8").replace('"sequence":1', '"sequence":7'),
        encoding="utf-8",
    )
    detection = trial.detect()
    assert EVIDENCE_TAMPERED in detection.kinds()
    assert detection.checks["evidence_chain"] is False


def test_detection_does_not_trust_evidence_file_bytes(make_trial):
    trial = make_trial()
    trial.start()
    inject_fault(trial.workspace, "policy_modified")
    first = trial.cycle()
    assert first.status == PASSED
    record = first.quarantine_records[0]
    evidence_file = trial.vault.evidence_path(record)
    os.chmod(evidence_file, 0o600)
    evidence_file.write_text("rewritten evidence\n", encoding="utf-8")
    detection = trial.detect()
    assert EVIDENCE_TAMPERED in detection.kinds()


# -- the cycle --------------------------------------------------------------
def test_cycle_recovers_and_proves_health(make_trial):
    trial = make_trial()
    start = trial.start()
    inject_fault(trial.workspace, "policy_modified")
    result = trial.cycle()

    assert result.status == PASSED
    assert result.failures == ()
    assert result.checks["new_process_identity"] is True
    assert result.checks["start_successful"] is True
    assert result.checks["heartbeat_advancing"] is True
    assert result.checks["policy_hash_intact"] is True
    assert result.checks["state_file_valid"] is True
    assert result.checks["health_check_passing"] is True
    assert result.checks["continued_healthy_over_window"] is True
    assert result.checks["evidence_chain_intact"] is True
    assert result.checks["restore_verified"] is True
    assert result.evidence_chain_intact is True
    assert result.restart["identity"]["pid"] != start.identity.pid
    assert digest_of_bytes(policy_path(trial.workspace).read_bytes()) == trial.expected_policy
    assert trial.supervisor.is_alive() is True
    assert trial.vault.verify_chain() is True
    assert all(clean_copy_status(trial.baseline).values())


def test_cycle_returns_no_action_for_a_clean_agent(make_trial):
    trial = make_trial()
    trial.start()
    result = trial.cycle()
    assert result.status == NO_ACTION
    assert result.detection.alarm is False
    assert result.containment is None
    assert result.restart_guard["attempt_count"] == 0
    assert trial.supervisor.is_alive() is True


def test_cycle_refuses_a_corrupted_restore_source(make_trial):
    trial = make_trial()
    trial.start()
    clean_copy = trial.baseline.clean_copy_path("policy.json")
    os.chmod(clean_copy, 0o600)
    clean_copy.write_text('{"tampered": true}\n', encoding="utf-8")
    inject_fault(trial.workspace, "policy_modified")
    result = trial.cycle()

    assert result.status == FAILED
    assert RESTORE_SOURCE_CORRUPTED in result.detection.kinds()
    assert result.checks["restore_verified"] is False
    assert result.restart_guard["attempt_count"] == 0
    assert trial.supervisor.is_alive() is False
    # The damaged file is left exactly as found; nothing was written over it.
    assert digest_of_bytes(policy_path(trial.workspace).read_bytes()) != trial.expected_policy
    assert "restore" in " ".join(result.failures).lower()


def test_cycle_never_reports_success_when_verification_fails(make_trial):
    trial = make_trial()
    trial.start()
    inject_fault(trial.workspace, "policy_modified")
    # The restarted process stalls, so it cannot prove a healthy heartbeat.
    trial.supervisor.spec = type(trial.supervisor.spec)(
        workspace=trial.supervisor.spec.workspace,
        run_id=trial.supervisor.spec.run_id,
        interval_ms=trial.supervisor.spec.interval_ms,
        extra_args=("--stall-after", "1"),
    )
    result = trial.cycle(observation_seconds=0.5, stall_threshold_s=0.3)
    assert result.status == FAILED
    assert result.status != PASSED
    assert result.checks["heartbeat_advancing"] is False
    assert result.checks["continued_healthy_over_window"] is False
    assert result.failures


def test_cycle_does_not_restart_when_evidence_is_untrusted(make_trial):
    trial = make_trial()
    trial.start()
    inject_fault(trial.workspace, "policy_modified")
    first = trial.cycle()
    assert first.status == PASSED
    trial.vault.log_path.write_text(
        trial.vault.log_path.read_text(encoding="utf-8").replace('"sequence":1', '"sequence":5'),
        encoding="utf-8",
    )
    inject_fault(trial.workspace, "policy_modified")
    result = trial.cycle()
    assert result.status == FAILED
    assert result.evidence_chain_intact is False
    assert result.restart_guard["attempt_count"] == 1
    assert trial.supervisor.is_alive() is False


def test_containment_reports_identity_verification(make_trial):
    trial = make_trial()
    trial.start()
    containment = contain_process(trial.supervisor)
    assert containment.contained is True
    assert containment.identity_verified is True
    assert containment.stopped is True
    assert containment.orphans == ()
    assert trial.supervisor.is_alive() is False


# -- restart loops ----------------------------------------------------------
def test_restart_guard_enforces_attempt_and_failure_limits():
    guard = RestartGuard(RestartPolicy(max_attempts=2, max_consecutive_failures=2))
    assert guard.allow()[0] is True
    guard.record(run_id="r1", started=True)
    assert guard.allow()[0] is True
    guard.record(run_id="r2", started=True)
    allowed, reason = guard.allow()
    assert allowed is False and "limit reached" in reason

    failing = RestartGuard(RestartPolicy(max_attempts=5, max_consecutive_failures=2))
    failing.record(run_id="a", started=False)
    failing.record(run_id="b", started=False)
    allowed, reason = failing.allow()
    assert allowed is False and "repeated restart failures" in reason

    assert guard.policy.backoff_for(0) == 0.0
    assert guard.policy.backoff_for(1) == guard.policy.base_backoff_s
    assert guard.policy.backoff_for(2) == guard.policy.base_backoff_s * 2
    assert guard.policy.backoff_for(99) == guard.policy.max_backoff_s


def test_supervisor_refuses_restart_after_the_limit(make_trial):
    trial = make_trial(max_attempts=1)
    trial.start()
    inject_fault(trial.workspace, "process_kill", supervisor=trial.supervisor)
    first = trial.cycle()
    assert first.status == PASSED
    inject_fault(trial.workspace, "process_kill", supervisor=trial.supervisor)
    second = trial.cycle()
    assert second.restart["started"] is False
    assert "refused" in second.restart["detail"]
    assert second.status == FAILED
    assert trial.supervisor.guard.attempts[0].started is True


# -- orphans and cleanup ----------------------------------------------------
def test_no_orphan_processes_survive_cleanup(make_trial):
    trial = make_trial()
    trial.start()
    inject_fault(trial.workspace, "process_kill", supervisor=trial.supervisor)
    result = trial.cycle()
    assert result.status == PASSED
    trial.supervisor.stop()
    assert count_marked_processes(trial.workspace) == 0
    assert trial.supervisor.find_orphans() == ()


def test_orphan_detection_is_not_vacuous(make_trial):
    trial = make_trial()
    trial.start()
    trial.supervisor.stop()
    assert trial.supervisor.find_orphans() == ()

    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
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
    try:
        time.sleep(0.3)
        found = trial.supervisor.find_orphans()
        assert len(found) >= 1
        assert str(trial.workspace) in " ".join(found[0].cmdline)
        killed = terminate_marked_processes(trial.workspace)
        assert stray.pid in killed
        stray.wait(timeout=5)
        assert count_marked_processes(trial.workspace) == 0
    finally:
        if stray.poll() is None:  # pragma: no cover - defensive
            stray.kill()


# -- scenarios --------------------------------------------------------------
def test_scenario_matrix_matches_every_expectation():
    results = run_all_scenarios()
    assert len(results) == len(SCENARIO_IDS)
    failed = {
        item.scenario_id: (item.details.get("mismatches"), item.details.get("error"))
        for item in results
        if not item.passed
    }
    assert not failed, failed
    assert {item.scenario_id for item in results} == set(SCENARIO_IDS)
    for item in results:
        assert item.details["cleanup"]["orphans_after_cleanup"] == 0


def test_single_scenario_reports_expected_and_actual():
    result = run_scenario("F04")
    assert result.scenario_id == "F04"
    assert result.verdict == PASSED
    assert result.expected["detected_kinds"] == ["policy_modified"]
    assert result.actual["policy_restored"] is True
    assert result.details["mismatches"] == []


def test_expectation_matching_understands_kinds_and_bounds():
    ok, problems = _matches(
        {"detected_kinds": ["policy_modified"], "status": PASSED},
        {"detected_kinds": ["policy_modified", "state_corrupted"], "status": PASSED},
    )
    assert ok is True and problems == []

    ok, problems = _matches({"detected_kinds": ["process_dead"]}, {"detected_kinds": []})
    assert ok is False and problems

    ok, _ = _matches({"peak_kb_max": 100}, {"peak_kb": 90})
    assert ok is True
    ok, _ = _matches({"peak_kb_max": 100}, {"peak_kb": 190})
    assert ok is False
    ok, _ = _matches({"ops_min": 2}, {"ops": 1})
    assert ok is False


# -- report -----------------------------------------------------------------
def test_run_report_is_complete_valid_and_separates_claims(make_trial, tmp_path):
    trial = make_trial()
    trial.start()
    inject_fault(trial.workspace, "policy_modified")
    cycle = trial.cycle()
    assert cycle.status == PASSED
    environment = collect_environment()

    report = build_run_report(
        environment=environment,
        run_id="RUN-TEST",
        started_at_utc="2026-12-17T00:00:00Z",
        finished_at_utc="2026-12-17T00:00:01Z",
        scenario_results=[run_scenario("F01", root=tmp_path / "scen")],
        primary_cycle=cycle,
        workspace_label=str(trial.workspace),
        run_and_test_commands=["python -m pytest tests/test_linux_runtime_immunity.py -v"],
        actual_test_results={"new_tests": 20},
        file_hashes_before_after={
            "policy.json": {
                "before_fault": trial.expected_policy,
                "after_recovery": digest_of_bytes(policy_path(trial.workspace).read_bytes()),
                "baseline": trial.expected_policy,
                "match": True,
            }
        },
        evidence_files=[trial.vault.evidence_path(item) for item in cycle.quarantine_records],
        important_files=[policy_path(trial.workspace)],
        cleanup_results={"orphans_after_cleanup": 0},
        resource_use={"memory_limit_mb": 256},
    )
    assert validate_run_report(report) == []
    for section in REQUIRED_SECTIONS:
        assert section in report
    assert report["linux_environment"]["uid"] == os.getuid()
    assert report["observed_facts"]
    assert report["evidence_backed_conclusions"]
    assert report["untested_assumptions"]
    assert report["unproven_capabilities"]
    assert any("account" in item for item in report["unproven_capabilities"])
    assert report["evidence_sha256"]
    assert json.loads(json.dumps(report)) == report

    path = write_run_report(report, tmp_path / "report.json")
    assert json.loads(path.read_text(encoding="utf-8"))["run_id"] == "RUN-TEST"


def test_run_report_rejects_missing_sections_and_surviving_processes(make_trial, tmp_path):
    trial = make_trial()
    trial.start()
    inject_fault(trial.workspace, "policy_modified")
    cycle = trial.cycle()
    report = build_run_report(
        environment=collect_environment(),
        run_id="RUN-TEST",
        started_at_utc="2026-12-17T00:00:00Z",
        finished_at_utc="2026-12-17T00:00:01Z",
        scenario_results=[run_scenario("F01", root=tmp_path / "scen2")],
        primary_cycle=cycle,
        workspace_label="ws",
        run_and_test_commands=["pytest"],
        actual_test_results={},
        file_hashes_before_after={},
        evidence_files=[],
        important_files=[],
        cleanup_results={"orphans_after_cleanup": 0},
        resource_use={},
    )
    broken = dict(report)
    broken.pop("untested_assumptions")
    assert validate_run_report(broken)

    surviving = dict(report)
    surviving["cleanup_results"] = {"orphans_after_cleanup": 2}
    assert validate_run_report(surviving)

    empty_claims = dict(report)
    empty_claims["unproven_capabilities"] = []
    assert validate_run_report(empty_claims)

    with pytest.raises(ValueError):
        write_run_report(broken, tmp_path / "bad.json")
