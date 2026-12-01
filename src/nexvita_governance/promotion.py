"""GitHub-review-backed capability promotion authorization.

This module issues an advisory promotion approval only. It never executes or
deploys a capability and does not authenticate a reviewer's legal identity.
"""
from __future__ import annotations

from hashlib import sha256
import json
from typing import Any

from .module_contract import validate_module_manifest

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



def _is_ready_maturity_report(report: dict[str, Any]) -> bool:
    if not _verify_maturity_report(report):
        return False
    coverage = report.get("coverage")
    permission_check = report.get("permission_check")
    required_families = report.get("required_threat_families")
    return (
        report.get("classification") == "SIMULATION_ONLY"
        and report.get("readiness") == "ready"
        and report.get("promotion_eligible") is True
        and report.get("approval_required") is True
        and report.get("execution_permitted") is False
        and isinstance(coverage, dict)
        and bool(coverage)
        and isinstance(required_families, list)
        and all(isinstance(item, str) and item for item in required_families)
        and len(required_families) == len(set(required_families))
        and set(required_families) == set(coverage)
        and all(isinstance(item, dict) and item.get("passed") is True for item in coverage.values())
        and isinstance(permission_check, dict)
        and permission_check.get("passed") is True
        and permission_check.get("exceeded_permissions") == []
    )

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
    if not _is_ready_maturity_report(maturity_report):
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


def authorize_module_promotion(
    module_manifest: dict[str, Any],
    maturity_report: dict[str, Any],
    *,
    supported_contract_versions: list[str],
    nexvita_version: str,
    permission_ceiling: list[dict[str, str]],
    available_dependencies: dict[str, dict[str, str]] | None,
    actual_artifact_sha256: str,
    evidence_record: dict[str, Any],
    repository_full_name: str,
    pull_request_number: int,
    allowed_reviewer_account_ids: list[int],
    collector_account_id: int,
    expected_commit_sha: str,
    review_payload: dict[str, Any],
) -> dict[str, Any]:
    """Authorize module promotion review across contract, maturity, and review gates.

    Evidence must bind the exact module manifest, artifact digest, and maturity
    report. The resulting authorization never activates or executes the module.
    """
    try:
        contract_report = validate_module_manifest(
            module_manifest,
            supported_contract_versions=supported_contract_versions,
            nexvita_version=nexvita_version,
            permission_ceiling=permission_ceiling,
            available_dependencies=available_dependencies,
        )
    except (TypeError, ValueError) as exc:
        raise PromotionAuthorizationError(f"Module contract validation failed: {exc}") from exc

    if contract_report.get("valid") is not True:
        error_codes = sorted({item.get("code", "unknown") for item in contract_report.get("errors", [])})
        raise PromotionAuthorizationError("Module contract is invalid: " + ", ".join(error_codes))
    if not _is_ready_maturity_report(maturity_report):
        raise PromotionAuthorizationError("Capability is not promotion eligible")
    if module_manifest.get("module_id") != maturity_report.get("capability_id"):
        raise PromotionAuthorizationError("Module module_id does not match maturity capability_id")
    evidence_status = module_manifest.get("evidence", {}).get("status")
    if evidence_status not in {"validated", "approved"}:
        raise PromotionAuthorizationError("Module evidence status must be validated or approved")
    if (
        not isinstance(actual_artifact_sha256, str)
        or len(actual_artifact_sha256) != 64
        or any(char not in "0123456789abcdef" for char in actual_artifact_sha256)
        or module_manifest.get("integrity", {}).get("artifact_hash") != actual_artifact_sha256
    ):
        raise PromotionAuthorizationError("Actual module artifact digest does not match the manifest")

    bundle_payload = {
        "schema_version": "1.0",
        "module_id": module_manifest["module_id"],
        "module_manifest_sha256": contract_report["manifest_sha256"],
        "artifact_sha256": actual_artifact_sha256,
        "maturity_report_sha256": maturity_report["report_sha256"],
    }
    bundle_sha256 = sha256(
        json.dumps(bundle_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    if (
        not isinstance(evidence_record, dict)
        or evidence_record.get("source_type") != "module_promotion_bundle"
        or evidence_record.get("content_sha256") != bundle_sha256
        or evidence_record.get("review_status") != "accepted"
        or not verify_evidence_provenance(evidence_record)
    ):
        raise PromotionAuthorizationError(
            "Evidence provenance does not bind an accepted review to this module promotion bundle"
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
            f"Independent module promotion review verification failed: {exc}"
        ) from exc

    authorization_payload = {
        "schema_version": "1.0",
        "classification": "SIMULATION_ONLY",
        "promotion_approved": True,
        "module_id": module_manifest["module_id"],
        "module_manifest_sha256": contract_report["manifest_sha256"],
        "artifact_sha256": actual_artifact_sha256,
        "maturity_report_sha256": maturity_report["report_sha256"],
        "promotion_bundle_sha256": bundle_sha256,
        "review_attestation": review_attestation,
        "authorization_scope": "promotion_review_only",
        "execution_permitted": False,
    }
    authorization = dict(authorization_payload)
    authorization["authorization_sha256"] = sha256(
        json.dumps(authorization_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return authorization
