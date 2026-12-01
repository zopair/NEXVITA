"""Evidence provenance and externally verifiable checkpoint helpers.

The module is standard-library-only. Hashes establish content integrity, not
source authenticity. A GitHub anchor is trusted only when GitHub reports a
valid signature for the commit that contains the exact checkpoint file.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlsplit

_HEX_64 = re.compile(r"^[0-9a-f]{64}$")
_HEX_40 = re.compile(r"^[0-9a-f]{40}$")
_EVIDENCE_FIELDS = {
    "schema_version",
    "evidence_id",
    "source_type",
    "source_reference",
    "content_sha256",
    "collected_at_utc",
    "collector_id",
    "review_status",
    "reviewer_id",
    "reviewed_at_utc",
    "acquisition_method",
    "record_sha256",
}
_CHECKPOINT_FIELDS = {
    "schema_version",
    "checkpoint_id",
    "created_at_utc",
    "ledger_file",
    "ledger_sha256",
    "event_count",
    "head_event_sha256",
    "previous_checkpoint_sha256",
    "checkpoint_sha256",
}


class ProvenanceError(ValueError):
    """Raised when provenance or checkpoint evidence is invalid."""


def canonical_json_bytes(value: dict[str, Any]) -> bytes:
    """Serialize a JSON object deterministically for digest calculation."""
    if not isinstance(value, dict):
        raise ProvenanceError("Canonical payload must be an object")
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProvenanceError("Payload must contain JSON-compatible values") from exc


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ProvenanceError(f"{field} must be a non-empty string")
    if value != value.strip():
        raise ProvenanceError(f"{field} must not contain surrounding whitespace")
    return value


def _require_utc_timestamp(value: Any, field: str) -> str:
    text = _require_text(value, field)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ProvenanceError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ProvenanceError(f"{field} must include a UTC timezone")
    return text


def _validate_source_reference(value: Any) -> str:
    reference = _require_text(value, "source_reference")
    if any(character.isspace() for character in reference):
        raise ProvenanceError("source_reference must not contain whitespace")
    parts = urlsplit(reference)
    if parts.scheme not in {"https", "file", "synthetic", "repo"}:
        raise ProvenanceError("source_reference uses an unsupported scheme")
    if parts.username or parts.password:
        raise ProvenanceError("source_reference must not embed credentials")
    if parts.scheme == "https" and not parts.hostname:
        raise ProvenanceError("HTTPS source_reference must include a host")
    if parts.scheme in {"synthetic", "repo"} and not (parts.netloc or parts.path):
        raise ProvenanceError("source_reference must identify a resource")
    if parts.scheme == "file" and not parts.path:
        raise ProvenanceError("File source_reference must identify a path")
    return reference


def _evidence_payload(record: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in record.items() if key != "record_sha256"}


def create_evidence_provenance(
    *,
    evidence_id: str,
    source_type: str,
    source_reference: str,
    content_sha256: str,
    collected_at_utc: str,
    collector_id: str,
    acquisition_method: str,
    review_status: str = "pending",
    reviewer_id: str | None = None,
    reviewed_at_utc: str | None = None,
) -> dict[str, Any]:
    """Create a content-addressed provenance record with explicit review state."""
    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "evidence_id": _require_text(evidence_id, "evidence_id"),
        "source_type": _require_text(source_type, "source_type"),
        "source_reference": _validate_source_reference(source_reference),
        "content_sha256": content_sha256,
        "collected_at_utc": _require_utc_timestamp(collected_at_utc, "collected_at_utc"),
        "collector_id": _require_text(collector_id, "collector_id"),
        "review_status": review_status,
        "reviewer_id": reviewer_id,
        "reviewed_at_utc": reviewed_at_utc,
        "acquisition_method": _require_text(acquisition_method, "acquisition_method"),
    }
    if not isinstance(content_sha256, str) or not _HEX_64.fullmatch(content_sha256):
        raise ProvenanceError("content_sha256 must be a lowercase SHA-256 digest")
    if not isinstance(review_status, str) or review_status not in {"pending", "accepted", "rejected"}:
        raise ProvenanceError("review_status must be pending, accepted, or rejected")
    if review_status == "pending":
        if reviewer_id is not None or reviewed_at_utc is not None:
            raise ProvenanceError("Pending evidence cannot include reviewer details")
    else:
        payload["reviewer_id"] = _require_text(reviewer_id, "reviewer_id")
        payload["reviewed_at_utc"] = _require_utc_timestamp(
            reviewed_at_utc, "reviewed_at_utc"
        )
    payload["record_sha256"] = sha256(canonical_json_bytes(payload)).hexdigest()
    return payload


def verify_evidence_provenance(record: dict[str, Any]) -> bool:
    """Verify structure and record digest; does not authenticate the collector."""
    if not isinstance(record, dict) or set(record) != _EVIDENCE_FIELDS:
        return False
    try:
        expected = create_evidence_provenance(
            evidence_id=record["evidence_id"],
            source_type=record["source_type"],
            source_reference=record["source_reference"],
            content_sha256=record["content_sha256"],
            collected_at_utc=record["collected_at_utc"],
            collector_id=record["collector_id"],
            acquisition_method=record["acquisition_method"],
            review_status=record["review_status"],
            reviewer_id=record["reviewer_id"],
            reviewed_at_utc=record["reviewed_at_utc"],
        )
    except (KeyError, ProvenanceError, TypeError):
        return False
    return expected == record


def _checkpoint_payload(manifest: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in manifest.items() if key != "checkpoint_sha256"}


def build_checkpoint_manifest(
    ledger_path: str | Path,
    *,
    checkpoint_id: str,
    created_at_utc: str,
    previous_checkpoint_sha256: str | None = None,
) -> dict[str, Any]:
    """Snapshot a verified local GDM ledger without mutating its event history."""
    from .ledger import AppendOnlyDefenseLedger

    path = Path(ledger_path)
    ledger = AppendOnlyDefenseLedger(path)
    ledger.verify()
    events = ledger._read_events()
    if previous_checkpoint_sha256 is not None and (
        not isinstance(previous_checkpoint_sha256, str)
        or not _HEX_64.fullmatch(previous_checkpoint_sha256)
    ):
        raise ProvenanceError("previous_checkpoint_sha256 must be a SHA-256 digest")
    payload = {
        "schema_version": "1.0",
        "checkpoint_id": _require_text(checkpoint_id, "checkpoint_id"),
        "created_at_utc": _require_utc_timestamp(created_at_utc, "created_at_utc"),
        "ledger_file": path.name,
        "ledger_sha256": sha256(path.read_bytes()).hexdigest(),
        "event_count": len(events),
        "head_event_sha256": events[-1]["event_sha256"] if events else "0" * 64,
        "previous_checkpoint_sha256": previous_checkpoint_sha256,
    }
    payload["checkpoint_sha256"] = sha256(canonical_json_bytes(payload)).hexdigest()
    return payload


def verify_checkpoint_manifest(
    manifest: dict[str, Any], ledger_path: str | Path
) -> bool:
    """Verify manifest digest and exact ledger snapshot correspondence."""
    from .ledger import AppendOnlyDefenseLedger

    if not isinstance(manifest, dict) or set(manifest) != _CHECKPOINT_FIELDS:
        return False
    try:
        path = Path(ledger_path)
        if manifest["schema_version"] != "1.0":
            return False
        _require_text(manifest["checkpoint_id"], "checkpoint_id")
        _require_utc_timestamp(manifest["created_at_utc"], "created_at_utc")
        if manifest["ledger_file"] != path.name:
            return False
        if not isinstance(manifest["event_count"], int) or isinstance(
            manifest["event_count"], bool
        ) or manifest["event_count"] < 0:
            return False
        if not _HEX_64.fullmatch(manifest["ledger_sha256"]):
            return False
        if not _HEX_64.fullmatch(manifest["head_event_sha256"]):
            return False
        previous = manifest["previous_checkpoint_sha256"]
        if previous is not None and (
            not isinstance(previous, str) or not _HEX_64.fullmatch(previous)
        ):
            return False
        supplied = manifest["checkpoint_sha256"]
        if not isinstance(supplied, str) or not _HEX_64.fullmatch(supplied):
            return False
        if sha256(canonical_json_bytes(_checkpoint_payload(manifest))).hexdigest() != supplied:
            return False
        ledger = AppendOnlyDefenseLedger(path)
        ledger.verify()
        events = ledger._read_events()
        head = events[-1]["event_sha256"] if events else "0" * 64
        return (
            len(events) == manifest["event_count"]
            and head == manifest["head_event_sha256"]
            and sha256(path.read_bytes()).hexdigest() == manifest["ledger_sha256"]
        )
    except (OSError, KeyError, TypeError, ValueError):
        return False


def verify_github_signed_checkpoint_anchor(
    manifest: dict[str, Any],
    *,
    repository_full_name: str,
    checkpoint_file_path: str,
    checkpoint_file_content: str,
    commit_payload: dict[str, Any],
    authorized_signer_account_ids: list[int],
) -> dict[str, Any]:
    """Verify GitHub's signed-commit attestation and the exact committed manifest.

    GitHub's API response is the trust input. This function does not fetch the
    network itself; callers must obtain commit metadata and file content from
    the stated repository and commit SHA over the authenticated HTTPS API.
    """
    if not isinstance(manifest, dict) or set(manifest) != _CHECKPOINT_FIELDS:
        raise ProvenanceError("Invalid checkpoint manifest shape")
    if manifest.get("schema_version") != "1.0":
        raise ProvenanceError("Unsupported checkpoint schema version")
    _require_text(manifest.get("checkpoint_id"), "checkpoint_id")
    _require_utc_timestamp(manifest.get("created_at_utc"), "created_at_utc")
    ledger_file = _require_text(manifest.get("ledger_file"), "ledger_file")
    if Path(ledger_file).name != ledger_file:
        raise ProvenanceError("Checkpoint ledger_file must be a basename")
    if not isinstance(manifest.get("event_count"), int) or isinstance(
        manifest.get("event_count"), bool
    ) or manifest["event_count"] < 0:
        raise ProvenanceError("Checkpoint event_count must be a non-negative integer")
    for digest_field in ("ledger_sha256", "head_event_sha256", "checkpoint_sha256"):
        if not isinstance(manifest.get(digest_field), str) or not _HEX_64.fullmatch(
            manifest[digest_field]
        ):
            raise ProvenanceError(f"{digest_field} must be a lowercase SHA-256 digest")
    previous = manifest.get("previous_checkpoint_sha256")
    if previous is not None and (
        not isinstance(previous, str) or not _HEX_64.fullmatch(previous)
    ):
        raise ProvenanceError("previous_checkpoint_sha256 must be a SHA-256 digest")
    if sha256(canonical_json_bytes(_checkpoint_payload(manifest))).hexdigest() != manifest.get(
        "checkpoint_sha256"
    ):
        raise ProvenanceError("Checkpoint manifest digest is invalid")
    repo = _require_text(repository_full_name, "repository_full_name")
    path = _require_text(checkpoint_file_path, "checkpoint_file_path")
    if path.startswith("/") or ".." in Path(path).parts:
        raise ProvenanceError("checkpoint_file_path must be a safe repository path")
    if not isinstance(commit_payload, dict):
        raise ProvenanceError("GitHub commit response must be an object")
    commit_sha = commit_payload.get("sha")
    if not isinstance(commit_sha, str) or not _HEX_40.fullmatch(commit_sha):
        raise ProvenanceError("GitHub commit SHA is invalid")
    if commit_payload.get("html_url") != f"https://github.com/{repo}/commit/{commit_sha}":
        raise ProvenanceError("GitHub commit URL does not match the requested repository")
    if (
        not isinstance(authorized_signer_account_ids, list)
        or not authorized_signer_account_ids
        or any(
            not isinstance(account_id, int)
            or isinstance(account_id, bool)
            or account_id <= 0
            for account_id in authorized_signer_account_ids
        )
        or len(set(authorized_signer_account_ids)) != len(authorized_signer_account_ids)
    ):
        raise ProvenanceError("Authorized signer allowlist must contain unique positive GitHub account IDs")
    author = commit_payload.get("author")
    committer = commit_payload.get("committer")
    author_id = author.get("id") if isinstance(author, dict) else None
    committer_id = committer.get("id") if isinstance(committer, dict) else None
    if (
        not isinstance(author_id, int)
        or isinstance(author_id, bool)
        or author_id <= 0
        or not isinstance(committer_id, int)
        or isinstance(committer_id, bool)
        or committer_id <= 0
    ):
        raise ProvenanceError("GitHub commit must identify numeric author and committer account IDs")
    if author_id != committer_id:
        raise ProvenanceError("GitHub commit author and committer accounts must match")
    if author_id not in authorized_signer_account_ids:
        raise ProvenanceError("GitHub commit actor is not authorized by the signer policy")
    commit = commit_payload.get("commit")
    verification = commit.get("verification") if isinstance(commit, dict) else None
    if not isinstance(verification, dict) or verification.get("verified") is not True:
        raise ProvenanceError("GitHub does not report a valid commit signature")
    files = commit_payload.get("files")
    if not isinstance(files, list) or not any(
        isinstance(item, dict) and item.get("filename") == path for item in files
    ):
        raise ProvenanceError("Signed commit does not list the checkpoint file")
    try:
        committed_manifest = json.loads(checkpoint_file_content)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ProvenanceError("Committed checkpoint content is not valid JSON") from exc
    if committed_manifest != manifest:
        raise ProvenanceError("Committed checkpoint content differs from the manifest")
    return {
        "anchor_type": "github_signed_commit",
        "repository": repo,
        "commit_sha": commit_sha,
        "checkpoint_file_path": path,
        "checkpoint_sha256": manifest["checkpoint_sha256"],
        "signature_verified_by_github": True,
        "authorized_github_account_id": author_id,
        "identity_scope": (
            "GitHub-associated commit author/committer account matched an explicit allowlist; "
            "this is not proof of legal identity or organizational independence"
        ),
    }



def verify_github_review_attestation(
    *,
    repository_full_name: str,
    pull_request_number: int,
    allowed_reviewer_account_ids: list[int],
    collector_account_id: int,
    evidence_record: dict[str, Any],
    expected_commit_sha: str,
    review_payload: dict[str, Any],
) -> dict[str, Any]:
    """Verify a GitHub PR review against an externally governed reviewer allowlist.

    The GitHub API response is checked against the complete content-addressed
    evidence record, an externally governed reviewer allowlist, and the exact
    expected commit. It does not establish legal identity, organizational
    independence, or a separate cryptographic reviewer signature.
    """
    repo = _require_text(repository_full_name, "repository_full_name")
    if "/" not in repo or repo.startswith("/") or repo.endswith("/"):
        raise ProvenanceError("repository_full_name must use owner/name form")
    if (
        not isinstance(pull_request_number, int)
        or isinstance(pull_request_number, bool)
        or pull_request_number <= 0
    ):
        raise ProvenanceError("pull_request_number must be a positive integer")
    if (
        not isinstance(allowed_reviewer_account_ids, list)
        or not allowed_reviewer_account_ids
        or any(
            not isinstance(account_id, int)
            or isinstance(account_id, bool)
            or account_id <= 0
            for account_id in allowed_reviewer_account_ids
        )
        or len(set(allowed_reviewer_account_ids)) != len(allowed_reviewer_account_ids)
    ):
        raise ProvenanceError("Reviewer policy must contain unique positive GitHub account IDs")
    if (
        not isinstance(collector_account_id, int)
        or isinstance(collector_account_id, bool)
        or collector_account_id <= 0
    ):
        raise ProvenanceError("collector_account_id must be a positive GitHub account ID")
    if not verify_evidence_provenance(evidence_record):
        raise ProvenanceError("Evidence provenance record is invalid")
    expected_reviewer = _require_text(evidence_record.get("reviewer_id"), "evidence reviewer_id")
    expected_review_status = evidence_record.get("review_status")
    if expected_review_status not in {"accepted", "rejected"}:
        raise ProvenanceError("Evidence record must be accepted or rejected before review attestation")
    if evidence_record.get("collector_id") != f"github:{collector_account_id}":
        raise ProvenanceError("Evidence collector account does not match the recorded collector_id")
    if not isinstance(expected_commit_sha, str) or not _HEX_40.fullmatch(expected_commit_sha):
        raise ProvenanceError("expected_commit_sha must be a valid commit SHA")
    if not isinstance(review_payload, dict):
        raise ProvenanceError("GitHub review response must be an object")

    review_id = review_payload.get("id")
    if not isinstance(review_id, int) or isinstance(review_id, bool) or review_id <= 0:
        raise ProvenanceError("GitHub review ID must be a positive integer")
    user = review_payload.get("user")
    reviewer_id = user.get("id") if isinstance(user, dict) else None
    reviewer_login = user.get("login") if isinstance(user, dict) else None
    if (
        not isinstance(reviewer_id, int)
        or isinstance(reviewer_id, bool)
        or reviewer_id <= 0
    ):
        raise ProvenanceError("GitHub review must identify a numeric account ID")
    reviewer_login = _require_text(reviewer_login, "reviewer login")
    if reviewer_login != expected_reviewer:
        raise ProvenanceError("GitHub reviewer account does not match the evidence reviewer_id")
    if reviewer_id == collector_account_id:
        raise ProvenanceError("Evidence collector cannot review their own evidence")
    if reviewer_id not in allowed_reviewer_account_ids:
        raise ProvenanceError("GitHub reviewer account is not authorized by the reviewer policy")

    expected_state = "APPROVED" if expected_review_status == "accepted" else "CHANGES_REQUESTED"
    if review_payload.get("state") != expected_state:
        raise ProvenanceError("GitHub review state does not match the requested evidence decision")

    commit_sha = review_payload.get("commit_id")
    if not isinstance(commit_sha, str) or not _HEX_40.fullmatch(commit_sha):
        raise ProvenanceError("GitHub review commit SHA is invalid")
    if commit_sha != expected_commit_sha:
        raise ProvenanceError("GitHub review is not attached to the expected commit SHA")
    submitted_at = _require_utc_timestamp(review_payload.get("submitted_at"), "submitted_at")
    expected_api_url = (
        f"https://api.github.com/repos/{repo}/pulls/{pull_request_number}"
    )
    expected_html_url = (
        f"https://github.com/{repo}/pull/{pull_request_number}"
        f"#pullrequestreview-{review_id}"
    )
    if review_payload.get("pull_request_url") != expected_api_url:
        raise ProvenanceError("GitHub review pull request URL does not match the requested PR")
    if review_payload.get("html_url") != expected_html_url:
        raise ProvenanceError("GitHub review HTML URL does not match the requested PR")

    return {
        "attestation_type": "github_pull_request_review",
        "repository": repo,
        "pull_request_number": pull_request_number,
        "review_id": review_id,
        "reviewer_account_id": reviewer_id,
        "reviewer_login": reviewer_login,
        "review_status": expected_review_status,
        "review_state": expected_state,
        "commit_sha": commit_sha,
        "submitted_at_utc": submitted_at,
        "identity_scope": (
            "GitHub-attributed reviewer account matched an externally governed allowlist; "
            "not proof of legal identity or organizational independence"
        ),
    }
