"""Synthetic-only healthcare, recovery, and organ-transplant simulations.

These helpers operate on caller-supplied dictionaries only. They do not inspect,
modify, restart, replace, or otherwise interact with real system components.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import re
from typing import Any

_HEX_64 = re.compile(r"^[0-9a-f]{64}$")
_OBSERVATION_FIELDS = {
    "observation_id",
    "component_id",
    "signal",
    "value",
    "baseline",
    "observed_at_utc",
    "evidence_sha256",
}
_SIGNALS = {"integrity_score", "error_rate", "latency_ms", "availability"}
_SEVERITY_ORDER = {"critical": 0, "high": 1, "moderate": 2}


class HealthcareSimulationError(ValueError):
    """Raised when a synthetic healthcare/recovery input violates its contract."""


def _canonical_digest(payload: dict[str, Any]) -> str:
    try:
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise HealthcareSimulationError("Payload must be JSON-compatible") from exc
    return sha256(encoded).hexdigest()


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise HealthcareSimulationError(f"{field} must be a non-empty trimmed string")
    return value


def _require_utc(value: Any, field: str) -> str:
    text = _require_text(value, field)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HealthcareSimulationError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise HealthcareSimulationError(f"{field} must use UTC")
    return text


def _require_number(value: Any, field: str) -> float:
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
    ):
        raise HealthcareSimulationError(f"{field} must be a finite number")
    return float(value)


def _validate_observation(observation: Any) -> dict[str, Any]:
    if not isinstance(observation, dict) or set(observation) != _OBSERVATION_FIELDS:
        raise HealthcareSimulationError("Observation does not match the health observation contract")
    _require_text(observation["observation_id"], "observation_id")
    _require_text(observation["component_id"], "component_id")
    _require_text(observation["signal"], "signal")
    if observation["signal"] not in _SIGNALS:
        raise HealthcareSimulationError("Observation signal is unsupported")
    value = _require_number(observation["value"], "value")
    baseline = _require_number(observation["baseline"], "baseline")
    if value < 0 or baseline < 0:
        raise HealthcareSimulationError("Health measurements must be non-negative")
    if observation["signal"] != "latency_ms" and (
        value > 1 or baseline > 1
    ):
        raise HealthcareSimulationError(
            "Fractional health signals must be between 0 and 1"
        )
    _require_utc(observation["observed_at_utc"], "observed_at_utc")
    digest = observation["evidence_sha256"]
    if not isinstance(digest, str) or not _HEX_64.fullmatch(digest):
        raise HealthcareSimulationError("evidence_sha256 must be a lowercase SHA-256 digest")
    return observation


def _diagnosis_payload(report: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in report.items() if key != "diagnosis_sha256"}


def _plan_payload(plan: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in plan.items() if key != "plan_sha256"}


def diagnose_component(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Produce rule-based differential hypotheses from synthetic observations.

    A no-anomaly result is not a health certificate. Thresholds are PoC
    heuristics and are not validated for production operations or medicine.
    """
    if not isinstance(observations, list) or not observations:
        raise HealthcareSimulationError("At least one health observation is required")
    validated = [_validate_observation(item) for item in observations]
    component_ids = {item["component_id"] for item in validated}
    if len(component_ids) != 1:
        raise HealthcareSimulationError("All observations must belong to the same component")
    observation_ids = [item["observation_id"] for item in validated]
    if len(set(observation_ids)) != len(observation_ids):
        raise HealthcareSimulationError("duplicate observation IDs are not allowed")

    rules = {
        "integrity_score": (
            lambda value, baseline: value < min(baseline, 0.95),
            "integrity_failure",
            "critical",
            0.95,
        ),
        "error_rate": (
            lambda value, baseline: value > max(baseline * 2, baseline + 0.05),
            "error_rate_spike",
            "high",
            0.90,
        ),
        "latency_ms": (
            lambda value, baseline: value > max(baseline * 2, baseline + 50),
            "latency_degradation",
            "moderate",
            0.80,
        ),
        "availability": (
            lambda value, baseline: value < baseline - 0.05,
            "availability_drop",
            "high",
            0.85,
        ),
    }
    candidates = []
    for item in validated:
        rule, code, severity, confidence = rules[item["signal"]]
        if rule(float(item["value"]), float(item["baseline"])):
            candidates.append(
                {
                    "code": code,
                    "severity": severity,
                    "confidence": confidence,
                    "evidence_ids": [item["observation_id"]],
                }
            )
    candidates.sort(key=lambda item: (_SEVERITY_ORDER[item["severity"]], item["code"]))
    severity = candidates[0]["severity"] if candidates else "none"
    payload = {
        "schema_version": "1.0",
        "component_id": next(iter(component_ids)),
        "status": "anomaly_detected" if candidates else "no_anomaly_detected",
        "severity": severity,
        "candidate_diagnoses": candidates,
        "observation_count": len(validated),
        "evidence_sha256s": sorted({item["evidence_sha256"] for item in validated}),
        "health_certified": False,
        "method": "deterministic_synthetic_rules",
    }
    payload["diagnosis_sha256"] = _canonical_digest(payload)
    return payload


