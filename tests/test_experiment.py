from nexvita_immune.experiment import run_generation_experiment


def test_inherited_generation_outperforms_empty_memory_on_known_synthetic_family():
    result = run_generation_experiment()

    assert result["generation_b"]["recall"] == 1.0
    assert result["control"]["recall"] == 0.0
    assert result["generation_b"]["false_positive_rate"] == 0.0
    assert result["control"]["false_positive_rate"] == 0.0
    assert result["inheritance_gain"] == 1.0
    assert result["classification"] == "SIMULATION_ONLY"
