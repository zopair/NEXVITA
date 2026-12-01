from dataclasses import asdict

import pytest

from nexvita_healthcare.history import build_history_snapshot, verify_history_snapshot
from nexvita_healthcare.immune_recovery import (
    ImmuneRecoveryError,
    simulate_immune_governed_transplant,
)
from nexvita_immune.memory import DefenseMemory, ThreatCase, validate_and_acquire


TIMESTAMP = "2026-12-01T00:00:00Z"


def _defense(family: str, defense_id: str):
    memory = DefenseMemory(generation="A")
    cases = [
        ThreatCase(f"{defense_id}-m1", family, "malicious", "known-signal"),
        ThreatCase(f"{defense_id}-m2", family, "malicious", "known-signal-variant"),
        ThreatCase(f"{defense_id}-b1", family, "benign", "ordinary-activity"),
        ThreatCase(f"{defense_id}-b2", family, "benign", "normal-operation"),
    ]
    return asdict(
        validate_and_acquire(
            memory,
            defense_id=defense_id,
            threat_family=family,
            indicator="known-signal",
            evidence_cases=cases,
        )
    )


def _history():
    return build_history_snapshot([
        {
            "event_id": "HIST-001",
            "event_type": "observation",
            "component_id": "organ-A",
            "occurred_at_utc": TIMESTAMP,
            "source_record_sha256": "a" * 64,
            "outcome": "synthetic_integrity_anomaly",
        }
    ])


def _failed_component():
    return {
        "component_id": "organ-A",
        "trust_status": "compromised",
        "permissions": ["read", "write", "network"],
    }


def _replacement():
    return {
        "component_id": "organ-B",
        "contract_version": "0.1",
        "compatible": True,
        "integrity_verified": True,
        "tests_passed": True,
        "artifact_sha256": "b" * 64,
        "permissions": ["read", "write"],
    }


def _run(**overrides):
    args = {
        "failed_component": _failed_component(),
        "replacement": _replacement(),
        "defense_records": [
            _defense("prompt_injection", "DEF-PI"),
            _defense("tool_tampering", "DEF-TT"),
        ],
        "required_threat_families": ["prompt_injection", "tool_tampering"],
        "history_snapshot": _history(),
        "event_id": "HIST-002",
        "occurred_at_utc": "2026-12-01T00:05:00Z",
        "isolated": True,
        "evidence_preserved": True,
        "state_migration_compatible": True,
        "cutover_passes": True,
    }
    args.update(overrides)
    return simulate_immune_governed_transplant(**args)


def test_successful_transplant_inherits_verified_gdm_and_appends_history():
    previous = _history()
    result = _run(history_snapshot=previous)
    receipt = result["transplant_receipt"]

    assert receipt["status"] == "completed"
    assert receipt["immune_gate_status"] == "passed"
    assert receipt["inherited_defense_ids"] == ["DEF-PI", "DEF-TT"]
    assert receipt["replacement_active"] is True
    assert receipt["side_effects_performed"] is False
    assert previous["entry_count"] == 1
    assert verify_history_snapshot(previous) is True
    assert verify_history_snapshot(result["history_snapshot"]) is True
    assert result["history_snapshot"]["entry_count"] == 2
    assert result["history_snapshot"]["previous_snapshot_sha256"] == previous["history_sha256"]
    transplant_event = result["history_snapshot"]["events"][-1]
    assert transplant_event["event_type"] == "transplant"
    assert transplant_event["source_record_sha256"] == receipt["receipt_sha256"]
    assert receipt["defense_memory_sha256"]


def test_failed_cutover_keeps_gdm_snapshot_and_history_while_staying_isolated():
    result = _run(cutover_passes=False)
    receipt = result["transplant_receipt"]

    assert receipt["status"] == "rolled_back_to_isolated_state"
    assert receipt["replacement_active"] is False
    assert receipt["old_component_trust"] == "revoked"
    assert receipt["inherited_defense_ids"] == ["DEF-PI", "DEF-TT"]
    assert result["history_snapshot"]["events"][-1]["outcome"].startswith(
        "rolled_back_to_isolated_state"
    )
    assert verify_history_snapshot(result["history_snapshot"]) is True


def test_immune_gate_rejects_missing_required_defense_family():
    with pytest.raises(ImmuneRecoveryError, match="required threat families"):
        _run(required_threat_families=["prompt_injection", "memory_poisoning"])


def test_immune_gate_rejects_tampered_defense_record():
    record = _defense("prompt_injection", "DEF-PI")
    record["indicator"] = "changed"

    with pytest.raises(ImmuneRecoveryError, match="integrity"):
        _run(defense_records=[record, _defense("tool_tampering", "DEF-TT")])


def test_immune_gate_rejects_unvalidated_defense_even_when_hash_is_valid():
    memory = DefenseMemory(generation="A")
    candidate = validate_and_acquire(
        memory,
        defense_id="DEF-UNVALIDATED",
        threat_family="prompt_injection",
        indicator="known-signal",
        evidence_cases=[
            ThreatCase("bad-m1", "prompt_injection", "malicious", "known-signal"),
            ThreatCase("bad-m2", "prompt_injection", "malicious", "known-signal"),
            ThreatCase("bad-b1", "prompt_injection", "benign", "known-signal"),
            ThreatCase("bad-b2", "prompt_injection", "benign", "ordinary"),
        ],
    )

    with pytest.raises(ImmuneRecoveryError, match="validated"):
        _run(defense_records=[asdict(candidate), _defense("tool_tampering", "DEF-TT")])


def test_immune_gate_rejects_duplicate_defense_ids():
    record = _defense("prompt_injection", "DEF-DUP")

    with pytest.raises(ImmuneRecoveryError, match="[Dd]uplicate"):
        _run(defense_records=[record, record])


def test_transplant_is_not_attempted_with_invalid_prior_history():
    snapshot = _history()
    snapshot["events"][0]["outcome"] = "tampered"

    with pytest.raises(ImmuneRecoveryError, match="history snapshot"):
        _run(history_snapshot=snapshot)