def plan_recovery(
    diagnosis: dict[str, Any],
    component_snapshot: dict[str, Any],
    *,
    allowed_actions: list[str],
) -> dict[str, Any]:
    """Propose the least intrusive mapped action without executing it."""
    if not isinstance(diagnosis, dict) or set(diagnosis) != {
        "schema_version",
        "component_id",
        "status",
        "severity",
        "candidate_diagnoses",
        "observation_count",
        "evidence_sha256s",
        "health_certified",
        "method",
        "diagnosis_sha256",
    }:
        raise HealthcareSimulationError("Diagnosis report shape is invalid")
    if _canonical_digest(_diagnosis_payload(diagnosis)) != diagnosis.get("diagnosis_sha256"):
        raise HealthcareSimulationError("Diagnosis report digest is invalid")
    if diagnosis.get("status") != "anomaly_detected" or not diagnosis.get("candidate_diagnoses"):
        raise HealthcareSimulationError("Diagnosis has no actionable diagnosis for recovery")
    if not isinstance(component_snapshot, dict) or set(component_snapshot) != {
        "component_id", "state", "permissions"
    }:
        raise HealthcareSimulationError("Component snapshot shape is invalid")
    component_id = _require_text(component_snapshot["component_id"], "component_id")
    if component_id != diagnosis["component_id"]:
        raise HealthcareSimulationError("Diagnosis and component snapshot do not match")
    if not isinstance(component_snapshot["state"], dict):
        raise HealthcareSimulationError("Component snapshot state must be an object")
    permissions = component_snapshot["permissions"]
    if not isinstance(permissions, list) or any(not isinstance(item, str) for item in permissions):
        raise HealthcareSimulationError("Component permissions must be a list of strings")
    if not isinstance(allowed_actions, list) or any(not isinstance(item, str) for item in allowed_actions):
        raise HealthcareSimulationError("allowed_actions must be a list of strings")

    action_by_diagnosis = {
        "integrity_failure": "isolate_component",
        "error_rate_spike": "restart_component",
        "availability_drop": "restart_component",
        "latency_degradation": "reduce_load",
    }
    selected = next(
        (
            candidate
            for candidate in diagnosis["candidate_diagnoses"]
            if candidate.get("code") in action_by_diagnosis
        ),
        None,
    )
    if selected is None:
        raise HealthcareSimulationError("No supported recovery action maps to the diagnosis")
    action = action_by_diagnosis[selected["code"]]
    if action not in allowed_actions:
        raise HealthcareSimulationError("Minimum recovery action is not authorized")
    payload = {
        "schema_version": "1.0",
        "component_id": component_id,
        "diagnosis_sha256": diagnosis["diagnosis_sha256"],
        "snapshot_sha256": _canonical_digest(component_snapshot),
        "action": action,
        "rollback_required": True,
        "status": "proposed",
        "expected_postcondition": "health_checks_pass",
    }
    payload["plan_sha256"] = _canonical_digest(payload)
    return payload


