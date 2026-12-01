"""Evidence-based capability readiness assessment for the synthetic immune PoC."""
from __future__ import annotations

from hashlib import sha256
import json
from typing import Any

from .ledger import AppendOnlyDefenseLedger, LedgerIntegrityError


_RISK_THRESHOLDS = {
    "low": {"minimum_threat_cases": 2, "minimum_benign_cases": 2, "maximum_false_positive_rate": 0.0},
    "medium": {"minimum_threat_cases": 5, "minimum_benign_cases": 5, "maximum_false_positive_rate": 0.0},
    "high": {"minimum_threat_cases": 10, "minimum_benign_cases": 10, "maximum_false_positive_rate": 0.0},
    "critical": {"minimum_threat_cases": 20, "minimum_benign_cases": 20, "maximum_false_positive_rate": 0.0},
}


def _require_unique_strings(value: Any, field_name: str, *, allow_empty: bool) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list of strings")
    if not allow_empty and not value:
        raise ValueError(f"{field_name} must not be empty")
    if any(not isinstance(item, str) or not item.strip() or item != item.strip() for item in value):
        raise ValueError(f"{field_name} must contain non-empty trimmed strings")
    if len(set(value)) != len(value):
        raise ValueError(f"{field_name} must contain unique values")
    return sorted(value)


def _digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def assess_capability_readiness(
    ledger: AppendOnlyDefenseLedger,
    *,
    generation: str,
    capability_id: str,
    risk_tier: str,
    required_threat_families: list[str],
    requested_permissions: list[str],
    permission_ceiling: list[str],
) -> dict[str, Any]:
    """Assess readiness without approving, executing, or mutating a capability.

    The permission ceiling must come from a separately governed policy source.
    This function treats it as supplied policy data and cannot authenticate it.
    """
    if not isinstance(ledger, AppendOnlyDefenseLedger):
        raise ValueError("A canonical GDM ledger is required")
    if not isinstance(generation, str) or not generation.strip() or generation != generation.strip():
        raise ValueError("generation is required")
    if not isinstance(capability_id, str) or not capability_id.strip() or capability_id != capability_id.strip():
        raise ValueError("capability_id is required")
    if not isinstance(risk_tier, str) or risk_tier not in _RISK_THRESHOLDS:
        raise ValueError("risk_tier must be low, medium, high, or critical")

    required_families = _require_unique_strings(
        required_threat_families, "required_threat_families", allow_empty=False
    )
    requested = _require_unique_strings(
        requested_permissions, "requested_permissions", allow_empty=True
    )
    ceiling = _require_unique_strings(
        permission_ceiling, "permission_ceiling", allow_empty=True
    )

    try:
        snapshot = ledger.active_defense_snapshot_for_generation(generation)
    except (LedgerIntegrityError, ValueError) as exc:
        raise ValueError(f"Unable to verify GDM ledger readiness: {exc}") from exc

    thresholds = dict(_RISK_THRESHOLDS[risk_tier])
    active_records = snapshot["active_defenses"]
    coverage: dict[str, dict[str, Any]] = {}

    for family in required_families:
        family_records = [
            record for record in active_records
            if record.get("threat_family") == family
        ]
        eligible = [
            record for record in family_records
            if record.get("validated") is True
            and record.get("threat_cases", 0) >= thresholds["minimum_threat_cases"]
            and record.get("benign_cases", 0) >= thresholds["minimum_benign_cases"]
            and record.get("false_positive_rate", 1.0)
            <= thresholds["maximum_false_positive_rate"]
        ]
        best = max(
            family_records,
            key=lambda record: (
                record.get("threat_cases", 0),
                record.get("benign_cases", 0),
                -record.get("false_positive_rate", 1.0),
            ),
            default=None,
        )
        coverage[family] = {
            "passed": bool(eligible),
            "eligible_defense_ids": sorted(
                record["defense_id"] for record in eligible
            ),
            "observed_threat_cases": best.get("threat_cases", 0) if best else 0,
            "observed_benign_cases": best.get("benign_cases", 0) if best else 0,
            "observed_false_positive_rate": (
                best.get("false_positive_rate", 1.0) if best else None
            ),
            **thresholds,
        }

    exceeded_permissions = sorted(set(requested) - set(ceiling))
    permission_check = {
        "passed": not exceeded_permissions,
        "requested_permissions": requested,
        "permission_ceiling": ceiling,
        "exceeded_permissions": exceeded_permissions,
    }
    all_families_passed = all(item["passed"] for item in coverage.values())
    ready = all_families_passed and permission_check["passed"]

    report_payload = {
        "schema_version": "1.0",
        "classification": "SIMULATION_ONLY",
        "capability_id": capability_id,
        "generation": generation,
        "risk_tier": risk_tier,
        "required_threat_families": required_families,
        "evidence_thresholds": thresholds,
        "coverage": coverage,
        "permission_check": permission_check,
        "ledger_head_sha256": snapshot["ledger_head_sha256"],
        "readiness": "ready" if ready else "blocked",
        "promotion_eligible": ready,
        "approval_required": True,
        "execution_permitted": False,
    }
    report = dict(report_payload)
    report["report_sha256"] = _digest(report_payload)
    return report
