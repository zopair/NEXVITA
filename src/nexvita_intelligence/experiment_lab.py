"""Build reproducible synthetic experiment protocols without executing them."""
from __future__ import annotations

from hashlib import sha256
import json
import math
import re
from typing import Any


class ExperimentProtocolError(ValueError):
    """Raised when an experiment protocol is incomplete or unsafe."""


_FIELDS = {
    "experiment_id",
    "hypothesis",
    "primary_metric",
    "metric_direction",
    "minimum_effect",
    "sample_size_per_group",
    "random_seed",
    "baseline_label",
    "treatment_label",
    "guardrails",
    "data_boundary",
}
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")
_EXPERIMENT_ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ExperimentProtocolError(f"{field} must be a non-empty trimmed string")
    return value


def _digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def build_experiment_protocol(specification: dict[str, Any]) -> dict[str, Any]:
    """Create a deterministic experiment protocol; never execute the experiment."""
    if not isinstance(specification, dict) or set(specification) != _FIELDS:
        raise ExperimentProtocolError("specification fields must match the experiment protocol contract exactly")

    experiment_id = _text(specification["experiment_id"], "experiment_id")
    if not _EXPERIMENT_ID.fullmatch(experiment_id):
        raise ExperimentProtocolError("experiment_id must be a safe lowercase identifier")
    hypothesis = _text(specification["hypothesis"], "hypothesis")
    primary_metric = specification["primary_metric"]
    if not isinstance(primary_metric, str) or not _IDENTIFIER.fullmatch(primary_metric):
        raise ExperimentProtocolError("primary_metric must be a safe lowercase identifier")
    direction = specification["metric_direction"]
    if not isinstance(direction, str) or direction not in {"increase", "decrease"}:
        raise ExperimentProtocolError("metric_direction must be increase or decrease")

    effect = specification["minimum_effect"]
    if isinstance(effect, bool) or not isinstance(effect, (int, float)):
        raise ExperimentProtocolError("minimum_effect must be a finite number between 0 and 1")
    try:
        effect = float(effect)
    except (OverflowError, ValueError) as exc:
        raise ExperimentProtocolError("minimum_effect must be a finite number between 0 and 1") from exc
    if not math.isfinite(effect) or not 0 < effect <= 1:
        raise ExperimentProtocolError("minimum_effect must be a finite number between 0 and 1")

    sample_size = specification["sample_size_per_group"]
    if (
        isinstance(sample_size, bool)
        or not isinstance(sample_size, int)
        or not 2 <= sample_size <= 10000
    ):
        raise ExperimentProtocolError("sample_size_per_group must be an integer from 2 through 10000")
    seed = specification["random_seed"]
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2**32 - 1:
        raise ExperimentProtocolError("random_seed must be an unsigned 32-bit integer")

    baseline = _text(specification["baseline_label"], "baseline_label")
    treatment = _text(specification["treatment_label"], "treatment_label")
    if baseline == treatment:
        raise ExperimentProtocolError("baseline_label and treatment_label must be distinct")

    guardrails = specification["guardrails"]
    if not isinstance(guardrails, list):
        raise ExperimentProtocolError("guardrails must be a list")
    if any(not isinstance(item, str) or not _IDENTIFIER.fullmatch(item) for item in guardrails):
        raise ExperimentProtocolError("guardrails must contain safe lowercase identifiers")
    if len(guardrails) != len(set(guardrails)):
        raise ExperimentProtocolError("guardrails must be unique")
    if primary_metric in guardrails:
        raise ExperimentProtocolError("guardrails must not repeat the primary_metric")

    if specification["data_boundary"] != "synthetic_only":
        raise ExperimentProtocolError("data_boundary must be synthetic_only in this PoC")

    protocol = {
        "schema_version": "1.0",
        "experiment_id": experiment_id,
        "hypothesis": hypothesis,
        "primary_metric": primary_metric,
        "metric_direction": direction,
        "minimum_effect": effect,
        "sample_size_per_group": sample_size,
        "random_seed": seed,
        "baseline_label": baseline,
        "treatment_label": treatment,
        "guardrails": sorted(guardrails),
        "data_boundary": "synthetic_only",
        "analysis_steps": [
            "generate_seeded_synthetic_cohorts",
            "validate_input_and_sample_counts",
            "calculate_descriptive_group_metrics",
            "compare_primary_metric_to_minimum_effect",
            "check_guardrail_regressions",
            "record_limitations_and_results",
        ],
        "interpretation_limits": [
            "This protocol does not claim statistical significance.",
            "Synthetic results do not establish real-world effectiveness.",
            "The caller must retain the exact dataset and execution environment for reproducibility.",
        ],
    }
    return {
        "status": "protocol_only",
        "protocol": protocol,
        "protocol_sha256": _digest(protocol),
        "execution_permitted": False,
        "external_data_permitted": False,
    }
