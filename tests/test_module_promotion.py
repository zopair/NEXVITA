from hashlib import sha256
import json

import pytest

from nexvita_immune.ledger import AppendOnlyDefenseLedger
from nexvita_immune.memory import DefenseMemory, ThreatCase, validate_and_acquire
from nexvita_immune.maturity import assess_capability_readiness
from nexvita_immune.provenance import create_evidence_provenance
from nexvita_governance.promotion import (
    PromotionAuthorizationError,
    authorize_module_promotion,
)


TIMESTAMP = "2026-12-01T00:00:00Z"
COMMIT_SHA = "a" * 40
ARTIFACT_SHA = "d" * 64


def _manifest():
    return {
        "module_id": "nexvita.example.health-sensor",
        "name": "Example Health Sensor",
        "purpose": "Emit synthetic component health observations",
        "version": "0.1.0",
        "contract_version": "0.1",
        "compatibility": {"nexvita": "0.1.x"},
        "inputs": [],
        "outputs": [{"name": "health_observation", "schema": "schemas/health-observation.schema.json"}],
        "permissions": [{"action": "read", "resource_scope": "contracts/health-observation.schema.json"}],
        "dependencies": [
            {"module_id": "nexvita.core.immune", "version": "0.1.x", "artifact_sha256": "b" * 64}
        ],
        "health_signals": ["status"],
        "failure_modes": ["stale_observation"],
        "recovery": {"strategy": "disable_sensor"},
        "evidence": {
            "status": "validated",
            "tests": [{"name": "unit", "result": "passed", "report_sha256": "c" * 64}],
        },
        "integrity": {"algorithm": "sha256", "artifact_hash": ARTIFACT_SHA},
        "lineage": {"generation": "A", "source_revision": COMMIT_SHA, "parent_artifacts": []},
    }


