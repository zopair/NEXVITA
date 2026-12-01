from dataclasses import asdict
import json

import pytest

from nexvita_healthcare.history import build_history_snapshot, verify_history_snapshot
from nexvita_immune.ledger import AppendOnlyDefenseLedger

from nexvita_healthcare.immune_recovery import (
    ImmuneRecoveryError,
    simulate_immune_governed_transplant,
    simulate_immune_governed_transplant_from_ledger,
)
from nexvita_immune.memory import DefenseMemory, DefenseRecord, ThreatCase, validate_and_acquire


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
    assert receipt["old_component_trust"] == "quarantined"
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


def test_ledger_backed_transplant_uses_only_active_defenses_for_generation(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    prompt_defense = _defense("prompt_injection", "DEF-PI-LEDGER")
    tool_defense = _defense("tool_tampering", "DEF-TT-LEDGER")
    ledger.acquire(DefenseRecord(**prompt_defense))
    ledger.acquire(DefenseRecord(**tool_defense))

    result = simulate_immune_governed_transplant_from_ledger(
        ledger,
        "A",
        _failed_component(),
        _replacement(),
        ["prompt_injection", "tool_tampering"],
        _history(),
        event_id="HIST-LEDGER-001",
        occurred_at_utc="2026-12-01T00:10:00Z",
        isolated=True,
        evidence_preserved=True,
        state_migration_compatible=True,
        cutover_passes=True,
    )

    assert result["transplant_receipt"]["inherited_defense_ids"] == [
        "DEF-PI-LEDGER",
        "DEF-TT-LEDGER",
    ]
    assert result["transplant_receipt"]["gdm_generation"] == "A"
    assert result["transplant_receipt"]["gdm_ledger_head_sha256"] == ledger.head_event_sha256


def test_ledger_backed_transplant_fails_closed_when_required_defense_is_revoked(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    prompt_defense = _defense("prompt_injection", "DEF-PI-REVOKE")
    tool_defense = _defense("tool_tampering", "DEF-TT-REVOKE")
    ledger.acquire(DefenseRecord(**prompt_defense))
    ledger.acquire(DefenseRecord(**tool_defense))
    ledger.revoke("DEF-TT-REVOKE", "Synthetic regression discovered")

    with pytest.raises(ImmuneRecoveryError, match="missing required threat families"):
        simulate_immune_governed_transplant_from_ledger(
            ledger,
            "A",
            _failed_component(),
            _replacement(),
            ["prompt_injection", "tool_tampering"],
            _history(),
            event_id="HIST-LEDGER-002",
            occurred_at_utc="2026-12-01T00:15:00Z",
            isolated=True,
            evidence_preserved=True,
            state_migration_compatible=True,
            cutover_passes=True,
        )


def test_ledger_backed_transplant_rejects_tampered_ledger(tmp_path):
    path = tmp_path / "gdm.jsonl"
    ledger = AppendOnlyDefenseLedger(path)
    ledger.create_generation("A", parent_generation=None)
    ledger.acquire(DefenseRecord(**_defense("prompt_injection", "DEF-PI-TAMPER")))
    ledger.acquire(DefenseRecord(**_defense("tool_tampering", "DEF-TT-TAMPER")))
    lines = path.read_text().splitlines()
    event = json.loads(lines[-1])
    event["payload"]["record"]["indicator"] = "tampered"
    lines[-1] = json.dumps(event)
    path.write_text(chr(10).join(lines) + chr(10))

    with pytest.raises(ImmuneRecoveryError, match="verified active GDM"):
        simulate_immune_governed_transplant_from_ledger(
            ledger,
            "A",
            _failed_component(),
            _replacement(),
            ["prompt_injection", "tool_tampering"],
            _history(),
            event_id="HIST-LEDGER-003",
            occurred_at_utc="2026-12-01T00:20:00Z",
            isolated=True,
            evidence_preserved=True,
            state_migration_compatible=True,
            cutover_passes=True,
        )



def test_incompatible_migration_keeps_failed_component_quarantined():
    result = _run(state_migration_compatible=False)
    receipt = result["transplant_receipt"]

    assert receipt["status"] == "aborted"
    assert receipt["replacement_active"] is False
    assert receipt["old_component_trust"] == "quarantined"
    assert receipt["service_state"] == "degraded_safe"
    assert receipt["rollback_performed"] is False
