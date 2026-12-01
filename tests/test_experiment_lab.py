import pytest

from nexvita_intelligence import ExperimentProtocolError, build_experiment_protocol


PROTOCOL = {
    "experiment_id": "immune-recovery-v1",
    "hypothesis": "The staged recovery process improves synthetic recovery success.",
    "primary_metric": "recovery_success_rate",
    "metric_direction": "increase",
    "minimum_effect": 0.05,
    "sample_size_per_group": 100,
    "random_seed": 42,
    "baseline_label": "control",
    "treatment_label": "staged_recovery",
    "guardrails": ["false_positive_rate", "recovery_time"],
    "data_boundary": "synthetic_only",
}


def test_experiment_protocol_is_reproducible_and_non_executing():
    result = build_experiment_protocol(PROTOCOL)

    assert result["status"] == "protocol_only"
    assert result["execution_permitted"] is False
    assert result["external_data_permitted"] is False
    assert result["protocol"]["random_seed"] == 42
    assert len(result["protocol_sha256"]) == 64


def test_protocol_digest_is_deterministic_and_binds_hypothesis():
    first = build_experiment_protocol(PROTOCOL)
    second = build_experiment_protocol(dict(PROTOCOL))
    changed = build_experiment_protocol({**PROTOCOL, "hypothesis": "Different hypothesis."})

    assert first["protocol_sha256"] == second["protocol_sha256"]
    assert first["protocol_sha256"] != changed["protocol_sha256"]


def test_protocol_rejects_non_synthetic_data_boundary():
    with pytest.raises(ExperimentProtocolError, match="synthetic_only"):
        build_experiment_protocol({**PROTOCOL, "data_boundary": "live_customer_data"})


def test_protocol_rejects_bad_effect_size_sample_count_and_seed():
    with pytest.raises(ExperimentProtocolError, match="minimum_effect"):
        build_experiment_protocol({**PROTOCOL, "minimum_effect": 1.5})
    with pytest.raises(ExperimentProtocolError, match="sample_size_per_group"):
        build_experiment_protocol({**PROTOCOL, "sample_size_per_group": 1})
    with pytest.raises(ExperimentProtocolError, match="random_seed"):
        build_experiment_protocol({**PROTOCOL, "random_seed": True})


def test_protocol_rejects_duplicate_or_primary_metric_guardrails():
    with pytest.raises(ExperimentProtocolError, match="unique"):
        build_experiment_protocol({**PROTOCOL, "guardrails": ["error_rate", "error_rate"]})
    with pytest.raises(ExperimentProtocolError, match="primary_metric"):
        build_experiment_protocol({**PROTOCOL, "guardrails": ["recovery_success_rate"]})


def test_protocol_rejects_unknown_fields_and_identical_groups():
    with pytest.raises(ExperimentProtocolError, match="fields"):
        build_experiment_protocol({**PROTOCOL, "execute": True})
    with pytest.raises(ExperimentProtocolError, match="distinct"):
        build_experiment_protocol({**PROTOCOL, "treatment_label": "control"})
