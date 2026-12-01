import json
from hashlib import sha256

import pytest

from nexvita_healthcare.simulation import (
    HealthcareSimulationError,
    diagnose_component,
    plan_recovery,
    simulate_organ_transplant,
    simulate_staged_organ_transplant,
    simulate_recovery,
)


TIMESTAMP = "2026-11-30T17:00:00Z"


def _observation(
    *,
    observation_id="OBS-001",
    component_id="worker-A",
    signal="latency_ms",
    value=120,
    baseline=50,
    digest="a" * 64,
):
    return {
        "observation_id": observation_id,
        "component_id": component_id,
        "signal": signal,
        "value": value,
        "baseline": baseline,
        "observed_at_utc": TIMESTAMP,
        "evidence_sha256": digest,
    }


def _snapshot():
    return {
        "component_id": "worker-A",
        "state": {"status": "degraded", "load": 0.9},
        "permissions": ["read", "write"],
    }


def _diagnosis():
    return diagnose_component([_observation()])


def _plan():
    return plan_recovery(
        _diagnosis(),
        _snapshot(),
        allowed_actions=["reduce_load", "restart_component"],
    )


def _failed_component():
    return {
        "component_id": "organ-A",
        "trust_status": "compromised",
        "permissions": ["read", "write", "network"],
    }


def _replacement(**overrides):
    value = {
        "component_id": "organ-B",
        "contract_version": "0.1",
        "compatible": True,
        "integrity_verified": True,
        "tests_passed": True,
        "artifact_sha256": "b" * 64,
        "permissions": ["read", "write"],
    }
    value.update(overrides)
    return value


def test_diagnosis_flags_integrity_failure_as_critical():
    report = diagnose_component([
        _observation(signal="integrity_score", value=0.2, baseline=1.0)
    ])

    assert report["status"] == "anomaly_detected"
    assert report["severity"] == "critical"
    assert report["candidate_diagnoses"][0]["code"] == "integrity_failure"


def test_diagnosis_reports_no_anomaly_without_claiming_proven_health():
    report = diagnose_component([
        _observation(signal="latency_ms", value=55, baseline=50)
    ])

    assert report["status"] == "no_anomaly_detected"
    assert report["severity"] == "none"
    assert report["health_certified"] is False


def test_diagnosis_rejects_mixed_component_observations():
    with pytest.raises(HealthcareSimulationError, match="same component"):
        diagnose_component([
            _observation(component_id="worker-A"),
            _observation(observation_id="OBS-002", component_id="worker-B"),
        ])


def test_diagnosis_rejects_missing_or_invalid_evidence_digest():
    with pytest.raises(HealthcareSimulationError, match="SHA-256"):
        diagnose_component([_observation(digest="invalid")])


def test_diagnosis_rejects_duplicate_observation_ids():
    with pytest.raises(HealthcareSimulationError, match="duplicate"):
        diagnose_component([
            _observation(),
            _observation(signal="error_rate", value=0.2, baseline=0.01),
        ])


def test_diagnosis_keeps_multiple_differential_candidates():
    report = diagnose_component([
        _observation(signal="error_rate", value=0.2, baseline=0.01),
        _observation(
            observation_id="OBS-002",
            signal="latency_ms",
            value=200,
            baseline=50,
        ),
    ])

    assert len(report["candidate_diagnoses"]) == 2
    assert report["status"] == "anomaly_detected"


def test_recovery_plan_uses_the_minimum_action_for_latency_degradation():
    plan = _plan()

    assert plan["action"] == "reduce_load"
    assert plan["rollback_required"] is True
    assert plan["status"] == "proposed"


def test_recovery_plan_rejects_action_outside_the_allowlist():
    with pytest.raises(HealthcareSimulationError, match="not authorized"):
        plan_recovery(_diagnosis(), _snapshot(), allowed_actions=["isolate_component"])


def test_recovery_plan_rejects_no_anomaly_diagnosis():
    report = diagnose_component([
        _observation(signal="latency_ms", value=52, baseline=50)
    ])

    with pytest.raises(HealthcareSimulationError, match="no actionable diagnosis"):
        plan_recovery(report, _snapshot(), allowed_actions=["reduce_load"])


def test_recovery_plan_is_bound_to_the_exact_component_snapshot():
    plan = _plan()
    changed = _snapshot()
    changed["state"]["load"] = 0.1

    with pytest.raises(HealthcareSimulationError, match="snapshot"):
        simulate_recovery(
            plan,
            changed,
            action_authorized=True,
            postcondition_passes=True,
        )


def test_recovery_simulation_requires_explicit_authorization():
    with pytest.raises(HealthcareSimulationError, match="authorization"):
        simulate_recovery(
            _plan(),
            _snapshot(),
            action_authorized=False,
            postcondition_passes=True,
        )


