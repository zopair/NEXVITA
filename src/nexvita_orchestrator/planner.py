"""Pure workflow planner for the NEXVITA unified orchestrator.

The planner routes work and records gate evidence. It never executes tasks,
grants permissions, activates modules, or overrides immune/governance controls.
"""
from __future__ import annotations

from hashlib import sha256
import json
import re
from typing import Any


class OrchestrationError(ValueError):
    """Raised when a work request or gate report violates its contract."""


_HEX_64 = re.compile(r"^[0-9a-f]{64}$")
_TASK_TYPES = {"research", "experiment", "capability_change", "recovery"}
_RISK_TIERS = {"low", "medium", "high", "critical"}
_GATE_FIELDS = {
    "experiment": {"sandbox", "data_boundary"},
    "capability_change": {
        "contract", "immune_readiness", "iibe", "independent_review", "promotion_review"
    },
    "recovery": {
        "immune_gate", "evidence_preserved", "rollback_ready", "history_integrity"
    },
}
_STEPS = {
    "research": ["explore", "record_sources", "form_hypothesis"],
    "experiment": ["prepare_sandbox", "run_synthetic_experiment", "record_results", "archive_or_rollback"],
    "capability_change": [
        "contract_validation", "immune_readiness", "iibe_balance",
        "independent_review", "promotion_review", "human_release_decision"
    ],
    "recovery": [
        "preserve_evidence", "isolate_component", "validate_replacement",
        "stage_cutover", "verify_health", "rollback_on_failure"
    ],
}


def _digest(payload: dict[str, Any]) -> str:
    try:
        encoded = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise OrchestrationError("Orchestration payload must be finite JSON data") from exc
    return sha256(encoded).hexdigest()


def _validate_report(report: Any, expected_fields: set[str], gate: str) -> dict[str, Any]:
    if not isinstance(report, dict) or set(report) != expected_fields:
        raise OrchestrationError(f"{gate} report fields do not match its contract")
    digest = report.get("report_sha256")
    if not isinstance(digest, str) or not _HEX_64.fullmatch(digest):
        raise OrchestrationError(f"{gate} report requires a lowercase SHA-256 digest")
    return dict(report)


