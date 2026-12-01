"""Evidence-bounded intelligence/immunity balance assessment.

This module evaluates caller-supplied synthetic or measured aggregate metrics.
It does not collect telemetry, execute defenses, or authorize capability adoption.
"""
from __future__ import annotations

from hashlib import sha256
import json
import math
from typing import Any, Mapping


class BalanceAssessmentError(ValueError):
    """Raised when balance metrics or policy are incomplete or invalid."""


_METRIC_FIELDS = {
    "sample_count",
    "detection_rate",
    "false_positive_rate",
    "false_negative_rate",
    "recovery_success_rate",
    "novel_threat_generalization_rate",
}
_RATE_FIELDS = _METRIC_FIELDS - {"sample_count"}
_POLICY_FIELDS = {
    "minimum_sample_count",
    "minimum_detection_rate",
    "maximum_false_positive_rate",
    "maximum_false_negative_rate",
    "minimum_recovery_success_rate",
    "minimum_novel_threat_generalization_rate",
}


def _canonical_digest(payload: Mapping[str, Any]) -> str:
    try:
        encoded = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise BalanceAssessmentError("Assessment inputs must be finite JSON-compatible values") from exc
    return sha256(encoded).hexdigest()


def _require_exact_fields(value: Any, expected: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != expected:
        raise BalanceAssessmentError(
            f"{label} fields must match the declared contract exactly"
        )
    return dict(value)


def _require_rate(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BalanceAssessmentError(f"{field} must be a finite number between 0 and 1")
    try:
        normalized = float(value)
    except (OverflowError, ValueError) as exc:
        raise BalanceAssessmentError(
            f"{field} must be a finite number between 0 and 1"
        ) from exc
    if not math.isfinite(normalized) or not 0 <= normalized <= 1:
        raise BalanceAssessmentError(f"{field} must be a finite number between 0 and 1")
    return normalized


def _validate_inputs(
    metrics: Mapping[str, Any],
    policy: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    clean_metrics = _require_exact_fields(metrics, _METRIC_FIELDS, "Metrics")
    clean_policy = _require_exact_fields(policy, _POLICY_FIELDS, "Policy")

    sample_count = clean_metrics["sample_count"]
    minimum_sample_count = clean_policy["minimum_sample_count"]
    if (
        isinstance(sample_count, bool)
        or not isinstance(sample_count, int)
        or sample_count < 0
    ):
        raise BalanceAssessmentError("sample_count must be a non-negative integer")
    if (
        isinstance(minimum_sample_count, bool)
        or not isinstance(minimum_sample_count, int)
        or minimum_sample_count < 1
    ):
        raise BalanceAssessmentError("minimum_sample_count must be a positive integer")

    for field in _RATE_FIELDS:
        clean_metrics[field] = _require_rate(clean_metrics[field], field)
    for field in _POLICY_FIELDS - {"minimum_sample_count"}:
        clean_policy[field] = _require_rate(clean_policy[field], field)

    return clean_metrics, clean_policy


def evaluate_intelligence_immunity_balance(
    metrics: Mapping[str, Any],
    policy: Mapping[str, Any],
) -> dict[str, Any]:
    """Return a deterministic, review-only balance assessment.

    Decision priority is fail-closed: insufficient evidence, immunity weakness,
    false-positive calibration, novelty restriction, then balanced. Even a
    balanced result never grants permission to adopt or execute a capability.
    """
    clean_metrics, clean_policy = _validate_inputs(metrics, policy)
    reasons: list[str] = []

    if clean_metrics["sample_count"] < clean_policy["minimum_sample_count"]:
        reasons.append("sample_count_below_minimum")

    if clean_metrics["detection_rate"] < clean_policy["minimum_detection_rate"]:
        reasons.append("detection_below_minimum")
    if clean_metrics["false_negative_rate"] > clean_policy["maximum_false_negative_rate"]:
        reasons.append("false_negative_rate_above_maximum")
    if clean_metrics["recovery_success_rate"] < clean_policy["minimum_recovery_success_rate"]:
        reasons.append("recovery_below_minimum")
    if clean_metrics["false_positive_rate"] > clean_policy["maximum_false_positive_rate"]:
        reasons.append("false_positive_rate_above_maximum")
    if (
        clean_metrics["novel_threat_generalization_rate"]
        < clean_policy["minimum_novel_threat_generalization_rate"]
    ):
        reasons.append("novel_generalization_below_minimum")

    if "sample_count_below_minimum" in reasons:
        decision = "insufficient_evidence"
    elif any(
        reason in reasons
        for reason in (
            "detection_below_minimum",
            "false_negative_rate_above_maximum",
            "recovery_below_minimum",
        )
    ):
        decision = "immunity_first"
    elif "false_positive_rate_above_maximum" in reasons:
        decision = "calibrate_false_positives"
    elif "novel_generalization_below_minimum" in reasons:
        decision = "restricted_novelty"
    else:
        decision = "balanced"

    payload = {
        "schema_version": "1.0",
        "decision": decision,
        "reasons": reasons,
        "metrics": clean_metrics,
        "policy": clean_policy,
        "adoption_permitted": False,
    }
    return {
        **payload,
        "assessment_sha256": _canonical_digest(payload),
    }
