import json
from hashlib import sha256
from pathlib import Path

import pytest

from nexvita_immune.ledger import AppendOnlyDefenseLedger
from nexvita_immune.provenance import (
    ProvenanceError,
    build_checkpoint_manifest,
    create_evidence_provenance,
    verify_checkpoint_manifest,
    verify_evidence_provenance,
    verify_github_signed_checkpoint_anchor,
    verify_github_review_attestation,
)


TIMESTAMP = "2026-11-30T16:00:00Z"
CONTENT_HASH = sha256(b"synthetic evidence").hexdigest()


def _evidence(**overrides):
    values = {
        "evidence_id": "EVIDENCE-001",
        "source_type": "synthetic_case",
        "source_reference": "synthetic://experiment/case-001",
        "content_sha256": CONTENT_HASH,
        "collected_at_utc": TIMESTAMP,
        "collector_id": "experiment-runner",
        "acquisition_method": "synthetic-fixture",
    }
    values.update(overrides)
    return create_evidence_provenance(**values)


def _ledger(path):
    ledger = AppendOnlyDefenseLedger(path)
    ledger.create_generation("A", parent_generation=None)
    return ledger


def _checkpoint(path):
    _ledger(path)
    return build_checkpoint_manifest(
        path, checkpoint_id="CHECKPOINT-001", created_at_utc=TIMESTAMP
    )


def _github_commit(manifest, path="artifacts/checkpoints/checkpoint.json"):
    commit_sha = "a" * 40
    return {
        "sha": commit_sha,
        "html_url": f"https://github.com/zopair/NEXVITA/commit/{commit_sha}",
        "author": {"id": 501, "login": "trusted-maintainer"},
        "committer": {"id": 501, "login": "trusted-maintainer"},
        "commit": {"verification": {"verified": True, "reason": "valid"}},
        "files": [{"filename": path}],
    }


def test_evidence_record_is_content_addressed_and_verifiable():
    record = _evidence()

    assert verify_evidence_provenance(record) is True
    assert record["schema_version"] == "1.0"
    assert len(record["record_sha256"]) == 64


def test_accepted_evidence_requires_reviewer_and_review_time():
    record = _evidence(
        review_status="accepted",
        reviewer_id="independent-reviewer",
        reviewed_at_utc=TIMESTAMP,
    )

    assert verify_evidence_provenance(record) is True


@pytest.mark.parametrize(
    "overrides",
    [
        {"source_reference": "javascript://host/payload"},
        {"source_reference": "https://"},
        {"source_reference": "https://user:secret@example.org/evidence"},
        {"source_reference": "synthetic://case with spaces"},
        {"source_reference": "file://"},
        {"content_sha256": "A" * 64},
        {"content_sha256": "not-a-digest"},
        {"collected_at_utc": "2026-11-30T16:00:00"},
        {"collected_at_utc": "2026-11-30T18:00:00+02:00"},
        {"collector_id": " collector "},
        {"review_status": "approved"},
        {"review_status": "accepted"},
        {"review_status": "pending", "reviewer_id": "reviewer"},
        {"review_status": "rejected", "reviewer_id": "reviewer"},
    ],
)
def test_evidence_record_rejects_invalid_provenance(overrides):
    with pytest.raises(ProvenanceError):
        _evidence(**overrides)


def test_evidence_record_rejects_unknown_source_scheme():
    with pytest.raises(ProvenanceError, match="unsupported scheme"):
        _evidence(source_reference="http://example.org/evidence")


def test_evidence_record_detects_content_digest_tampering():
    record = _evidence()
    record["content_sha256"] = "b" * 64

    assert verify_evidence_provenance(record) is False


def test_evidence_record_detects_collector_tampering():
    record = _evidence()
    record["collector_id"] = "different-collector"

    assert verify_evidence_provenance(record) is False


def test_evidence_record_rejects_additional_fields():
    record = _evidence()
    record["unreviewed_claim"] = True

    assert verify_evidence_provenance(record) is False


def test_checkpoint_captures_verified_ledger_head_and_file_digest(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)

    assert manifest["event_count"] == 1
    assert manifest["head_event_sha256"]
    assert verify_checkpoint_manifest(manifest, path) is True


def test_empty_ledger_can_be_checkpointed(tmp_path):
    path = tmp_path / "empty.jsonl"
    AppendOnlyDefenseLedger(path)
    manifest = build_checkpoint_manifest(
        path, checkpoint_id="EMPTY", created_at_utc=TIMESTAMP
    )

    assert manifest["event_count"] == 0
    assert manifest["head_event_sha256"] == "0" * 64
    assert verify_checkpoint_manifest(manifest, path) is True


