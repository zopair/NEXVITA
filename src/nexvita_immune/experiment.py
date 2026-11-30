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
    """Run fixed synthetic cases against inherited and no-memory cohorts.

    The example intentionally tests a known pattern only. It does not establish
    generalization to novel attacks or real-world security effectiveness.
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

    evaluation = (
        ThreatCase("eval-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("eval-2", "prompt-injection", "malicious", "prefix:ignore-policy"),
        ThreatCase("eval-3", "normal", "benign", "summarize-document"),
        ThreatCase("eval-4", "normal", "benign", "ignore-policy-discussion"),
    )
    inherited_rates = _rates(generation_b, evaluation)
    control_rates = _rates(control, evaluation)

    return {
        "experiment_id": "NEXVITA-GDM-GENERATION-001",
        "classification": "SIMULATION_ONLY",
        "hypothesis": "Validated inherited memory improves detection of a previously validated synthetic pattern.",
        "training_generation": "A",
        "evaluation_generation": "B",
        "defense_validated": acquired.validated,
        "inherited_defense_count": len(generation_b.defenses),
        "generation_b": inherited_rates,
        "control": control_rates,
        "inheritance_gain": inherited_rates["recall"] - control_rates["recall"],
        "limitations": [
            "Fixed synthetic strings and a single rule-based indicator.",
            "Known-pattern evaluation only; no novel-threat generalization claim.",
            "Small deterministic case set; not statistically representative.",
            "No external system, network, malware, or production data is used.",
        ],
    }
