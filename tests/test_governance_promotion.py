from hashlib import sha256
import json

import pytest

from nexvita_immune.ledger import AppendOnlyDefenseLedger
from nexvita_immune.memory import DefenseMemory, ThreatCase, validate_and_acquire
from nexvita_immune.maturity import assess_capability_readiness
from nexvita_immune.provenance import create_evidence_provenance
from nexvita_governance.promotion import (
    PromotionAuthorizationError,
    authorize_capability_promotion,
)


TIMESTAMP = "2026-12-01T00:00:00Z"
COMMIT_SHA = "a" * 40


def _record(family: str, defense_id: str):
    indicator = f"signal-{family}"
    memory = DefenseMemory(generation="A")
    cases = [
        ThreatCase(f"{defense_id}-m1", family, "malicious", indicator),
        ThreatCase(f"{defense_id}-m2", family, "malicious", f"prefix-{indicator}"),
        ThreatCase(f"{defense_id}-b1", family, "benign", "ordinary-example"),
        ThreatCase(f"{defense_id}-b2", family, "benign", "normal-operation"),
    ]
    return validate_and_acquire(memory, defense_id, family, indicator, cases)


def _ready_report(tmp_path):
    ledger = AppendOnlyDefenseLedger(tmp_path / "gdm.jsonl")
    ledger.create_generation("A", parent_generation=None)
    ledger.acquire(_record("prompt-injection", "DEF-PI"))
    ledger.acquire(_record("tool-tampering", "DEF-TT"))
    return assess_capability_readiness(
        ledger,
        generation="A",
        capability_id="capability-governance-demo",
        risk_tier="low",
        required_threat_families=["prompt-injection", "tool-tampering"],
        requested_permissions=["read"],
        permission_ceiling=["read", "write"],
    )


def _evidence(report, reviewer_login="independent-reviewer"):
    return create_evidence_provenance(
        evidence_id="EVIDENCE-MATURITY-001",
        source_type="capability_maturity_report",
        source_reference="repo:zopair/NEXVITA/artifacts/maturity-report.json",
        content_sha256=report["report_sha256"],
        collected_at_utc=TIMESTAMP,
        collector_id="github:123",
        acquisition_method="maturity_report_sha256",
        review_status="accepted",
        reviewer_id=reviewer_login,
        reviewed_at_utc=TIMESTAMP,
    )


def _review(
    reviewer_id=456,
    reviewer_login="independent-reviewer",
    commit_sha=COMMIT_SHA,
    pr_number=21,
    review_id=9001,
):
    return {
        "id": review_id,
        "user": {"id": reviewer_id, "login": reviewer_login},
        "state": "APPROVED",
        "commit_id": commit_sha,
        "submitted_at": TIMESTAMP,
        "pull_request_url": f"https://api.github.com/repos/zopair/NEXVITA/pulls/{pr_number}",
        "html_url": f"https://github.com/zopair/NEXVITA/pull/{pr_number}#pullrequestreview-{review_id}",
    }


def _authorize(report, evidence=None, review=None, **overrides):
    args = {
        "evidence_record": evidence or _evidence(report),
        "repository_full_name": "zopair/NEXVITA",
        "pull_request_number": 21,
        "allowed_reviewer_account_ids": [456],
        "collector_account_id": 123,
        "expected_commit_sha": COMMIT_SHA,
        "review_payload": review or _review(),
    }
    args.update(overrides)
    return authorize_capability_promotion(report, **args)


def test_authorized_independent_review_approves_promotion_not_execution(tmp_path):
    report = _ready_report(tmp_path)

    result = _authorize(report)

    assert result["promotion_approved"] is True
    assert result["capability_id"] == report["capability_id"]
    assert result["maturity_report_sha256"] == report["report_sha256"]
    assert result["review_attestation"]["reviewer_account_id"] == 456
    assert result["execution_permitted"] is False


def test_tampered_maturity_report_is_rejected(tmp_path):
    report = _ready_report(tmp_path)
    report["risk_tier"] = "critical"

    with pytest.raises(PromotionAuthorizationError, match="maturity report"):
        _authorize(report)


def test_blocked_or_noneligible_maturity_report_cannot_be_approved(tmp_path):
    report = _ready_report(tmp_path)
    report["readiness"] = "blocked"
    report["promotion_eligible"] = False
    payload = {key: value for key, value in report.items() if key != "report_sha256"}
    report["report_sha256"] = sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()

    with pytest.raises(PromotionAuthorizationError, match="not promotion eligible"):
        _authorize(report)


def test_collector_cannot_approve_own_maturity_evidence(tmp_path):
    report = _ready_report(tmp_path)
    evidence = _evidence(report, reviewer_login="collector")
    review = _review(reviewer_id=123, reviewer_login="collector")

    with pytest.raises(PromotionAuthorizationError, match="cannot review their own"):
        _authorize(report, evidence=evidence, review=review, allowed_reviewer_account_ids=[123])


def test_unallowlisted_reviewer_is_rejected(tmp_path):
    report = _ready_report(tmp_path)
    evidence = _evidence(report, reviewer_login="unlisted-reviewer")
    review = _review(reviewer_id=789, reviewer_login="unlisted-reviewer")

    with pytest.raises(PromotionAuthorizationError, match="not authorized"):
        _authorize(report, evidence=evidence, review=review)


def test_review_must_target_exact_commit_and_pull_request(tmp_path):
    report = _ready_report(tmp_path)
    wrong_commit = _review(commit_sha="b" * 40)
    with pytest.raises(PromotionAuthorizationError, match="expected commit"):
        _authorize(report, review=wrong_commit)

    wrong_pr = _review(pr_number=22)
    with pytest.raises(PromotionAuthorizationError, match="requested PR"):
        _authorize(report, review=wrong_pr)


def test_evidence_must_bind_exact_maturity_report_digest(tmp_path):
    report = _ready_report(tmp_path)
    evidence = _evidence(report)
    evidence["content_sha256"] = "f" * 64

    with pytest.raises(PromotionAuthorizationError, match="[Ee]vidence provenance"):
        _authorize(report, evidence=evidence)


def test_forged_ready_flag_cannot_override_failed_coverage(tmp_path):
    report = _ready_report(tmp_path)
    report["coverage"]["tool-tampering"]["passed"] = False
    payload = {key: value for key, value in report.items() if key != "report_sha256"}
    report["report_sha256"] = sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()

    with pytest.raises(PromotionAuthorizationError, match="not promotion eligible"):
        _authorize(report)
