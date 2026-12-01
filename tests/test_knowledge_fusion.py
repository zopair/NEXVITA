import pytest

from nexvita_intelligence import KnowledgeFusionError, fuse_evidence


def evidence(evidence_id, source_id, source_group, stance="supports", **changes):
    item = {
        "evidence_id": evidence_id,
        "claim_id": "CLAIM-001",
        "claim_text": "The proposed synthetic defense reduces false negatives.",
        "stance": stance,
        "source_id": source_id,
        "source_group": source_group,
        "source_type": "experiment",
        "source_sha256": "a" * 64,
        "license": "CC-BY-4.0",
        "confidence": 0.8,
    }
    item.update(changes)
    return item


def test_fusion_requires_multiple_independent_groups_for_corroboration():
    result = fuse_evidence([
        evidence("E-1", "source-1", "lab-A"),
        evidence("E-2", "source-2", "lab-B"),
    ])

    claim = result["claims"][0]
    assert claim["consensus"] == "corroborated_support"
    assert claim["supporting_group_count"] == 2
    assert claim["contradicting_group_count"] == 0
    assert result["probability_claimed"] is False


def test_fusion_marks_independent_opposition_as_contested():
    result = fuse_evidence([
        evidence("E-1", "source-1", "lab-A"),
        evidence("E-2", "source-2", "lab-B", stance="contradicts"),
    ])

    assert result["claims"][0]["consensus"] == "contested"


def test_fusion_marks_conflict_inside_one_source_group():
    result = fuse_evidence([
        evidence("E-1", "source-1", "lab-A"),
        evidence("E-2", "source-2", "lab-A", stance="contradicts"),
    ])

    assert result["claims"][0]["consensus"] == "source_group_conflict"


def test_multiple_sources_in_one_group_do_not_count_as_independent():
    result = fuse_evidence([
        evidence("E-1", "source-1", "same-lab"),
        evidence("E-2", "source-2", "same-lab"),
    ])

    assert result["claims"][0]["consensus"] == "single_source_group"
    assert result["claims"][0]["supporting_group_count"] == 1


def test_fusion_rejects_duplicate_sources_and_mismatched_claim_text():
    with pytest.raises(KnowledgeFusionError, match="duplicate source"):
        fuse_evidence([
            evidence("E-1", "source-1", "lab-A"),
            evidence("E-2", "source-1", "lab-A"),
        ])
    with pytest.raises(KnowledgeFusionError, match="claim_text"):
        fuse_evidence([
            evidence("E-1", "source-1", "lab-A"),
            evidence("E-2", "source-2", "lab-B", claim_text="A conflicting proposition"),
        ])


def test_fusion_rejects_bad_digests_and_non_finite_confidence():
    with pytest.raises(KnowledgeFusionError, match="SHA-256"):
        fuse_evidence([evidence("E-1", "source-1", "lab-A", source_sha256="pending")])
    with pytest.raises(KnowledgeFusionError, match="confidence"):
        fuse_evidence([evidence("E-1", "source-1", "lab-A", confidence=float("nan"))])


def test_fusion_digest_binds_evidence_and_empty_input_is_explicit():
    items = [evidence("E-1", "source-1", "lab-A")]
    first = fuse_evidence(items)
    second = fuse_evidence([evidence("E-1", "source-1", "lab-A", stance="contradicts")])
    empty = fuse_evidence([])

    assert first["bundle_sha256"] != second["bundle_sha256"]
    assert empty["claims"] == []
    assert empty["classification"] == "no_evidence"
