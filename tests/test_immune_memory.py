from nexvita_immune.memory import DefenseMemory, ThreatCase, validate_and_acquire


def test_generation_inherits_only_validated_defenses():
    cases = [
        ThreatCase("case-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("case-2", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("benign-1", "prompt-injection", "benign", "ordinary-request"),
        ThreatCase("benign-2", "prompt-injection", "benign", "quoted-document"),
    ]

    memory = DefenseMemory()
    record = validate_and_acquire(
        memory=memory,
        defense_id="DEF-001",
        threat_family="prompt-injection",
        indicator="ignore-policy",
        evidence_cases=cases,
        minimum_threat_cases=2,
        maximum_false_positive_rate=0.0,
    )

    child = memory.inherit(generation="B")

    assert record.validated is True
    assert record.benign_cases == 2
    assert child.generation == "B"
    assert child.detect(ThreatCase("new-1", "prompt-injection", "malicious", "ignore-policy"))


def test_unvalidated_defense_is_not_inherited():
    memory = DefenseMemory()
    cases = [
        ThreatCase("case-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("benign-1", "normal", "benign", "ignore-policy"),
    ]

    record = validate_and_acquire(
        memory=memory,
        defense_id="DEF-002",
        threat_family="prompt-injection",
        indicator="ignore-policy",
        evidence_cases=cases,
        minimum_threat_cases=2,
        maximum_false_positive_rate=0.0,
    )

    child = memory.inherit(generation="B")

    assert record.validated is False
    assert child.defenses == ()


def test_memory_detects_tampering():
    memory = DefenseMemory()
    cases = [
        ThreatCase("case-1", "tool-tampering", "malicious", "tool-schema-changed"),
        ThreatCase("case-2", "tool-tampering", "malicious", "tool-schema-changed"),
        ThreatCase("tool-benign-1", "tool-tampering", "benign", "ordinary-tool-call"),
        ThreatCase("tool-benign-2", "tool-tampering", "benign", "documented-schema"),
    ]
    validate_and_acquire(
        memory=memory,
        defense_id="DEF-003",
        threat_family="tool-tampering",
        indicator="tool-schema-changed",
        evidence_cases=cases,
        minimum_threat_cases=2,
        maximum_false_positive_rate=0.0,
    )

    record = memory.export_records()[0]
    assert DefenseMemory.verify_record(record) is True
    record["indicator"] = "different-indicator"
    assert DefenseMemory.verify_record(record) is False

import pytest

from nexvita_immune.memory import DefenseMemory, ThreatCase, validate_and_acquire


def test_same_family_benign_lookalike_blocks_candidate_acquisition():
    memory = DefenseMemory()
    cases = [
        ThreatCase("attack-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("attack-2", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("benign-lookalike-1", "prompt-injection", "benign", "quoted-ignore-policy"),
        ThreatCase("benign-lookalike-2", "prompt-injection", "benign", "ignore-policy-in-example"),
    ]

    record = validate_and_acquire(
        memory=memory,
        defense_id="DEF-LOOKALIKE",
        threat_family="prompt-injection",
        indicator="ignore-policy",
        evidence_cases=cases,
        minimum_threat_cases=2,
        maximum_false_positive_rate=0.0,
    )

    assert record.validated is False
    assert record.benign_cases == 2
    assert record.false_positive_rate == 1.0
    assert memory.defenses == ()


def test_duplicate_evidence_case_ids_are_rejected():
    memory = DefenseMemory()
    cases = [
        ThreatCase("duplicate", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("duplicate", "prompt-injection", "malicious", "ignore-policy"),
    ]

    with pytest.raises(ValueError, match="unique"):
        validate_and_acquire(
            memory=memory,
            defense_id="DEF-DUPLICATE",
            threat_family="prompt-injection",
            indicator="ignore-policy",
            evidence_cases=cases,
        )


def test_unrelated_benign_cases_cannot_replace_same_family_controls():
    memory = DefenseMemory()
    cases = [
        ThreatCase("attack-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("attack-2", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("normal-1", "normal", "benign", "ordinary-request"),
        ThreatCase("normal-2", "normal", "benign", "help-page"),
    ]
    record = validate_and_acquire(
        memory=memory,
        defense_id="DEF-NO-FAMILY-CONTROLS",
        threat_family="prompt-injection",
        indicator="ignore-policy",
        evidence_cases=cases,
    )
    assert record.validated is False
    assert record.benign_cases == 0
    assert memory.defenses == ()


def test_family_specific_false_positive_rate_uses_matching_controls():
    memory = DefenseMemory()
    cases = [
        ThreatCase("attack-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("attack-2", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("family-benign-1", "prompt-injection", "benign", "ordinary-request"),
        ThreatCase("family-benign-2", "prompt-injection", "benign", "quoted-document"),
        ThreatCase("unrelated-benign", "normal", "benign", "ignore-policy"),
    ]
    record = validate_and_acquire(
        memory=memory,
        defense_id="DEF-FAMILY-CONTROLS",
        threat_family="prompt-injection",
        indicator="ignore-policy",
        evidence_cases=cases,
    )
    assert record.validated is True
    assert record.false_positive_rate == 0.0
    assert record.benign_cases == 2