def simulate_recovery(
    plan: dict[str, Any],
    component_snapshot: dict[str, Any],
    *,
    action_authorized: bool,
    postcondition_passes: bool,
) -> dict[str, Any]:
    """Simulate an authorized recovery and return a reversible outcome receipt."""
    if not isinstance(plan, dict) or set(plan) != {
        "schema_version",
        "component_id",
        "diagnosis_sha256",
        "snapshot_sha256",
        "action",
        "rollback_required",
        "status",
        "expected_postcondition",
        "plan_sha256",
    }:
        raise HealthcareSimulationError("Recovery plan shape is invalid")
    if _canonical_digest(_plan_payload(plan)) != plan.get("plan_sha256"):
        raise HealthcareSimulationError("Recovery plan digest is invalid")
    if plan.get("action") not in {
        "isolate_component", "restart_component", "reduce_load"
    }:
        raise HealthcareSimulationError("Recovery plan action is unsupported")
    if plan.get("rollback_required") is not True or plan.get("status") != "proposed":
        raise HealthcareSimulationError("Recovery plan must remain proposed with rollback required")
    if not isinstance(component_snapshot, dict):
        raise HealthcareSimulationError("Component snapshot is invalid")
    if _canonical_digest(component_snapshot) != plan["snapshot_sha256"]:
        raise HealthcareSimulationError("Recovery plan snapshot does not match current component snapshot")
    if component_snapshot.get("component_id") != plan["component_id"]:
        raise HealthcareSimulationError("Recovery plan targets a different component")
    if action_authorized is not True:
        raise HealthcareSimulationError("Recovery action requires explicit authorization")
    if not isinstance(postcondition_passes, bool):
        raise HealthcareSimulationError("postcondition_passes must be boolean")

    original_state = dict(component_snapshot["state"])
    simulated_state = dict(original_state)
    if postcondition_passes:
        status = "recovered"
        rollback_performed = False
        simulated_state["simulation_status"] = "recovered"
    else:
        status = "rolled_back"
        rollback_performed = True
        simulated_state["simulation_status"] = "rolled_back"
    return {
        "schema_version": "1.0",
        "component_id": plan["component_id"],
        "action": plan["action"],
        "status": status,
        "component_state": original_state,
        "simulated_component_state": simulated_state,
        "original_snapshot_sha256": plan["snapshot_sha256"],
        "rollback_available": True,
        "rollback_performed": rollback_performed,
        "evidence_preserved": True,
        "side_effects_performed": False,
    }


def simulate_organ_transplant(
    failed_component: dict[str, Any],
    replacement: dict[str, Any],
    *,
    isolated: bool,
    evidence_preserved: bool,
    state_migration_compatible: bool,
    cutover_passes: bool,
) -> dict[str, Any]:
    """Simulate organ replacement without changing code, files, or live services."""
    if isolated is not True:
        raise HealthcareSimulationError("Failed component must be isolated before transplant")
    if evidence_preserved is not True:
        raise HealthcareSimulationError("Forensic evidence must be preserved before transplant")
    if not isinstance(failed_component, dict) or not isinstance(replacement, dict):
        raise HealthcareSimulationError("Failed component and replacement must be objects")
    failed_id = _require_text(failed_component.get("component_id"), "failed component_id")
    replacement_id = _require_text(replacement.get("component_id"), "replacement component_id")
    if failed_id == replacement_id:
        raise HealthcareSimulationError("Replacement must have a distinct component identity")
    if failed_component.get("trust_status") != "compromised":
        raise HealthcareSimulationError("Transplant simulation requires a compromised component")
    _require_text(replacement.get("contract_version"), "replacement contract_version")
    if (
        replacement.get("compatible") is not True
        or replacement.get("integrity_verified") is not True
        or replacement.get("tests_passed") is not True
        or not isinstance(replacement.get("artifact_sha256"), str)
        or not _HEX_64.fullmatch(replacement["artifact_sha256"])
    ):
        raise HealthcareSimulationError("A verified replacement must be compatible, integrity-verified, and tested")
    old_permissions = failed_component.get("permissions")
    new_permissions = replacement.get("permissions")
    if (
        not isinstance(old_permissions, list)
        or not isinstance(new_permissions, list)
        or any(not isinstance(item, str) for item in old_permissions + new_permissions)
    ):
        raise HealthcareSimulationError("Component permissions must be lists of strings")
    if not set(new_permissions).issubset(set(old_permissions)):
        raise HealthcareSimulationError("Replacement permission set must not expand")
    if not isinstance(state_migration_compatible, bool) or not isinstance(cutover_passes, bool):
        raise HealthcareSimulationError("Migration and cutover outcomes must be boolean")

    if not state_migration_compatible:
        status = "aborted"
        replacement_active = False
        service_state = "degraded_safe"
        rollback_performed = False
    elif not cutover_passes:
        status = "rolled_back_to_isolated_state"
        replacement_active = False
        service_state = "degraded_safe"
        rollback_performed = True
    else:
        status = "completed"
        replacement_active = True
        service_state = "operational"
        rollback_performed = False

    payload = {
        "schema_version": "1.0",
        "failed_component_id": failed_id,
        "replacement_component_id": replacement_id,
        "status": status,
        # Keep the failed component quarantined until replacement cutover succeeds.
        "old_component_trust": "revoked" if status == "completed" else "quarantined",
        "replacement_active": replacement_active,
        "state_migrated": state_migration_compatible and cutover_passes,
        "service_state": service_state,
        "evidence_preserved": True,
        "rollback_performed": rollback_performed,
        "side_effects_performed": False,
    }
    payload["receipt_sha256"] = _canonical_digest(payload)
    return payload


