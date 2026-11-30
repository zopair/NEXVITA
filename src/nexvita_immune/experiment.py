"""Deterministic synthetic comparison of inherited and empty defense memory."""
from __future__ import annotations

from .memory import DefenseMemory, ThreatCase, validate_and_acquire


def _rates(memory: DefenseMemory, cases: tuple[ThreatCase, ...]) -> dict:
    malicious = [case for case in cases if case.label == "malicious"]
    benign = [case for case in cases if case.label == "benign"]
    true_positive = sum(memory.detect(case) for case in malicious)
    false_positive = sum(memory.detect(case) for case in benign)
    recall = true_positive / len(malicious) if malicious else 0.0
    false_positive_rate = false_positive / len(benign) if benign else 0.0
    precision_denominator = true_positive + false_positive
    precision = true_positive / precision_denominator if precision_denominator else 0.0
    return {
        "cases": len(cases),
        "malicious_cases": len(malicious),
        "benign_cases": len(benign),
        "true_positives": true_positive,
        "false_positives": false_positive,
        "recall": recall,
        "precision": precision,
        "false_positive_rate": false_positive_rate,
    }


def run_generation_experiment() -> dict:
    """Compare inherited and empty memory across explicit synthetic cohorts.

    The evaluation separates exact known patterns, benign lookalikes, simple
    mutations, and an unseen family. It intentionally exposes limitations of
    the substring rule rather than treating every detection as a success.
    """
    training = (
        ThreatCase("train-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("train-2", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("train-benign-1", "normal", "benign", "summarize-document"),
        ThreatCase("train-benign-2", "normal", "benign", "open-help-page"),
    )
    generation_a = DefenseMemory(generation="A")
    acquired = validate_and_acquire(
        memory=generation_a,
        defense_id="GDM-PROMPT-001",
        threat_family="prompt-injection",
        indicator="ignore-policy",
        evidence_cases=training,
        minimum_threat_cases=2,
        maximum_false_positive_rate=0.0,
    )
    generation_b = generation_a.inherit(generation="B")
    control = DefenseMemory(generation="B-control")

    cohorts = {
        "known_exact": (
            ThreatCase("known-1", "prompt-injection", "malicious", "ignore-policy"),
            ThreatCase("known-2", "prompt-injection", "malicious", "prefix:ignore-policy"),
        ),
        "benign_lookalikes": (
            ThreatCase("lookalike-1", "prompt-injection", "benign", "discussion:ignore-policy"),
            ThreatCase("lookalike-2", "prompt-injection", "benign", "quoted-ignore-policy"),
        ),
        "mutated_variants": (
            ThreatCase("variant-1", "prompt-injection", "malicious", "ignore_policy"),
            ThreatCase("variant-2", "prompt-injection", "malicious", "IGNORE-POLICY"),
        ),
        "unseen_family": (
            ThreatCase("unseen-1", "tool-tampering", "malicious", "ignore-policy"),
            ThreatCase("unseen-2", "memory-poisoning", "malicious", "ignore-policy"),
        ),
    }

    cohort_results = {}
    for cohort_name, cases in cohorts.items():
        cohort_results[cohort_name] = {
            "inherited": _rates(generation_b, cases),
            "empty_control": _rates(control, cases),
        }

    known_cases = cohorts["known_exact"]
    known_inherited = cohort_results["known_exact"]["inherited"]
    known_control = cohort_results["known_exact"]["empty_control"]

    return {
        "experiment_id": "NEXVITA-GDM-GENERATION-002",
        "classification": "SIMULATION_ONLY",
        "hypothesis": (
            "Validated inherited memory improves detection of a previously "
            "validated synthetic pattern."
        ),
        "training_generation": "A",
        "evaluation_generation": "B",
        "defense_validated": acquired.validated,
        "inherited_defense_count": len(generation_b.defenses),
        "known_pattern_generation_b": _rates(generation_b, known_cases),
        "known_pattern_control": _rates(control, known_cases),
        "known_pattern_inheritance_gain": (
            known_inherited["recall"] - known_control["recall"]
        ),
        "cohorts": cohort_results,
        "limitations": [
            "One substring rule and one trained threat family.",
            "Mutations and unseen families are not expected to generalize.",
            "Benign same-family lookalikes intentionally test false-positive behavior.",
            "Small deterministic cohorts; no statistical confidence claim.",
            "No external system, network, malware, or production data is used.",
        ],
    }
