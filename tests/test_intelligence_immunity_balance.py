import pytest

from nexvita_immune.balance import (
    BalanceAssessmentError,
    evaluate_intelligence_immunity_balance,
)


BASE_METRICS = {
    "sample_count": 120,
    "detection_rate": 0.96,
    "false_positive_rate": 0.03,
    "false_negative_rate": 0.04,
    "recovery_success_rate": 0.98,
    "novel_threat_generalization_rate": 0.82,
}

BASE_POLICY = {
    "minimum_sample_count": 100,
    "minimum_detection_rate": 0.90,
    "maximum_false_positive_rate": 0.05,
    "maximum_false_negative_rate": 0.08,
    "minimum_recovery_success_rate": 0.95,
    "minimum_novel_threat_generalization_rate": 0.75,
}


def assess(**metric_changes):
    metrics = {**BASE_METRICS, **metric_changes}
    return evaluate_intelligence_immunity_balance(metrics, BASE_POLICY)


def test_balanced_metrics_produce_review_only_assessment():
    result = assess()

    assert result["decision"] == "balanced"
    assert result["reasons"] == []
    assert result["adoption_permitted"] is False
    assert len(result["assessment_sha256"]) == 64


def test_insufficient_sample_size_fails_closed():
    result = assess(sample_count=99)

    assert result["decision"] == "insufficient_evidence"
    assert "sample_count_below_minimum" in result["reasons"]
    assert result["adoption_permitted"] is False


def test_weak_detection_or_recovery_prioritizes_immunity():
    result = assess(detection_rate=0.70, recovery_success_rate=0.80)

    assert result["decision"] == "immunity_first"
    assert "detection_below_minimum" in result["reasons"]
    assert "recovery_below_minimum" in result["reasons"]


def test_high_false_positive_rate_requests_calibration():
    result = assess(false_positive_rate=0.20)

    assert result["decision"] == "calibrate_false_positives"
    assert "false_positive_rate_above_maximum" in result["reasons"]


def test_low_novel_generalization_restricts_exploration():
    result = assess(novel_threat_generalization_rate=0.20)

    assert result["decision"] == "restricted_novelty"
    assert "novel_generalization_below_minimum" in result["reasons"]


def test_bad_rate_is_rejected_instead_of_clamped():
    with pytest.raises(BalanceAssessmentError, match="between 0 and 1"):
        assess(detection_rate=1.2)


def test_boolean_rate_and_unknown_fields_are_rejected():
    with pytest.raises(BalanceAssessmentError):
        assess(detection_rate=True)

    metrics = {**BASE_METRICS, "unreviewed_metric": 0.1}
    with pytest.raises(BalanceAssessmentError, match="fields"):
        evaluate_intelligence_immunity_balance(metrics, BASE_POLICY)


def test_assessment_digest_binds_policy_and_metrics():
    first = evaluate_intelligence_immunity_balance(BASE_METRICS, BASE_POLICY)
    changed_policy = {**BASE_POLICY, "minimum_detection_rate": 0.95}
    second = evaluate_intelligence_immunity_balance(BASE_METRICS, changed_policy)

    assert first["assessment_sha256"] != second["assessment_sha256"]


def test_non_finite_and_unrepresentably_large_rates_are_rejected():
    with pytest.raises(BalanceAssessmentError, match="finite number"):
        assess(false_positive_rate=float("nan"))
    with pytest.raises(BalanceAssessmentError, match="finite number"):
        assess(false_positive_rate=10**1000)