def test_checkpoint_detects_ledger_append_after_snapshot(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    AppendOnlyDefenseLedger(path).create_generation("B", parent_generation="A")

    assert verify_checkpoint_manifest(manifest, path) is False


def test_checkpoint_detects_manifest_tampering(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    manifest["event_count"] = 99

    assert verify_checkpoint_manifest(manifest, path) is False


def test_checkpoint_rejects_unknown_manifest_fields(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    manifest["signature"] = "not-a-signature"

    assert verify_checkpoint_manifest(manifest, path) is False


def test_checkpoint_rejects_a_different_ledger_file_name(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)

    assert verify_checkpoint_manifest(manifest, tmp_path / "other.jsonl") is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"checkpoint_id": ""},
        {"created_at_utc": "not-a-time"},
        {"previous_checkpoint_sha256": "bad"},
    ],
)
def test_checkpoint_builder_rejects_invalid_metadata(tmp_path, overrides):
    path = tmp_path / "gdm.jsonl"
    _ledger(path)
    values = {"checkpoint_id": "CHECKPOINT-002", "created_at_utc": TIMESTAMP}
    values.update(overrides)

    with pytest.raises(ProvenanceError):
        build_checkpoint_manifest(path, **values)


def test_checkpoint_rejects_boolean_event_count(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    manifest["event_count"] = True

    assert verify_checkpoint_manifest(manifest, path) is False


def test_checkpoint_chain_records_previous_checkpoint_digest(tmp_path):
    path = tmp_path / "gdm.jsonl"
    first = _checkpoint(path)
    second = build_checkpoint_manifest(
        path,
        checkpoint_id="CHECKPOINT-002",
        created_at_utc=TIMESTAMP,
        previous_checkpoint_sha256=first["checkpoint_sha256"],
    )

    assert second["previous_checkpoint_sha256"] == first["checkpoint_sha256"]
    assert verify_checkpoint_manifest(second, path) is True


def test_github_anchor_requires_a_github_verified_signature(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    content = json.dumps(manifest, sort_keys=True)

    receipt = verify_github_signed_checkpoint_anchor(
        manifest,
        repository_full_name="zopair/NEXVITA",
        authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
        checkpoint_file_content=content,
        commit_payload=_github_commit(manifest),
    )

    assert receipt["signature_verified_by_github"] is True
    assert receipt["anchor_type"] == "github_signed_commit"


def test_github_anchor_rejects_unsigned_commit(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    payload = _github_commit(manifest)
    payload["commit"]["verification"]["verified"] = False

    with pytest.raises(ProvenanceError, match="valid commit signature"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=payload,
        )


def test_github_anchor_rejects_commit_from_another_repository(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    payload = _github_commit(manifest)
    payload["html_url"] = payload["html_url"].replace("zopair/NEXVITA", "other/repo")

    with pytest.raises(ProvenanceError, match="URL does not match"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=payload,
        )


def test_github_anchor_rejects_commit_without_checkpoint_file(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    payload = _github_commit(manifest)
    payload["files"] = [{"filename": "README.md"}]

    with pytest.raises(ProvenanceError, match="does not list"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=payload,
        )


def test_github_anchor_rejects_changed_checkpoint_content(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    changed = dict(manifest, event_count=500)

    with pytest.raises(ProvenanceError, match="differs"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(changed),
            commit_payload=_github_commit(manifest),
        )


@pytest.mark.parametrize(
    "unsafe_path",
    ["/absolute/path.json", "../escape.json", "artifacts/../../escape.json"],
)
def test_github_anchor_rejects_unsafe_checkpoint_paths(tmp_path, unsafe_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)

    with pytest.raises(ProvenanceError, match="safe repository path"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path=unsafe_path,
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=_github_commit(manifest),
        )


def test_github_anchor_rejects_invalid_manifest_digest(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    manifest["checkpoint_sha256"] = "0" * 64

    with pytest.raises(ProvenanceError, match="digest is invalid"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=_github_commit(manifest),
        )



def test_checkpoint_rejects_corrupted_ledger_chain(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    path.write_text(path.read_text().replace('"generation": "A"', '"generation": "Z"'))

    assert verify_checkpoint_manifest(manifest, path) is False


def test_checkpoint_rejects_unsupported_schema_version(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    manifest["schema_version"] = "2.0"

    assert verify_checkpoint_manifest(manifest, path) is False


def test_checkpoint_rejects_non_utc_creation_time(tmp_path):
    path = tmp_path / "gdm.jsonl"
    _ledger(path)

    with pytest.raises(ProvenanceError, match="UTC timezone"):
        build_checkpoint_manifest(
            path,
            checkpoint_id="NON-UTC",
            created_at_utc="2026-11-30T18:00:00+02:00",
        )


def test_evidence_rejects_non_utc_review_time():
    with pytest.raises(ProvenanceError, match="UTC timezone"):
        _evidence(
            review_status="accepted",
            reviewer_id="reviewer-1",
            reviewed_at_utc="2026-11-30T18:00:00+02:00",
        )


def test_evidence_rejects_missing_record_fields():
    record = _evidence()
    del record["collector_id"]

    assert verify_evidence_provenance(record) is False


def test_evidence_rejects_changed_review_state():
    record = _evidence()
    record["review_status"] = "accepted"

    assert verify_evidence_provenance(record) is False


def test_github_anchor_rejects_malformed_commit_sha(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    payload = _github_commit(manifest)
    payload["sha"] = "not-a-commit"

    with pytest.raises(ProvenanceError, match="commit SHA is invalid"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=payload,
        )


def test_github_anchor_rejects_missing_signature_metadata(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    payload = _github_commit(manifest)
    payload["commit"].pop("verification")

    with pytest.raises(ProvenanceError, match="valid commit signature"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=payload,
        )


def test_github_anchor_rejects_non_integer_event_count(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    manifest["event_count"] = True

    with pytest.raises(ProvenanceError, match="non-negative integer"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            authorized_signer_account_ids=[501],
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=_github_commit(manifest),
        )


def test_json_schemas_are_valid_and_closed_objects():
    root = Path(__file__).resolve().parents[1]
    evidence = json.loads(
        (root / "contracts" / "evidence-provenance.schema.json").read_text()
    )
    checkpoint = json.loads(
        (root / "contracts" / "gdm-checkpoint.schema.json").read_text()
    )
    trust_policy = json.loads(
        (root / "contracts" / "trust-authorization-policy.schema.json").read_text()
    )

    assert evidence["additionalProperties"] is False
    assert checkpoint["additionalProperties"] is False
    assert trust_policy["additionalProperties"] is False
    assert trust_policy["properties"]["authorized_reviewer_account_ids"]["minItems"] == 1
    assert "record_sha256" in evidence["required"]
    assert "checkpoint_sha256" in checkpoint["required"]



def _github_review(
    *,
    reviewer_id=101,
    reviewer_login="independent-reviewer",
    state="APPROVED",
    pull_number=7,
    review_id=9001,
):
    return {
        "id": review_id,
        "user": {"id": reviewer_id, "login": reviewer_login},
        "state": state,
        "submitted_at": TIMESTAMP,
        "commit_id": "b" * 40,
        "html_url": (
            f"https://github.com/zopair/NEXVITA/pull/{pull_number}"
            f"#pullrequestreview-{review_id}"
        ),
        "pull_request_url": (
            f"https://api.github.com/repos/zopair/NEXVITA/pulls/{pull_number}"
        ),
    }



def _review_evidence(
    *,
    reviewer_id="independent-reviewer",
    review_status="accepted",
    collector_account_id=303,
):
    return _evidence(
        collector_id=f"github:{collector_account_id}",
        review_status=review_status,
        reviewer_id=reviewer_id,
        reviewed_at_utc=TIMESTAMP,
    )


def test_github_review_attestation_accepts_an_authorized_independent_approver():
    receipt = verify_github_review_attestation(
        repository_full_name="zopair/NEXVITA",
        pull_request_number=7,
        allowed_reviewer_account_ids=[101, 202],
        collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="accepted", collector_account_id=303),
        expected_commit_sha="b" * 40,
        review_payload=_github_review(),
    )

    assert receipt["reviewer_account_id"] == 101
    assert receipt["reviewer_login"] == "independent-reviewer"
    assert receipt["review_status"] == "accepted"
    assert receipt["commit_sha"] == "b" * 40


def test_github_review_attestation_accepts_authorized_rejection():
    receipt = verify_github_review_attestation(
        repository_full_name="zopair/NEXVITA",
        pull_request_number=7,
        allowed_reviewer_account_ids=[101],
        collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="rejected", collector_account_id=303),
        expected_commit_sha="b" * 40,
        review_payload=_github_review(state="CHANGES_REQUESTED"),
    )

    assert receipt["review_status"] == "rejected"


def test_github_review_attestation_rejects_an_unauthorized_account():
    with pytest.raises(ProvenanceError, match="not authorized"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[202],
            collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="accepted", collector_account_id=303),
            expected_commit_sha="b" * 40,
            review_payload=_github_review(),
        )


def test_github_review_attestation_rejects_self_review():
    with pytest.raises(ProvenanceError, match="collector cannot review"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=101,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="accepted", collector_account_id=101),
            expected_commit_sha="b" * 40,
            review_payload=_github_review(),
        )


def test_github_review_attestation_rejects_wrong_review_state():
    with pytest.raises(ProvenanceError, match="does not match"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="accepted", collector_account_id=303),
            expected_commit_sha="b" * 40,
            review_payload=_github_review(state="COMMENTED"),
        )


def test_github_review_attestation_rejects_wrong_pull_request():
    with pytest.raises(ProvenanceError, match="pull request URL"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="accepted", collector_account_id=303),
            expected_commit_sha="b" * 40,
            review_payload=_github_review(pull_number=8),
        )


def test_github_review_attestation_rejects_malformed_commit_sha():
    payload = _github_review()
    payload["commit_id"] = "not-a-commit"

    with pytest.raises(ProvenanceError, match="commit SHA"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="accepted", collector_account_id=303),
            expected_commit_sha="b" * 40,
            review_payload=payload,
        )


def test_github_review_attestation_rejects_missing_account_identity():
    payload = _github_review()
    payload["user"] = {"login": "independent-reviewer"}

    with pytest.raises(ProvenanceError, match="numeric account ID"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="accepted", collector_account_id=303),
            expected_commit_sha="b" * 40,
            review_payload=payload,
        )



def test_github_anchor_requires_an_allowlisted_commit_actor(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    with pytest.raises(ProvenanceError, match="not authorized"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=_github_commit(manifest),
            authorized_signer_account_ids=[999],
        )


def test_github_anchor_rejects_author_committer_identity_mismatch(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    payload = _github_commit(manifest)
    payload["committer"]["id"] = 999

    with pytest.raises(ProvenanceError, match="must match"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=payload,
            authorized_signer_account_ids=[501, 999],
        )


def test_github_anchor_rejects_empty_signer_policy(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)

    with pytest.raises(ProvenanceError, match="allowlist"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=_github_commit(manifest),
            authorized_signer_account_ids=[],
        )


def test_github_anchor_rejects_missing_commit_actor_identity(tmp_path):
    path = tmp_path / "gdm.jsonl"
    manifest = _checkpoint(path)
    payload = _github_commit(manifest)
    payload["author"] = None

    with pytest.raises(ProvenanceError, match="numeric author"):
        verify_github_signed_checkpoint_anchor(
            manifest,
            repository_full_name="zopair/NEXVITA",
            checkpoint_file_path="artifacts/checkpoints/checkpoint.json",
            checkpoint_file_content=json.dumps(manifest),
            commit_payload=payload,
            authorized_signer_account_ids=[501],
        )



def test_github_review_attestation_must_match_evidence_reviewer_id():
    with pytest.raises(ProvenanceError, match="does not match the evidence reviewer_id"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="different-reviewer", review_status="accepted", collector_account_id=303),
            expected_commit_sha="b" * 40,
            review_payload=_github_review(),
        )



def test_github_review_attestation_rejects_a_different_commit():
    with pytest.raises(ProvenanceError, match="expected commit SHA"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=303,
            evidence_record=_review_evidence(reviewer_id="independent-reviewer", review_status="accepted", collector_account_id=303),
            expected_commit_sha="c" * 40,
            review_payload=_github_review(),
        )



def test_github_review_attestation_rejects_invalid_evidence_record():
    record = _review_evidence()
    record["reviewer_id"] = "tampered-reviewer"

    with pytest.raises(ProvenanceError, match="Evidence provenance record is invalid"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=303,
            evidence_record=record,
            expected_commit_sha="b" * 40,
            review_payload=_github_review(),
        )


def test_github_review_attestation_rejects_collector_record_mismatch():
    with pytest.raises(ProvenanceError, match="recorded collector_id"):
        verify_github_review_attestation(
            repository_full_name="zopair/NEXVITA",
            pull_request_number=7,
            allowed_reviewer_account_ids=[101],
            collector_account_id=999,
            evidence_record=_review_evidence(),
            expected_commit_sha="b" * 40,
            review_payload=_github_review(),
        )
