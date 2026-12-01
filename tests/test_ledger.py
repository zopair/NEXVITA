import json

import pytest

from nexvita_immune.ledger import AppendOnlyDefenseLedger, LedgerIntegrityError
from nexvita_immune.memory import DefenseMemory, ThreatCase, validate_and_acquire


def _validated_record():
    memory = DefenseMemory(generation="A")
    cases = [
        ThreatCase("ledger-attack-1", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("ledger-attack-2", "prompt-injection", "malicious", "ignore-policy"),
        ThreatCase("ledger-benign-1", "prompt-injection", "benign", "summarize"),
        ThreatCase("ledger-benign-2", "prompt-injection", "benign", "quoted-document"),
    ]
    return validate_and_acquire(
        memory=memory,
        defense_id="LEDGER-DEF-001",
        threat_family="prompt-injection",
        indicator="ignore-policy",
        evidence_cases=cases,
        minimum_threat_cases=2,
        maximum_false_positive_rate=0.0,
    )


def test_ledger_acquires_defense_and_records_generation_lineage(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    record = _validated_record()

    ledger.create_generation("A", parent_generation=None)
    ledger.acquire(record)
    generation = ledger.create_generation("B", parent_generation="A")

    assert ledger.verify() is True
    assert generation["payload"]["inherited_defense_ids"] == ["LEDGER-DEF-001"]
    assert len(ledger.active_defenses()) == 1


def test_revocation_preserves_history_but_removes_active_defense(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    ledger.acquire(_validated_record())

    ledger.revoke("LEDGER-DEF-001", "False-positive evidence discovered")

    assert ledger.verify() is True
    assert ledger.active_defenses() == ()
    events = [json.loads(line) for line in (tmp_path / "gdm.jsonl").read_text().splitlines()]
    assert [event["event_type"] for event in events] == [
        "generation_created",
        "defense_acquired",
        "defense_revoked",
    ]


def test_ledger_rejects_modified_event(tmp_path):
    path = tmp_path / "gdm.jsonl"
    ledger = AppendOnlyDefenseLedger(path)
    ledger.create_generation("A", parent_generation=None)

    event = json.loads(path.read_text().splitlines()[0])
    event["payload"]["generation"] = "tampered"
    path.write_text(json.dumps(event) + chr(10))

    with pytest.raises(LedgerIntegrityError):
        AppendOnlyDefenseLedger(path)


def test_ledger_rejects_unknown_parent_generation(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")

    with pytest.raises(ValueError, match="Parent generation"):
        ledger.create_generation("B", parent_generation="missing")


def test_ledger_rejects_reusing_a_revoked_defense_id(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    record = _validated_record()
    ledger.acquire(record)
    ledger.revoke(record.defense_id, "Retired")

    with pytest.raises(ValueError, match="already been used"):
        ledger.acquire(record)


def test_ledger_refuses_to_append_after_integrity_failure(tmp_path):
    path = tmp_path / "gdm.jsonl"
    ledger = AppendOnlyDefenseLedger(path)
    ledger.create_generation("A", parent_generation=None)
    event = json.loads(path.read_text().splitlines()[0])
    event["payload"]["generation"] = "altered"
    path.write_text(json.dumps(event) + chr(10))

    with pytest.raises(LedgerIntegrityError):
        ledger.create_generation("B", parent_generation=None)


def test_sibling_generations_do_not_inherit_each_others_defenses(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)

    defense_a = _validated_record()
    ledger.acquire(defense_a)
    ledger.create_generation("B", parent_generation="A")

    defense_b = validate_and_acquire(
        memory=DefenseMemory(generation="B"),
        defense_id="LEDGER-DEF-B",
        threat_family="tool-tampering",
        indicator="schema-drift",
        evidence_cases=[
            ThreatCase("b-attack-1", "tool-tampering", "malicious", "schema-drift"),
            ThreatCase("b-attack-2", "tool-tampering", "malicious", "schema-drift"),
            ThreatCase("b-benign-1", "tool-tampering", "benign", "documented-tool-call"),
            ThreatCase("b-benign-2", "tool-tampering", "benign", "stable-schema"),
        ],
    )
    ledger.acquire(defense_b)
    sibling = ledger.create_generation("C", parent_generation="A")
    child = ledger.create_generation("D", parent_generation="B")

    assert sibling["payload"]["inherited_defense_ids"] == ["LEDGER-DEF-001"]
    assert child["payload"]["inherited_defense_ids"] == [
        "LEDGER-DEF-001",
        "LEDGER-DEF-B",
    ]


def test_generation_scoped_active_defenses_exclude_sibling_and_revoked_records(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    defense_a = _validated_record()
    ledger.acquire(defense_a)
    ledger.create_generation("B", parent_generation="A")

    defense_b = validate_and_acquire(
        memory=DefenseMemory(generation="B"),
        defense_id="LEDGER-DEF-B",
        threat_family="tool-tampering",
        indicator="schema-drift",
        evidence_cases=[
            ThreatCase("b2-attack-1", "tool-tampering", "malicious", "schema-drift"),
            ThreatCase("b2-attack-2", "tool-tampering", "malicious", "schema-drift"),
            ThreatCase("b2-benign-1", "tool-tampering", "benign", "documented-tool-call"),
            ThreatCase("b2-benign-2", "tool-tampering", "benign", "stable-schema"),
        ],
    )
    ledger.acquire(defense_b)
    ledger.create_generation("C", parent_generation="A")

    assert [item["defense_id"] for item in ledger.active_defenses_for_generation("A")] == [
        "LEDGER-DEF-001"
    ]
    assert [item["defense_id"] for item in ledger.active_defenses_for_generation("B")] == [
        "LEDGER-DEF-001",
        "LEDGER-DEF-B",
    ]
    assert [item["defense_id"] for item in ledger.active_defenses_for_generation("C")] == [
        "LEDGER-DEF-001"
    ]

    ledger.revoke("LEDGER-DEF-001", "Revoked after a false-positive review")

    assert [item["defense_id"] for item in ledger.active_defenses_for_generation("A")] == []
    assert [item["defense_id"] for item in ledger.active_defenses_for_generation("B")] == [
        "LEDGER-DEF-B"
    ]
    assert [item["defense_id"] for item in ledger.active_defenses_for_generation("C")] == []


def test_generation_snapshot_binds_active_records_to_verified_ledger_head(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    ledger.acquire(_validated_record())

    snapshot = ledger.active_defense_snapshot_for_generation("A")

    assert snapshot["generation"] == "A"
    assert [item["defense_id"] for item in snapshot["active_defenses"]] == [
        "LEDGER-DEF-001"
    ]
    assert snapshot["ledger_head_sha256"] == ledger.head_event_sha256
    assert len(snapshot["ledger_head_sha256"]) == 64


def _rewrite_chain_after_test_mutation(path):
    events = [json.loads(line) for line in path.read_text().splitlines()]
    previous_hash = "0" * 64
    for event in events:
        event["previous_event_sha256"] = previous_hash
        event["event_sha256"] = AppendOnlyDefenseLedger._event_digest(event)
        previous_hash = event["event_sha256"]
    path.write_text(chr(10).join(json.dumps(event) for event in events) + chr(10))


def test_ledger_rejects_unknown_event_type_even_with_recomputed_chain(tmp_path):
    path = tmp_path / "gdm.jsonl"
    ledger = AppendOnlyDefenseLedger(path)
    ledger.create_generation("A", parent_generation=None)

    event = json.loads(path.read_text().splitlines()[0])
    event["event_type"] = "unrecognized_event"
    path.write_text(json.dumps(event) + chr(10))
    _rewrite_chain_after_test_mutation(path)

    with pytest.raises(LedgerIntegrityError, match="event type"):
        AppendOnlyDefenseLedger(path)


def test_ledger_rejects_modified_defense_record_even_with_recomputed_chain(tmp_path):
    path = tmp_path / "gdm.jsonl"
    ledger = AppendOnlyDefenseLedger(path)
    ledger.create_generation("A", parent_generation=None)
    ledger.acquire(_validated_record())

    events = [json.loads(line) for line in path.read_text().splitlines()]
    events[1]["payload"]["record"]["indicator"] = "rewritten-indicator"
    path.write_text(chr(10).join(json.dumps(event) for event in events) + chr(10))
    _rewrite_chain_after_test_mutation(path)

    with pytest.raises(LedgerIntegrityError, match="defense record"):
        AppendOnlyDefenseLedger(path)


def test_ledger_rejects_sibling_defense_injected_into_generation_manifest(tmp_path):
    path = tmp_path / "gdm.jsonl"
    ledger = AppendOnlyDefenseLedger(path)
    ledger.create_generation("A", parent_generation=None)
    ledger.acquire(_validated_record())
    ledger.create_generation("B", parent_generation="A")
    sibling_defense = validate_and_acquire(
        memory=DefenseMemory(generation="B"),
        defense_id="LEDGER-SIBLING-ONLY",
        threat_family="tool-tampering",
        indicator="schema-drift",
        evidence_cases=[
            ThreatCase("s-attack-1", "tool-tampering", "malicious", "schema-drift"),
            ThreatCase("s-attack-2", "tool-tampering", "malicious", "schema-drift"),
            ThreatCase("s-benign-1", "tool-tampering", "benign", "documented-call"),
            ThreatCase("s-benign-2", "tool-tampering", "benign", "stable-call"),
        ],
    )
    ledger.acquire(sibling_defense)
    sibling = ledger.create_generation("C", parent_generation="A")

    events = [json.loads(line) for line in path.read_text().splitlines()]
    sibling_event = events[-1]
    sibling_event["payload"]["inherited_defense_ids"].append("LEDGER-SIBLING-ONLY")
    path.write_text(chr(10).join(json.dumps(event) for event in events) + chr(10))
    _rewrite_chain_after_test_mutation(path)

    with pytest.raises(LedgerIntegrityError, match="[Gg]eneration inheritance"):
        AppendOnlyDefenseLedger(path)
