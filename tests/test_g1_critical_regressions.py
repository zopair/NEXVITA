"""Regression tests for Generation 1 H20, H18, and heartbeat observation semantics."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import signal
import sys

from nexvita_immune.runtime_agent import agent_dir, create_agent_files, heartbeat_path
from nexvita_immune.runtime_baseline import build_golden_baseline
from nexvita_immune.runtime_health import observe_health
from nexvita_immune.runtime_quarantine import QuarantineVault
from nexvita_immune.runtime_supervisor import (
    AgentSpec,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
)


ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_h20_health_observation_failure_enters_full_recovery_path(tmp_path, monkeypatch):
    import nexvita_immune.runtime_process_immunity as immunity

    workspace = tmp_path / "h20-gap"
    workspace.mkdir()
    create_agent_files(workspace)
    baseline = build_golden_baseline(
        agent_dir(workspace), ["policy.json", "state.json"], workspace / "clean-copy"
    )
    supervisor = ProcessSupervisor(
        AgentSpec(workspace=workspace, run_id="h20-regression", interval_ms=30),
        guard=RestartGuard(RestartPolicy(max_attempts=3)),
    )
    vault = QuarantineVault(workspace / "quarantine")
    start = supervisor.start()
    assert start.started, start.detail

    original_observe = immunity.observe_health
    first_observation = True
    initial_health = {}

    def kill_between_detection_and_health(**kwargs):
        nonlocal first_observation
        if first_observation:
            first_observation = False
            os.kill(start.identity.pid, signal.SIGKILL)
            supervisor.process.wait(timeout=3)
        result = original_observe(**kwargs)
        if not initial_health:
            initial_health.update(result.checks)
        return result

    monkeypatch.setattr(immunity, "observe_health", kill_between_detection_and_health)
    try:
        result = immunity.run_runtime_immunity_cycle(
            workspace=workspace,
            supervisor=supervisor,
            baseline=baseline,
            vault=vault,
            incident_id="INC-H20-REGRESSION",
            observation_seconds=0.25,
            stall_threshold_s=0.5,
        )

        assert initial_health["process_identity_alive"] is False
        assert (
            initial_health["process_identity_alive"] is False
            or initial_health["healthy_flag_set"] is False
        )
        assert result.detection.alarm is True
        assert "process_dead" in result.detection.kinds()
        assert result.process_evidence_path
        assert result.evidence_chain_intact is True
        assert result.containment is not None and result.containment.contained is True
        assert result.restart is not None and result.restart["started"] is True
        assert result.health is not None and result.health.passed is True

        host_scenarios = _load_module(
            "nexvita_host_scenarios_regression",
            ROOT / "experiments" / "linux-host" / "host_scenarios.py",
        )
        emitted = []
        context = host_scenarios.TrialContext(
            scenario_id="H20",
            trial_id="H20-REGRESSION",
            workspace=workspace,
            run_id="h20-regression",
            emit=lambda stage, data: emitted.append((stage, data)),
        )
        host_scenarios._emit_cycle_events(context, result, "INC-H20-REGRESSION")
        assert [stage for stage, _ in emitted] == [
            "detect", "evidence", "contain", "restore",
            "verify_state", "restart", "health", "verdict",
        ]
    finally:
        supervisor.stop()


def test_h18_incident_records_keep_incident_and_trial_results_separate():
    run_experiment = _load_module(
        "nexvita_run_experiment_regression",
        ROOT / "experiments" / "linux-host" / "run_experiment.py",
    )
    event_log = []
    stages = ("detect", "evidence", "contain", "restore", "verify_state", "restart", "health", "verdict")
    statuses = ("PASSED", "PASSED", "FAILED")
    sequence = 1
    for index, status in enumerate(statuses, start=1):
        incident_id = f"INC-H18-T001-r{index}"
        for stage in stages:
            if stage == "verdict":
                data = {"status": status, "checks": {}, "failures": [], "timings_ms": {"restart_ms": index}}
            elif stage == "health":
                data = {
                    "passed": status == "PASSED",
                    "checks": {"heartbeat_advancing": status == "PASSED"},
                    "samples": [{"sequence": index}],
                }
            elif stage == "restart":
                data = {"attempts": [{"attempt": index, "incident_id": incident_id}]}
            else:
                data = {}
            event_log.append({
                "seq": sequence,
                "event": stage,
                "trial_id": "H18-T001",
                "scenario_id": "H18",
                "incident_id": incident_id,
                "data": data,
            })
            sequence += 1

    incidents = run_experiment._incidents_from_events(
        event_log,
        [{"trial_id": "H18-T001", "final_result": "FAILED", "restart_attempt_list": []}],
        "LINUX_HOST",
    )

    assert [item["incident_status"] for item in incidents] == list(statuses)
    assert [item["trial_final_result"] for item in incidents] == ["FAILED"] * 3
    assert all("status" not in item and "final_result" not in item for item in incidents)
    assert [item["health"]["passed"] for item in incidents] == [True, True, False]

    heartbeats = run_experiment._heartbeats_from_events(
        event_log, [{"trial_id": "H18-T001", "heartbeat_samples": [{"sequence": 99}]}]
    )
    assert [item["samples"][0]["sequence"] for item in heartbeats] == [1, 2, 3]

    recoveries = run_experiment._recoveries_from_events(
        event_log, [{"trial_id": "H18-T001", "final_result": "FAILED", "restart_attempt_list": []}]
    )
    assert [item["incident_status"] for item in recoveries] == list(statuses)
    assert [item["trial_final_result"] for item in recoveries] == ["FAILED"] * 3
    assert [item["verified"] for item in recoveries] == [True, True, False]


def test_verifier_detects_incident_trial_attribution_mismatch(tmp_path):
    from nexvita_evidence_verify import BundleVerifier

    (tmp_path / "incident-records.json").write_text(
        __import__("json").dumps({
            "incidents": [
                {
                    "incident_id": "INC-H18-T001-r1",
                    "trial_id": "H18-T001",
                    "incident_status": "PASSED",
                    "trial_final_result": "PASSED",
                }
            ]
        }),
        encoding="utf-8",
    )
    verifier = BundleVerifier(tmp_path)
    verifier.events = [
        {
            "event": "verdict",
            "trial_id": "H18-T001",
            "incident_id": "INC-H18-T001-r1",
            "data": {"status": "PASSED"},
        },
        {
            "event": "trial_verdict",
            "trial_id": "H18-T001",
            "incident_id": None,
            "data": {"trial_final_result": "FAILED"},
        },
    ]

    verifier.check_incidents()

    attribution = [item for item in verifier.checks if item.name == "incident_trial_attribution_consistent"]
    assert len(attribution) == 1
    assert attribution[0].passed is False
    assert "trial_final_result" in attribution[0].detail


def test_verifier_accepts_successful_incidents_inside_failed_parent_trial(tmp_path):
    from nexvita_evidence_verify import BundleVerifier

    (tmp_path / "incident-records.json").write_text(
        __import__("json").dumps({
            "incidents": [
                {
                    "incident_id": "INC-H18-T001-r1",
                    "trial_id": "H18-T001",
                    "incident_status": "PASSED",
                    "trial_final_result": "FAILED",
                },
                {
                    "incident_id": "INC-H18-T001-r2",
                    "trial_id": "H18-T001",
                    "incident_status": "PASSED",
                    "trial_final_result": "FAILED",
                },
            ]
        }),
        encoding="utf-8",
    )
    verifier = BundleVerifier(tmp_path)
    verifier.events = [
        {
            "event": "verdict",
            "trial_id": "H18-T001",
            "incident_id": "INC-H18-T001-r1",
            "data": {"status": "PASSED"},
        },
        {
            "event": "verdict",
            "trial_id": "H18-T001",
            "incident_id": "INC-H18-T001-r2",
            "data": {"status": "PASSED"},
        },
        {
            "event": "trial_verdict",
            "trial_id": "H18-T001",
            "incident_id": None,
            "data": {"trial_final_result": "FAILED"},
        },
    ]

    verifier.check_incidents()

    attribution = [item for item in verifier.checks if item.name == "incident_trial_attribution_consistent"]
    assert len(attribution) == 1
    assert attribution[0].passed is True


def test_heartbeat_advancement_uses_the_startup_baseline(tmp_path):
    workspace = tmp_path / "heartbeat-baseline"
    workspace.mkdir()
    create_agent_files(workspace)
    supervisor = ProcessSupervisor(
        AgentSpec(workspace=workspace, run_id="heartbeat-baseline", interval_ms=30)
    )
    start = supervisor.start()
    assert start.started and start.heartbeat
    identity = start.identity
    supervisor.stop()

    # The process made progress after its startup heartbeat but before the
    # health observer's first poll. The observer must not discard that progress.
    payload = dict(start.heartbeat)
    payload["sequence"] = 5
    heartbeat_path(workspace).write_text(json.dumps(payload), encoding="utf-8")

    result = observe_health(
        heartbeat_file=heartbeat_path(workspace),
        expected_run_id=identity.run_id,
        expected_policy_sha256=payload["policy_sha256"],
        identity=identity,
        identity_alive=lambda: True,
        observation_seconds=0.08,
        sample_interval_s=0.01,
        stall_threshold_s=1.0,
        baseline_sequence=1,
        health_check=lambda: (True, {"test": "passed"}),
    )

    assert result.checks["heartbeat_advancing"] is True
    assert result.passed is True
    assert result.health_check_detail["heartbeat_baseline_sequence"] == 1
    assert result.health_check_detail["heartbeat_last_sequence"] == 5
    assert result.health_check_detail["heartbeat_sequence_advance"] == 4


def test_neutral_receipt_schema_is_proposal_only_and_separates_evidence_domains():
    schema_path = ROOT / "schemas" / "neutral-execution-receipt.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["properties"]["contract_status"]["const"] == "proposal_only"
    required = set(schema["required"])
    assert {"proposed_action", "decision", "executor_invocation", "functional_verification", "evidence", "integrity"} <= required
    assert set(schema["properties"]["decision"]["properties"]["outcome"]["enum"]) == {
        "allow", "probe", "abstention"
    }
    evidence = schema["properties"]["evidence"]["properties"]
    assert {"source_evidence", "caller_context"} == set(evidence)
    integrity = schema["properties"]["integrity"]["properties"]
    assert {"local_digest", "external_anchor"} == set(integrity)
    assert "nexvita_evidence_verify" not in schema_path.read_text(encoding="utf-8")