_STAGED_TRANSPLANT_SEQUENCE = (
    "preflight",
    "compatibility",
    "shadow",
    "canary",
    "partial_cutover",
    "full_cutover",
)


def simulate_staged_organ_transplant(
    failed_component: dict[str, Any],
    replacement: dict[str, Any],
    *,
    isolated: bool,
    evidence_preserved: bool,
    stage_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Simulate an evidence-linked staged migration with fail-closed rollback.

    Stage evidence digests are caller-supplied references, not independently
    authenticated proof. This function performs no live migration or rollback.
    """
    if not isinstance(stage_results, list) or not stage_results:
        raise HealthcareSimulationError("At least one ordered migration stage is required")

    clean_stages: list[dict[str, Any]] = []
    first_failure: int | None = None
    for index, raw_stage in enumerate(stage_results):
        if index >= len(_STAGED_TRANSPLANT_SEQUENCE):
            raise HealthcareSimulationError("Migration contains an unsupported stage")
        if not isinstance(raw_stage, dict) or set(raw_stage) != {
            "stage", "passed", "evidence_sha256", "rollback_ready"
        }:
            raise HealthcareSimulationError("Migration stage does not match the stage receipt contract")
        expected_stage = _STAGED_TRANSPLANT_SEQUENCE[index]
        if raw_stage.get("stage") != expected_stage:
            raise HealthcareSimulationError("Migration must follow the ordered stage sequence")
        if not isinstance(raw_stage.get("passed"), bool):
            raise HealthcareSimulationError("Stage passed must be a boolean")
        digest = raw_stage.get("evidence_sha256")
        if not isinstance(digest, str) or not _HEX_64.fullmatch(digest):
            raise HealthcareSimulationError("Stage evidence must be a lowercase SHA-256 digest")
        rollback_ready = raw_stage.get("rollback_ready")
        if not isinstance(rollback_ready, bool):
            raise HealthcareSimulationError("Stage rollback_ready must be a boolean")
        if index >= 3 and rollback_ready is not True:
            raise HealthcareSimulationError("Rollback readiness is required before canary and cutover stages")
        clean_stages.append(dict(raw_stage))
        if raw_stage["passed"] is False:
            first_failure = index
            if len(stage_results) != index + 1:
                raise HealthcareSimulationError("Migration must stop at first failed stage")
            break

    if first_failure is None and len(clean_stages) != len(_STAGED_TRANSPLANT_SEQUENCE):
        raise HealthcareSimulationError("All ordered migration stages are required for completion")

    failed_before_cutover = first_failure is not None and first_failure < 4
    transplant = simulate_organ_transplant(
        failed_component,
        replacement,
        isolated=isolated,
        evidence_preserved=evidence_preserved,
        state_migration_compatible=not failed_before_cutover,
        cutover_passes=first_failure is None,
    )
    payload = {
        key: value for key, value in transplant.items() if key != "receipt_sha256"
    }
    payload["migration_stages"] = clean_stages
    payload["migration_evidence_sha256"] = _canonical_digest({"stages": clean_stages})
    payload["receipt_sha256"] = _canonical_digest(payload)
    return payload
