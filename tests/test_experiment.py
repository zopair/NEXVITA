import pytest

from nexvita_immune.experiment import (
    run_generation_experiment,
    run_repeated_experiment,
)


def test_inherited_generation_detects_known_synthetic_pattern():
    result = run_generation_experiment()

    assert result["known_pattern_generation_b"]["recall"] == 1.0
    assert result["known_pattern_control"]["recall"] == 0.0
    assert result["known_pattern_inheritance_gain"] == 1.0
    assert result["classification"] == "SIMULATION_ONLY"


def test_experiment_exposes_false_positive_on_benign_lookalikes():
    result = run_generation_experiment()
    lookalikes = result["cohorts"]["benign_lookalikes"]["inherited"]

    assert lookalikes["benign_cases"] == 2
    assert lookalikes["false_positives"] == 2
    assert lookalikes["false_positive_rate"] == 1.0


def test_experiment_does_not_claim_variant_or_unseen_generalization():
    result = run_generation_experiment()

    variants = result["cohorts"]["mutated_variants"]["inherited"]
    unseen = result["cohorts"]["unseen_family"]["inherited"]

    assert variants["recall"] == 0.0
    assert unseen["recall"] == 0.0


def test_seeded_scenario_manifest_is_reproducible():
    first = run_generation_experiment(seed=73)
    repeated = run_generation_experiment(seed=73)
    different = run_generation_experiment(seed=74)

    assert first["scenario_manifest"]["sha256"] == repeated["scenario_manifest"]["sha256"]
    assert first["scenario_manifest"]["sha256"] != different["scenario_manifest"]["sha256"]


def test_repeated_experiment_is_bounded_and_reports_cohort_summaries():
    result = run_repeated_experiment(repetitions=4, base_seed=900)

    assert result["repetitions"] == 4
    assert [run["seed"] for run in result["runs"]] == [900, 901, 902, 903]
    assert len({run["scenario_manifest_sha256"] for run in result["runs"]}) == 4
    assert result["summary"]["known_exact"]["inherited"]["recall"]["mean"] == 1.0
    assert result["summary"]["benign_lookalikes"]["inherited"]["false_positive_rate"]["mean"] == 1.0


def test_repeated_experiment_rejects_unbounded_or_invalid_inputs():
    with pytest.raises(ValueError, match="between 1 and 100"):
        run_repeated_experiment(repetitions=101)
    with pytest.raises(ValueError, match="base_seed"):
        run_repeated_experiment(base_seed=True)