def build_orchestration_plan(
    request: dict[str, Any],
    gate_reports: dict[str, Any],
) -> dict[str, Any]:
    """Build a deterministic, non-executing workflow plan from declared gate reports."""
    if not isinstance(request, dict) or set(request) != {
        "request_id", "task_type", "risk_tier", "requested_permissions"
    }:
        raise OrchestrationError("request fields must match the orchestration contract exactly")
    request_id = request["request_id"]
    task_type = request["task_type"]
    risk_tier = request["risk_tier"]
    if not isinstance(request_id, str) or not request_id.strip() or request_id != request_id.strip():
        raise OrchestrationError("request_id must be a non-empty trimmed string")
    if not isinstance(task_type, str) or task_type not in _TASK_TYPES:
        raise OrchestrationError("task_type is unsupported")
    if not isinstance(risk_tier, str) or risk_tier not in _RISK_TIERS:
        raise OrchestrationError("risk_tier is unsupported")
    permissions = request["requested_permissions"]
    if not isinstance(permissions, list):
        raise OrchestrationError("requested_permissions must be a list")
    normalized_permissions = []
    for permission in permissions:
        if not isinstance(permission, dict) or set(permission) != {"action", "resource_scope"}:
            raise OrchestrationError("Each requested permission must contain action and resource_scope")
        action = permission["action"]
        scope = permission["resource_scope"]
        if any(not isinstance(value, str) or not value.strip() or value != value.strip() for value in (action, scope)):
            raise OrchestrationError("Permission action and resource_scope must be non-empty trimmed strings")
        normalized_permissions.append({"action": action, "resource_scope": scope})
    permission_keys = [(item["action"], item["resource_scope"]) for item in normalized_permissions]
    if len(permission_keys) != len(set(permission_keys)):
        raise OrchestrationError("requested_permissions must be unique")

    if not isinstance(gate_reports, dict):
        raise OrchestrationError("gate_reports must be an object")
    expected_gates = _GATE_FIELDS.get(task_type, set())
    unknown = set(gate_reports) - expected_gates
    if unknown:
        raise OrchestrationError("unknown gate report(s): " + ", ".join(sorted(unknown)))

    blockers: list[str] = []
    normalized_gates: dict[str, dict[str, Any]] = {}
    if task_type == "experiment":
        for gate in ("sandbox", "data_boundary"):
            if gate not in gate_reports:
                blockers.append(f"{gate}_report_missing")
                continue
            normalized_gates[gate] = _validate_report(
                gate_reports[gate], {"passed", "report_sha256"}, gate
            )
            if not isinstance(normalized_gates[gate]["passed"], bool):
                raise OrchestrationError(f"{gate} passed must be a boolean")
            if not normalized_gates[gate]["passed"]:
                blockers.append(f"{gate}_not_passed")

    elif task_type == "recovery":
        for gate in ("immune_gate", "evidence_preserved", "rollback_ready", "history_integrity"):
            if gate not in gate_reports:
                blockers.append(f"{gate}_report_missing")
                continue
            normalized_gates[gate] = _validate_report(
                gate_reports[gate], {"passed", "report_sha256"}, gate
            )
            if not isinstance(normalized_gates[gate]["passed"], bool):
                raise OrchestrationError(f"{gate} passed must be a boolean")
            if not normalized_gates[gate]["passed"]:
                blockers.append(f"{gate}_not_passed")

    elif task_type == "capability_change":
        for gate in ("contract", "immune_readiness"):
            if gate not in gate_reports:
                blockers.append(f"{gate}_report_missing")
                continue
            normalized_gates[gate] = _validate_report(
                gate_reports[gate], {"passed", "report_sha256"}, gate
            )
            if not isinstance(normalized_gates[gate]["passed"], bool):
                raise OrchestrationError(f"{gate} passed must be a boolean")
            if not normalized_gates[gate]["passed"]:
                blockers.append(f"{gate}_not_passed")

        if "iibe" not in gate_reports:
            blockers.append("iibe_report_missing")
        else:
            iibe = _validate_report(
                gate_reports["iibe"],
                {"decision", "report_sha256"},
                "iibe",
            )
            if not isinstance(iibe["decision"], str) or iibe["decision"] not in {
                "balanced", "insufficient_evidence", "immunity_first",
                "calibrate_false_positives", "restricted_novelty"
            }:
                raise OrchestrationError("iibe decision is unsupported")
            normalized_gates["iibe"] = iibe
            if iibe["decision"] != "balanced":
                blockers.append("iibe_not_balanced")

        for gate, field, blocker in (
            ("independent_review", "approved", "independent_review_not_approved"),
            ("promotion_review", "authorized", "promotion_review_not_authorized"),
        ):
            if gate not in gate_reports:
                blockers.append(f"{gate}_report_missing")
                continue
            normalized_gates[gate] = _validate_report(
                gate_reports[gate], {field, "report_sha256"}, gate
            )
            if not isinstance(normalized_gates[gate][field], bool):
                raise OrchestrationError(f"{gate} {field} must be a boolean")
            if not normalized_gates[gate][field]:
                blockers.append(blocker)

    if task_type == "research":
        zone = "creative"
        decision = "creative_workflow"
    elif task_type == "experiment":
        zone = "experiment"
        decision = "sandbox_plan_ready" if not blockers else "blocked"
    elif task_type == "recovery":
        zone = "experiment"
        decision = "recovery_simulation_ready" if not blockers else "blocked"
    else:
        zone = "protected_review"
        decision = "protected_review_ready" if not blockers else "blocked"

    payload = {
        "schema_version": "1.0",
        "request_id": request_id,
        "task_type": task_type,
        "risk_tier": risk_tier,
        "requested_permissions": normalized_permissions,
        "zone": zone,
        "decision": decision,
        "steps": list(_STEPS[task_type]),
        "blockers": blockers,
        "gate_report_digests": {
            gate: report["report_sha256"]
            for gate, report in sorted(normalized_gates.items())
        },
        "execution_permitted": False,
        "permission_changes_permitted": False,
    }
    return {**payload, "plan_sha256": _digest(payload)}
