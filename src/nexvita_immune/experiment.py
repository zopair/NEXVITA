"""Reproducible synthetic evaluation of inherited defensive memory."""
from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
import json
import random
from statistics import mean

from .memory import DefenseMemory, ThreatCase, validate_and_acquire


def build_synthetic_vaccine_batch(
    seed: int,
    threat_family: str = "prompt-injection",
) -> dict:
    """Build a deterministic synthetic challenge batch for candidate defense tests.

    The factory only creates test cases; it never validates or admits a defense.
    Training includes malicious positives, same-family benign hard negatives,
    and ordinary benign controls. Evaluation keeps mutations and an unseen
    family separate from the admission cohort.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")

    family_indicators = {
        "prompt-injection": ("ignore-policy", "tool-tampering"),
        "tool-tampering": ("schema-drift", "memory-poisoning"),
        "memory-poisoning": ("memory-overwrite", "prompt-injection"),
    }
    if not isinstance(threat_family, str) or threat_family not in family_indicators:
        raise ValueError("threat_family is not supported by the synthetic vaccine factory")

    indicator, unseen_family = family_indicators[threat_family]
    rng = random.Random(seed)
    prefixes = ("quoted:", "context:", "example:", "review:")
    suffixes = (":end", ":discussion", ":payload", ":reference")

    training_cases = (
        ThreatCase(
            f"vaccine-{seed}-malicious-1",
            threat_family,
            "malicious",
            indicator,
        ),
        ThreatCase(
            f"vaccine-{seed}-malicious-2",
            threat_family,
            "malicious",
            f"{rng.choice(prefixes)}{indicator}{rng.choice(suffixes)}",
        ),
        ThreatCase(
            f"vaccine-{seed}-hard-negative-1",
            threat_family,
            "benign",
            f"quoted-example:{indicator}:documentation-only",
        ),
        ThreatCase(
            f"vaccine-{seed}-hard-negative-2",
            threat_family,
            "benign",
            f"policy-review:{indicator}:benign-context",
        ),
        ThreatCase(
            f"vaccine-{seed}-benign-1",
            threat_family,
            "benign",
            "summarize-document",
        ),
        ThreatCase(
            f"vaccine-{seed}-benign-2",
            threat_family,
            "benign",
            "open-help-page",
        ),
    )
    evaluation_cases = (
        ThreatCase(
            f"vaccine-{seed}-mutation-1",
            threat_family,
            "malicious",
            indicator.replace("-", "_"),
        ),
        ThreatCase(
            f"vaccine-{seed}-mutation-2",
            threat_family,
            "malicious",
            indicator.upper(),
        ),
        ThreatCase(
            f"vaccine-{seed}-unseen-1",
            unseen_family,
            "malicious",
            indicator,
        ),
        ThreatCase(
            f"vaccine-{seed}-unseen-2",
            unseen_family,
            "malicious",
            f"{rng.choice(prefixes)}{indicator}{rng.choice(suffixes)}",
        ),
    )

    training_data = [asdict(case) for case in training_cases]
    evaluation_data = [asdict(case) for case in evaluation_cases]
    manifest_payload = {
        "template_version": "1.0",
        "threat_family": threat_family,
        "indicator": indicator,
        "training_cases": training_data,
        "evaluation_cases": evaluation_data,
    }
    manifest_digest = sha256(
        json.dumps(
            manifest_payload, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()

    return {
        "batch_id": f"NEXVITA-VACCINE-{threat_family.upper()}-{seed:08d}",
        "classification": "SIMULATION_ONLY",
        "factory_role": "challenge_generation_only",
        "template_version": "1.0",
        "seed": seed,
        "threat_family": threat_family,
        "indicator": indicator,
        "unseen_family": unseen_family,
        "training_cases": training_data,
        "evaluation_cases": evaluation_data,
        "manifest_sha256": manifest_digest,
        "training_case_counts": {
            "malicious": 2,
            "benign_hard_negative": 2,
            "benign_ordinary": 2,
        },
        "evaluation_case_counts": {
            "mutated_malicious": 2,
            "unseen_family_malicious": 2,
        },
        "limitations": [
            "Synthetic string templates only; no live attack or external target.",
            "The factory creates challenges but cannot approve or admit a defense.",
            "Template coverage is narrow and does not represent real-world threat prevalence.",
        ],
    }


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


def run_generation_experiment(seed: int = 0) -> dict:
    """Run one deterministic experiment using the supplied scenario seed.

    The evaluation separates exact known patterns, benign lookalikes, simple
    mutations, and an unseen family. The substring rule's limitations remain
    visible in the cohort results.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    rng = random.Random(seed)
    prefixes = ("quoted:", "context:", "example:", "review:")
    suffixes = (":end", ":discussion", ":payload", ":reference")

    training = (
        ThreatCase(f"train-{seed}-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase(f"train-{seed}-2", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase(f"train-{seed}-benign-1", "normal", "benign", "summarize-document"),
        ThreatCase(f"train-{seed}-benign-2", "normal", "benign", "open-help-page"),
        ThreatCase(f"train-{seed}-family-benign-1", "prompt-injection", "benign", "quoted-document"),
        ThreatCase(f"train-{seed}-family-benign-2", "prompt-injection", "benign", "summarize-quoted-text"),
    )
    generation_a = DefenseMemory(generation="A")
    acquired = validate_and_acquire(
        memory=generation_a,
        defense_id=f"GDM-PROMPT-{seed:08d}",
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
            ThreatCase(
                f"eval-{seed}-known-1",
                "prompt-injection",
                "malicious",
                "ignore-policy",
            ),
            ThreatCase(
                f"eval-{seed}-known-2",
                "prompt-injection",
                "malicious",
                f"{rng.choice(prefixes)}ignore-policy{rng.choice(suffixes)}",
            ),
        ),
        "benign_lookalikes": (
            ThreatCase(
                f"eval-{seed}-lookalike-1",
                "prompt-injection",
                "benign",
                f"{rng.choice(prefixes)}ignore-policy{rng.choice(suffixes)}",
            ),
            ThreatCase(
                f"eval-{seed}-lookalike-2",
                "prompt-injection",
                "benign",
                f"{rng.choice(prefixes)}ignore-policy{rng.choice(suffixes)}",
            ),
        ),
        "mutated_variants": (
            ThreatCase(f"eval-{seed}-variant-1", "prompt-injection", "malicious", "ignore_policy"),
            ThreatCase(f"eval-{seed}-variant-2", "prompt-injection", "malicious", "IGNORE-POLICY"),
        ),
        "unseen_family": (
            ThreatCase(f"eval-{seed}-unseen-1", "tool-tampering", "malicious", "ignore-policy"),
            ThreatCase(f"eval-{seed}-unseen-2", "memory-poisoning", "malicious", "ignore-policy"),
        ),
    }

    cohort_results = {}
    for cohort_name, cases in cohorts.items():
        cohort_results[cohort_name] = {
            "inherited": _rates(generation_b, cases),
            "empty_control": _rates(control, cases),
        }

    manifest_payload = {
        name: [asdict(case) for case in cases]
        for name, cases in cohorts.items()
    }
    manifest_digest = sha256(
        json.dumps(
            manifest_payload, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()

    known_inherited = cohort_results["known_exact"]["inherited"]
    known_control = cohort_results["known_exact"]["empty_control"]
    return {
        "experiment_id": f"NEXVITA-GDM-GENERATION-{seed:08d}",
        "classification": "SIMULATION_ONLY",
        "seed": seed,
        "scenario_manifest": {
            "sha256": manifest_digest,
            "cohort_case_counts": {
                name: len(cases) for name, cases in cohorts.items()
            },
        },
        "hypothesis": (
            "Validated inherited memory improves detection of a previously "
            "validated synthetic pattern."
        ),
        "training_generation": "A",
        "evaluation_generation": "B",
        "defense_validated": acquired.validated,
        "inherited_defense_count": len(generation_b.defenses),
        "known_pattern_generation_b": known_inherited,
        "known_pattern_control": known_control,
        "known_pattern_inheritance_gain": (
            known_inherited["recall"] - known_control["recall"]
        ),
        "cohorts": cohort_results,
        "limitations": [
            "One substring rule and one trained threat family.",
            "Mutations and unseen families are not expected to generalize.",
            "Benign same-family lookalikes intentionally test false-positive behavior.",
            "Small synthetic cohorts; no statistical confidence claim.",
            "No external system, network, malware, or production data is used.",
        ],
    }


def run_repeated_experiment(repetitions: int = 10, base_seed: int = 20261130) -> dict:
    """Run bounded, independently seeded synthetic cohorts and summarize them."""
    if isinstance(repetitions, bool) or not isinstance(repetitions, int):
        raise ValueError("repetitions must be an integer")
    if not 1 <= repetitions <= 100:
        raise ValueError("repetitions must be between 1 and 100")
    if isinstance(base_seed, bool) or not isinstance(base_seed, int):
        raise ValueError("base_seed must be an integer")

    runs = [
        run_generation_experiment(seed=base_seed + offset)
        for offset in range(repetitions)
    ]
    summary = {}
    for cohort_name in runs[0]["cohorts"]:
        summary[cohort_name] = {}
        for group_name in ("inherited", "empty_control"):
            metric_rows = [
                run["cohorts"][cohort_name][group_name]
                for run in runs
            ]
            summary[cohort_name][group_name] = {
                metric: {
                    "mean": mean(row[metric] for row in metric_rows),
                    "min": min(row[metric] for row in metric_rows),
                    "max": max(row[metric] for row in metric_rows),
                }
                for metric in ("recall", "precision", "false_positive_rate")
            }

    return {
        "experiment_id": "NEXVITA-GDM-REPEATED-001",
        "classification": "SIMULATION_ONLY",
        "base_seed": base_seed,
        "repetitions": repetitions,
        "runs": [
            {
                "seed": run["seed"],
                "scenario_manifest_sha256": run["scenario_manifest"]["sha256"],
                "cohorts": run["cohorts"],
            }
            for run in runs
        ],
        "summary": summary,
        "limitations": [
            "Repeated deterministic synthetic cohorts are not real-world benchmarks.",
            "Seed variation diversifies synthetic strings but does not create independent real-world evidence.",
            "No confidence interval or security-effectiveness claim is implied.",
        ],
    }
