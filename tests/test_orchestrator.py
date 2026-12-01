import pytest

from nexvita_orchestrator import OrchestrationError, build_orchestration_plan


def request(task_type, risk_tier="low"):
    return {
        "request_id": "REQ-001",
        "task_type": task_type,
        "risk_tier": risk_tier,
        "requested_permissions": [],
    }


def report(passed=True):
    return {"passed": passed, "report_sha256": "a" * 64}


def test_research_routes_to_creative_zone_without_execution():
    result = build_orchestration_plan(request("research"), {})

    assert result["zone"] == "creative"
    assert result["decision"] == "creative_workflow"
    assert result["blockers"] == []
    assert result["execution_permitted"] is False


def test_experiment_requires_sandbox_and_synthetic_data_gates():
    result = build_orchestration_plan(
        request("experiment"), {"sandbox": report(), "data_boundary": report(False)}
    )

    assert result["decision"] == "blocked"
    assert "data_boundary_not_passed" in result["blockers"]
    assert result["execution_permitted"] is False


def test_experiment_with_all_gates_only_produces_sandbox_plan():
    result = build_orchestration_plan(
        request("experiment"), {"sandbox": report(), "data_boundary": report()}
    )

    assert result["decision"] == "sandbox_plan_ready"
    assert result["zone"] == "experiment"
    assert result["execution_permitted"] is False


def _capability_gates(iibe_decision="balanced"):
    return {
        "contract": report(),
        "immune_readiness": report(),
        "iibe": {"decision": iibe_decision, "report_sha256": "b" * 64},
        "independent_review": {"approved": True, "report_sha256": "c" * 64},
        "promotion_review": {"authorized": True, "report_sha256": "d" * 64},
    }


def test_capability_change_requires_all_independent_gates_and_stays_review_only():
    result = build_orchestration_plan(request("capability_change", "high"), _capability_gates())

    assert result["decision"] == "protected_review_ready"
    assert result["zone"] == "protected_review"
    assert result["execution_permitted"] is False
    assert result["permission_changes_permitted"] is False


def test_capability_change_cannot_bypass_immune_balance_or_missing_approval():
    gates = _capability_gates(iibe_decision="immunity_first")
    gates["promotion_review"]["authorized"] = False
    result = build_orchestration_plan(request("capability_change"), gates)

    assert result["decision"] == "blocked"
    assert "iibe_not_balanced" in result["blockers"]
    assert "promotion_review_not_authorized" in result["blockers"]


def test_recovery_requires_immune_evidence_rollback_and_history_gates():
    gates = {
        "immune_gate": report(),
        "evidence_preserved": report(),
        "rollback_ready": report(False),
        "history_integrity": report(),
    }
    result = build_orchestration_plan(request("recovery"), gates)

    assert result["decision"] == "blocked"
    assert "rollback_ready_not_passed" in result["blockers"]
    assert result["execution_permitted"] is False


def test_orchestration_plan_digest_binds_gate_reports_and_rejects_unknown_gates():
    first = build_orchestration_plan(request("experiment"), {"sandbox": report(), "data_boundary": report()})
    second = build_orchestration_plan(request("experiment"), {"sandbox": report(False), "data_boundary": report()})
    assert first["plan_sha256"] != second["plan_sha256"]

    with pytest.raises(OrchestrationError, match="unknown gate"):
        build_orchestration_plan(request("research"), {"promotion": report()})


def test_recovery_plan_ready_only_when_all_safety_gates_pass():
    gates = {
        "immune_gate": report(),
        "evidence_preserved": report(),
        "rollback_ready": report(),
        "history_integrity": report(),
    }
    result = build_orchestration_plan(request("recovery"), gates)
    assert result["decision"] == "recovery_simulation_ready"
    assert result["execution_permitted"] is False


def test_orchestrator_rejects_invalid_report_digest_and_duplicate_permissions():
    bad = {"passed": True, "report_sha256": "pending"}
    with pytest.raises(OrchestrationError, match="SHA-256"):
        build_orchestration_plan(request("experiment"), {"sandbox": bad})

    permission = {"action": "read", "resource_scope": "synthetic"}
    req = {**request("research"), "requested_permissions": [permission, permission]}
    with pytest.raises(OrchestrationError, match="unique"):
        build_orchestration_plan(req, {})