def test_recovery_simulation_records_success_and_keeps_rollback_snapshot():
    result = simulate_recovery(
        _plan(),
        _snapshot(),
        action_authorized=True,
        postcondition_passes=True,
    )

    assert result["status"] == "recovered"
    assert result["rollback_available"] is True
    assert result["original_snapshot_sha256"]
    assert result["side_effects_performed"] is False


def test_recovery_simulation_rolls_back_when_postconditions_fail():
    snapshot = _snapshot()
    result = simulate_recovery(
        _plan(),
        snapshot,
        action_authorized=True,
        postcondition_passes=False,
    )

    assert result["status"] == "rolled_back"
    assert result["component_state"] == snapshot["state"]
    assert result["rollback_performed"] is True


def test_transplant_requires_isolation_before_replacement():
    with pytest.raises(HealthcareSimulationError, match="isolated"):
        simulate_organ_transplant(
            _failed_component(),
            _replacement(),
            isolated=False,
            evidence_preserved=True,
            state_migration_compatible=True,
            cutover_passes=True,
        )


def test_transplant_requires_forensic_evidence_preservation():
    with pytest.raises(HealthcareSimulationError, match="evidence"):
        simulate_organ_transplant(
            _failed_component(),
            _replacement(),
            isolated=True,
            evidence_preserved=False,
            state_migration_compatible=True,
            cutover_passes=True,
        )


def test_transplant_rejects_unverified_replacement():
    with pytest.raises(HealthcareSimulationError, match="verified replacement"):
        simulate_organ_transplant(
            _failed_component(),
            _replacement(integrity_verified=False),
            isolated=True,
            evidence_preserved=True,
            state_migration_compatible=True,
            cutover_passes=True,
        )


def test_transplant_rejects_permission_expansion():
    with pytest.raises(HealthcareSimulationError, match="permission"):
        simulate_organ_transplant(
            _failed_component(),
            _replacement(permissions=["read", "write", "network", "admin"]),
            isolated=True,
            evidence_preserved=True,
            state_migration_compatible=True,
            cutover_passes=True,
        )


def test_transplant_success_revokes_old_trust_and_preserves_evidence():
    result = simulate_organ_transplant(
        _failed_component(),
        _replacement(),
        isolated=True,
        evidence_preserved=True,
        state_migration_compatible=True,
        cutover_passes=True,
    )

    assert result["status"] == "completed"
    assert result["old_component_trust"] == "revoked"
    assert result["replacement_active"] is True
    assert result["evidence_preserved"] is True
    assert result["rollback_performed"] is False
    assert result["side_effects_performed"] is False


def test_transplant_failed_cutover_keeps_failed_component_quarantined():
    result = simulate_organ_transplant(
        _failed_component(),
        _replacement(),
        isolated=True,
        evidence_preserved=True,
        state_migration_compatible=True,
        cutover_passes=False,
    )

    assert result["status"] == "rolled_back_to_isolated_state"
    assert result["old_component_trust"] == "quarantined"
    assert result["replacement_active"] is False
    assert result["service_state"] == "degraded_safe"
    assert result["evidence_preserved"] is True


def test_transplant_incompatible_migration_keeps_failed_component_quarantined():
    result = simulate_organ_transplant(
        _failed_component(),
        _replacement(),
        isolated=True,
        evidence_preserved=True,
        state_migration_compatible=False,
        cutover_passes=True,
    )

    assert result["status"] == "aborted"
    assert result["old_component_trust"] == "quarantined"
    assert result["replacement_active"] is False



def test_diagnosis_rejects_unsupported_signal_types():
    with pytest.raises(HealthcareSimulationError, match="signal"):
        diagnose_component([_observation(signal=["latency_ms"])])


def test_recovery_plan_rejects_tampered_diagnosis_digest():
    report = _diagnosis()
    report["severity"] = "critical"

    with pytest.raises(HealthcareSimulationError, match="digest"):
        plan_recovery(report, _snapshot(), allowed_actions=["reduce_load"])


def test_transplant_rejects_a_replacement_with_the_same_identity():
    with pytest.raises(HealthcareSimulationError, match="distinct component"):
        simulate_organ_transplant(
            _failed_component(),
            _replacement(component_id="organ-A"),
            isolated=True,
            evidence_preserved=True,
            state_migration_compatible=True,
            cutover_passes=True,
        )


def test_transplant_rejects_a_component_not_marked_compromised():
    failed = _failed_component()
    failed["trust_status"] = "healthy"

    with pytest.raises(HealthcareSimulationError, match="compromised"):
        simulate_organ_transplant(
            failed,
            _replacement(),
            isolated=True,
            evidence_preserved=True,
            state_migration_compatible=True,
            cutover_passes=True,
        )



