from dataclasses import asdict
import json

import pytest

from nexvita_immune.ledger import AppendOnlyDefenseLedger
from nexvita_immune.memory import DefenseMemory, ThreatCase, validate_and_acquire
from nexvita_immune.maturity import assess_capability_readiness


def _record(family: str, defense_id: str, generation: str = "A"):
    indicator = f"signal-{family}"
    memory = DefenseMemory(generation=generation)
    cases = [
        ThreatCase(f"{defense_id}-m1", family, "malicious", indicator),
        ThreatCase(f"{defense_id}-m2", family, "malicious", f"prefix-{indicator}"),
        ThreatCase(f"{defense_id}-b1", family, "benign", "ordinary-example"),
        ThreatCase(f"{defense_id}-b2", family, "benign", "normal-operation"),
    ]
    return validate_and_acquire(
        memory,
        defense_id=defense_id,
        threat_family=family,
        indicator=indicator,
        evidence_cases=cases,
    )


def _ledger(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    ledger.acquire(_record("prompt-injection", "DEF-PI"))
    ledger.acquire(_record("tool-tampering", "DEF-TT"))
    return ledger


def _assess(ledger, **overrides):
    args = {
        "generation": "A",
        "capability_id": "capability-demo",
        "risk_tier": "low",
        "required_threat_families": ["prompt-injection", "tool-tampering"],
        "requested_permissions": ["read"],
        "permission_ceiling": ["read", "write"],
    }
    args.update(overrides)
    return assess_capability_readiness(ledger, **args)


def test_low_risk_capability_passes_readiness_but_never_auto_executes(tmp_path):
    report = _assess(_ledger(tmp_path))

    assert report["readiness"] == "ready"
    assert report["promotion_eligible"] is True
    assert report["execution_permitted"] is False
    assert report["approval_required"] is True
    assert report["ledger_head_sha256"]
    assert report["report_sha256"]


def test_missing_required_threat_family_blocks_capability(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.revoke("DEF-TT", "Synthetic validation regression")

    report = _assess(ledger)

    assert report["readiness"] == "blocked"
    assert report["promotion_eligible"] is False
    assert report["coverage"]["tool-tampering"]["passed"] is False


def test_medium_risk_requires_more_evidence_than_current_minimal_records(tmp_path):
    report = _assess(_ledger(tmp_path), risk_tier="medium")

    assert report["readiness"] == "blocked"
    assert report["coverage"]["prompt-injection"]["minimum_threat_cases"] == 5
    assert report["coverage"]["prompt-injection"]["observed_threat_cases"] == 2


def test_permission_expansion_blocks_capability(tmp_path):
    report = _assess(
        _ledger(tmp_path),
        requested_permissions=["read", "network"],
        permission_ceiling=["read", "write"],
    )

    assert report["readiness"] == "blocked"
    assert report["permission_check"]["passed"] is False
    assert "network" in report["permission_check"]["exceeded_permissions"]


def test_report_digest_binds_the_verified_ledger_head(tmp_path):
    ledger = _ledger(tmp_path)
    first = _assess(ledger)
    ledger.revoke("DEF-TT", "Revocation changes ledger state")
    second = _assess(ledger)

    assert first["ledger_head_sha256"] != second["ledger_head_sha256"]
    assert first["report_sha256"] != second["report_sha256"]


def test_invalid_risk_tier_and_empty_requirements_fail_closed(tmp_path):
    ledger = _ledger(tmp_path)
    with pytest.raises(ValueError, match="risk_tier"):
        _assess(ledger, risk_tier="unbounded")
    with pytest.raises(ValueError, match="required_threat_families"):
        _assess(ledger, required_threat_families=[])


def test_tampered_ledger_blocks_readiness(tmp_path):
    path = tmp_path / "gdm.jsonl"
    ledger = _ledger(tmp_path)
    lines = path.read_text().splitlines()
    event = json.loads(lines[-1])
    event["payload"]["record"]["indicator"] = "tampered"
    lines[-1] = json.dumps(event)
    path.write_text(chr(10).join(lines) + chr(10))

    with pytest.raises(ValueError, match="ledger"):
        _assess(ledger)
