from nexvita_immune.experiment import run_generation_experiment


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