def _maturity_report(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    for family, defense_id in (
        ("prompt-injection", "DEF-PI"),
        ("tool-tampering", "DEF-TT"),
    ):
        indicator = f"signal-{family}"
        memory = DefenseMemory(generation="A")
        record = validate_and_acquire(
            memory,
            defense_id,
            family,
            indicator,
            [
                ThreatCase(f"{defense_id}-m1", family, "malicious", indicator),
                ThreatCase(f"{defense_id}-m2", family, "malicious", f"prefix-{indicator}"),
                ThreatCase(f"{defense_id}-b1", family, "benign", "ordinary"),
                ThreatCase(f"{defense_id}-b2", family, "benign", "normal"),
            ],
        )
        ledger.acquire(record)
    return assess_capability_readiness(
        ledger,
        generation="A",
        capability_id="nexvita.example.health-sensor",
        risk_tier="low",
        required_threat_families=["prompt-injection", "tool-tampering"],
        requested_permissions=["read"],
        permission_ceiling=["read", "write"],
    )


def _bundle_digest(manifest, maturity_report):
    manifest_digest = sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    payload = {
        "schema_version": "1.0",
        "module_id": manifest["module_id"],
        "module_manifest_sha256": manifest_digest,
        "artifact_sha256": ARTIFACT_SHA,
        "maturity_report_sha256": maturity_report["report_sha256"],
    }
    return sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def _evidence(bundle_sha256):
    return create_evidence_provenance(
        evidence_id="MODULE-PROMOTION-001",
        source_type="module_promotion_bundle",
        source_reference="repo:zopair/NEXVITA/artifacts/module-promotion-bundle.json",
        content_sha256=bundle_sha256,
        collected_at_utc=TIMESTAMP,
        collector_id="github:123",
        acquisition_method="promotion_bundle_sha256",
        review_status="accepted",
        reviewer_id="independent-reviewer",
        reviewed_at_utc=TIMESTAMP,
    )


def _review():
    return {
        "id": 9002,
        "user": {"id": 456, "login": "independent-reviewer"},
        "state": "APPROVED",
        "commit_id": COMMIT_SHA,
        "submitted_at": TIMESTAMP,
        "pull_request_url": "https://api.github.com/repos/zopair/NEXVITA/pulls/22",
        "html_url": "https://github.com/zopair/NEXVITA/pull/22#pullrequestreview-9002",
    }


def _authorize(manifest, maturity_report, evidence_record, **overrides):
    args = {
        "supported_contract_versions": ["0.1"],
        "nexvita_version": "0.1.4",
        "permission_ceiling": [
            {"action": "read", "resource_scope": "contracts/health-observation.schema.json"}
        ],
        "available_dependencies": {
            "nexvita.core.immune": {"version": "0.1.2", "artifact_sha256": "b" * 64}
        },
        "actual_artifact_sha256": ARTIFACT_SHA,
        "evidence_record": evidence_record,
        "repository_full_name": "zopair/NEXVITA",
        "pull_request_number": 22,
        "allowed_reviewer_account_ids": [456],
        "collector_account_id": 123,
        "expected_commit_sha": COMMIT_SHA,
        "review_payload": _review(),
    }
    args.update(overrides)
    return authorize_module_promotion(manifest, maturity_report, **args)


def test_module_promotion_requires_contract_maturity_and_independent_review(tmp_path):
    manifest = _manifest()
    maturity = _maturity_report(tmp_path)
    evidence = _evidence(_bundle_digest(manifest, maturity))

    result = _authorize(manifest, maturity, evidence)

    assert result["promotion_approved"] is True
    assert result["module_id"] == manifest["module_id"]
    assert result["maturity_report_sha256"] == maturity["report_sha256"]
    assert result["execution_permitted"] is False
    assert result["authorization_scope"] == "promotion_review_only"


def test_invalid_module_contract_blocks_promotion(tmp_path):
    manifest = _manifest()
    manifest["permissions"].append({"action": "network", "resource_scope": "external/*"})
    maturity = _maturity_report(tmp_path)
    evidence = _evidence(_bundle_digest(manifest, maturity))

    with pytest.raises(PromotionAuthorizationError, match="[Mm]odule contract"):
        _authorize(manifest, maturity, evidence)


def test_module_and_maturity_capability_ids_must_match(tmp_path):
    manifest = _manifest()
    maturity = _maturity_report(tmp_path)
    maturity["capability_id"] = "nexvita.other.module"
    payload = {key: value for key, value in maturity.items() if key != "report_sha256"}
    maturity["report_sha256"] = sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    evidence = _evidence(_bundle_digest(manifest, maturity))

    with pytest.raises(PromotionAuthorizationError, match="module_id"):
        _authorize(manifest, maturity, evidence)


def test_module_artifact_bytes_must_match_manifest_digest(tmp_path):
    manifest = _manifest()
    maturity = _maturity_report(tmp_path)
    evidence = _evidence(_bundle_digest(manifest, maturity))

    with pytest.raises(PromotionAuthorizationError, match="artifact digest"):
        _authorize(manifest, maturity, evidence, actual_artifact_sha256="f" * 64)


def test_promotion_evidence_must_bind_exact_bundle_digest(tmp_path):
    manifest = _manifest()
    maturity = _maturity_report(tmp_path)
    evidence = _evidence("f" * 64)

    with pytest.raises(PromotionAuthorizationError, match="promotion bundle"):
        _authorize(manifest, maturity, evidence)


def test_experimental_module_cannot_receive_promotion_authorization(tmp_path):
    manifest = _manifest()
    manifest["evidence"]["status"] = "experimental"
    maturity = _maturity_report(tmp_path)
    evidence = _evidence(_bundle_digest(manifest, maturity))

    with pytest.raises(PromotionAuthorizationError, match="validated or approved"):
        _authorize(manifest, maturity, evidence)


def test_malformed_maturity_family_list_fails_closed(tmp_path):
    manifest = _manifest()
    maturity = _maturity_report(tmp_path)
    maturity["required_threat_families"] = [{}]
    payload = {key: value for key, value in maturity.items() if key != "report_sha256"}
    maturity["report_sha256"] = sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    evidence = _evidence(_bundle_digest(manifest, maturity))

    with pytest.raises(PromotionAuthorizationError, match="not promotion eligible"):
        _authorize(manifest, maturity, evidence)