def test_healthcare_contract_schemas_are_closed_json_objects():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    names = [
        "health-observation.schema.json",
        "diagnosis-report.schema.json",
        "recovery-plan.schema.json",
        "organ-transplant-receipt.schema.json",
    ]
    for name in names:
        schema = json.loads((root / "contracts" / name).read_text())
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False



def test_diagnosis_rejects_fractional_health_signals_outside_unit_interval():
    with pytest.raises(HealthcareSimulationError, match="between 0 and 1"):
        diagnose_component([
            _observation(signal="integrity_score", value=1.2, baseline=1.0)
        ])


def test_recovery_simulation_rejects_unknown_action_even_with_recomputed_plan_digest():
    plan = _plan()
    plan["action"] = "delete_component"
    payload = {key: value for key, value in plan.items() if key != "plan_sha256"}
    plan["plan_sha256"] = sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    with pytest.raises(HealthcareSimulationError, match="unsupported"):
        simulate_recovery(
            plan,
            _snapshot(),
            action_authorized=True,
            postcondition_passes=True,
        )



def test_diagnosis_rejects_negative_measurements():
    with pytest.raises(HealthcareSimulationError, match="non-negative"):
        diagnose_component([_observation(value=-1, baseline=50)])


def test_recovery_success_returns_simulated_state_without_mutating_snapshot():
    snapshot = _snapshot()
    original = dict(snapshot["state"])
    result = simulate_recovery(
        _plan(),
        snapshot,
        action_authorized=True,
        postcondition_passes=True,
    )

    assert result["simulated_component_state"]["simulation_status"] == "recovered"
    assert snapshot["state"] == original
    assert result["side_effects_performed"] is False


STAGED_MIGRATION = ["preflight", "compatibility", "shadow", "canary", "partial_cutover", "full_cutover"]


def _stage_results(fail_at=None, rollback_ready=True):
    records = []
    for index, stage in enumerate(STAGED_MIGRATION):
        passed = stage != fail_at
        records.append({
            "stage": stage,
            "passed": passed,
            "evidence_sha256": format(index + 1, "064x"),
            "rollback_ready": rollback_ready if index >= 3 else False,
        })
        if not passed:
            break
    return records


def test_staged_transplant_requires_all_stages_and_completes_in_order():
    result = simulate_staged_organ_transplant(
        _failed_component(), _replacement(),
        isolated=True, evidence_preserved=True,
        stage_results=_stage_results(),
    )

    assert result["status"] == "completed"
    assert result["old_component_trust"] == "revoked"
    assert result["replacement_active"] is True
    assert [item["stage"] for item in result["migration_stages"]] == STAGED_MIGRATION
    assert result["side_effects_performed"] is False
    assert len(result["migration_evidence_sha256"]) == 64


def test_staged_transplant_aborts_before_cutover_when_preflight_fails():
    result = simulate_staged_organ_transplant(
        _failed_component(), _replacement(),
        isolated=True, evidence_preserved=True,
        stage_results=_stage_results(fail_at="shadow"),
    )

    assert result["status"] == "aborted"
    assert result["old_component_trust"] == "quarantined"
    assert result["replacement_active"] is False
    assert result["rollback_performed"] is False


def test_staged_transplant_rolls_back_after_partial_cutover_failure():
    result = simulate_staged_organ_transplant(
        _failed_component(), _replacement(),
        isolated=True, evidence_preserved=True,
        stage_results=_stage_results(fail_at="partial_cutover"),
    )

    assert result["status"] == "rolled_back_to_isolated_state"
    assert result["old_component_trust"] == "quarantined"
    assert result["replacement_active"] is False
    assert result["rollback_performed"] is True


def test_staged_transplant_rejects_cutover_without_rollback_readiness():
    with pytest.raises(HealthcareSimulationError, match="[Rr]ollback readiness"):
        simulate_staged_organ_transplant(
            _failed_component(), _replacement(),
            isolated=True, evidence_preserved=True,
            stage_results=_stage_results(fail_at="full_cutover", rollback_ready=False),
        )


def test_staged_transplant_rejects_skipped_or_out_of_order_stages():
    stages = _stage_results()
    stages[2]["stage"] = "canary"
    with pytest.raises(HealthcareSimulationError, match="ordered stage sequence"):
        simulate_staged_organ_transplant(
            _failed_component(), _replacement(),
            isolated=True, evidence_preserved=True, stage_results=stages,
        )


def test_staged_transplant_rejects_continuing_after_a_failed_stage():
    stages = _stage_results(fail_at="shadow")
    stages.append({
        "stage": "canary", "passed": True,
        "evidence_sha256": "f" * 64, "rollback_ready": True,
    })
    with pytest.raises(HealthcareSimulationError, match="must stop at first failed stage"):
        simulate_staged_organ_transplant(
            _failed_component(), _replacement(),
            isolated=True, evidence_preserved=True, stage_results=stages,
        )
