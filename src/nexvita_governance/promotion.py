"""GitHub-review-backed capability promotion authorization.

This module issues an advisory promotion approval only. It never executes or
deploys a capability and does not authenticate a reviewer's legal identity.
"""
from __future__ import annotations

from hashlib import sha256
import json
from typing import Any

from nexvita_immune.provenance import (
    ProvenanceError,
    verify_github_review_attestation,
    verify_evidence_provenance,
)


class PromotionAuthorizationError(ValueError):
    """Raised when maturity evidence or independent approval is insufficient."""


_MATURITY_REPORT_FIELDS = {
    "schema_version",
    "classification",
    "capability_id",
    "generation",
    "risk_tier",
    "required_threat_families",
    "evidence_thresholds",
    "coverage",
    "permission_check",
    "ledger_head_sha256",
    "readiness",
    "promotion_eligible",
    "approval_required",
    "execution_permitted",
    "report_sha256",
}


def _verify_maturity_report(report: dict[str, Any]) -> bool:
    if not isinstance(report, dict) or set(report) != _MATURITY_REPORT_FIELDS:
        return False
    supplied = report.get("report_sha256")
    if not isinstance(supplied, str) or len(supplied) != 64:
        return False
    payload = {key: value for key, value in report.items() if key != "report_sha256"}
    try:
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
    except (TypeError, ValueError):
        return False
    return sha256(encoded).hexdigest() == supplied


def authorize_capability_promotion(
    maturity_report: dict[str, Any],
    *,
    evidence_record: dict[str, Any],
    repository_full_name: str,
    pull_request_number: int,
    allowed_reviewer_account_ids: list[int],
    collector_account_id: int,
    expected_commit_sha: str,
    review_payload: dict[str, Any],
) -> dict[str, Any]:
    """Approve a promotion review only after independent GitHub review evidence.

    The maturity report must be committed in the exact PR revision reviewed by
    GitHub. Evidence provenance must bind to the report digest. The reviewer
    must be allowlisted and distinct from the evidence collector.
    """
    if not _verify_maturity_report(maturity_report):
        raise PromotionAuthorizationError("Capability maturity report integrity is invalid")
    coverage = maturity_report.get("coverage")
    permission_check = maturity_report.get("permission_check")
    required_families = maturity_report.get("required_threat_families")
    if (
        maturity_report.get("classification") != "SIMULATION_ONLY"
        or maturity_report.get("readiness") != "ready"
        or maturity_report.get("promotion_eligible") is not True
        or maturity_report.get("approval_required") is not True
        or maturity_report.get("execution_permitted") is not False
        or not isinstance(coverage, dict)
        or not coverage
        or not isinstance(required_families, list)
        or set(required_families) != set(coverage)
        or any(not isinstance(item, dict) or item.get("passed") is not True for item in coverage.values())
        or not isinstance(permission_check, dict)
        or permission_check.get("passed") is not True
        or permission_check.get("exceeded_permissions") != []
    ):
        raise PromotionAuthorizationError("Capability is not promotion eligible")

    if (
        not isinstance(evidence_record, dict)
        or evidence_record.get("source_type") != "capability_maturity_report"
        or evidence_record.get("content_sha256") != maturity_report["report_sha256"]
        or evidence_record.get("review_status") != "accepted"
        or not verify_evidence_provenance(evidence_record)
    ):
        raise PromotionAuthorizationError(
            "Evidence provenance does not bind an accepted review to this maturity report"
        )

    try:
        review_attestation = verify_github_review_attestation(
            repository_full_name=repository_full_name,
            pull_request_number=pull_request_number,
            allowed_reviewer_account_ids=allowed_reviewer_account_ids,
            collector_account_id=collector_account_id,
            evidence_record=evidence_record,
            expected_commit_sha=expected_commit_sha,
            review_payload=review_payload,
        )
    except ProvenanceError as exc:
        raise PromotionAuthorizationError(
            f"Independent promotion review verification failed: {exc}"
        ) from exc

    authorization_payload = {
        "schema_version": "1.0",
        "classification": "SIMULATION_ONLY",
        "promotion_approved": True,
        "capability_id": maturity_report["capability_id"],
        "generation": maturity_report["generation"],
        "maturity_report_sha256": maturity_report["report_sha256"],
        "review_attestation": review_attestation,
        "authorization_scope": "promotion_review_only",
        "execution_permitted": False,
    }
    authorization = dict(authorization_payload)
    authorization["authorization_sha256"] = sha256(
        json.dumps(
            authorization_payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()
    return authorization
