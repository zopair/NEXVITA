"""Provenance-preserving evidence fusion without automated truth claims."""
from __future__ import annotations

from hashlib import sha256
import json
import math
import re
from typing import Any


class KnowledgeFusionError(ValueError):
    """Raised when an evidence record is malformed or ambiguous."""


_FIELDS = {
    "evidence_id",
    "claim_id",
    "claim_text",
    "stance",
    "source_id",
    "source_group",
    "source_type",
    "source_sha256",
    "license",
    "confidence",
}
_STANCES = {"supports", "contradicts"}
_SOURCE_TYPES = {"primary_source", "secondary_source", "dataset", "experiment", "internal_record"}
_HEX_64 = re.compile(r"^[0-9a-f]{64}$")


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise KnowledgeFusionError(f"{field} must be a non-empty trimmed string")
    return value


def _validate_record(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or set(raw) != _FIELDS:
        raise KnowledgeFusionError("Evidence fields must match the declared contract exactly")
    item = dict(raw)
    for field in (
        "evidence_id", "claim_id", "claim_text", "source_id",
        "source_group", "license"
    ):
        _require_text(item[field], field)
    if not isinstance(item["stance"], str) or item["stance"] not in _STANCES:
        raise KnowledgeFusionError("stance must be supports or contradicts")
    if not isinstance(item["source_type"], str) or item["source_type"] not in _SOURCE_TYPES:
        raise KnowledgeFusionError("source_type is unsupported")
    digest = item["source_sha256"]
    if not isinstance(digest, str) or not _HEX_64.fullmatch(digest):
        raise KnowledgeFusionError("source_sha256 must be a lowercase SHA-256 digest")
    confidence = item["confidence"]
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise KnowledgeFusionError("confidence must be a finite number between 0 and 1")
    try:
        confidence = float(confidence)
    except (OverflowError, ValueError) as exc:
        raise KnowledgeFusionError("confidence must be a finite number between 0 and 1") from exc
    if not math.isfinite(confidence) or not 0 <= confidence <= 1:
        raise KnowledgeFusionError("confidence must be a finite number between 0 and 1")
    item["confidence"] = confidence
    return item


def _digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def fuse_evidence(evidence_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Group evidence by claim while preserving stance and source independence.

    Source groups are caller-declared independence labels. Counts are not
    probabilities and do not authenticate the source, license, or content.
    """
    if not isinstance(evidence_records, list):
        raise KnowledgeFusionError("evidence_records must be a list")

    records = [_validate_record(item) for item in evidence_records]
    evidence_ids: set[str] = set()
    source_keys: set[tuple[str, str]] = set()
    claims: dict[str, dict[str, Any]] = {}
    for item in records:
        evidence_id = item["evidence_id"]
        if evidence_id in evidence_ids:
            raise KnowledgeFusionError("evidence_id values must be unique")
        evidence_ids.add(evidence_id)
        source_key = (item["claim_id"], item["source_id"])
        if source_key in source_keys:
            raise KnowledgeFusionError("duplicate source_id for the same claim is not allowed")
        source_keys.add(source_key)

        claim_id = item["claim_id"]
        claim = claims.setdefault(
            claim_id,
            {
                "claim_id": claim_id,
                "claim_text": item["claim_text"],
                "supporting_evidence_ids": [],
                "contradicting_evidence_ids": [],
                "supporting_source_groups": set(),
                "contradicting_source_groups": set(),
            },
        )
        if claim["claim_text"] != item["claim_text"]:
            raise KnowledgeFusionError("claim_text must be consistent for each claim_id")
        if item["stance"] == "supports":
            claim["supporting_evidence_ids"].append(evidence_id)
            claim["supporting_source_groups"].add(item["source_group"])
        else:
            claim["contradicting_evidence_ids"].append(evidence_id)
            claim["contradicting_source_groups"].add(item["source_group"])

    fused_claims = []
    for claim_id in sorted(claims):
        claim = claims[claim_id]
        support = claim["supporting_source_groups"]
        oppose = claim["contradicting_source_groups"]
        if support and oppose:
            consensus = "source_group_conflict" if support & oppose else "contested"
        elif len(support) >= 2:
            consensus = "corroborated_support"
        elif len(oppose) >= 2:
            consensus = "corroborated_contradiction"
        elif support or oppose:
            consensus = "single_source_group"
        else:
            consensus = "no_evidence"
        fused_claims.append({
            "claim_id": claim_id,
            "claim_text": claim["claim_text"],
            "supporting_evidence_ids": sorted(claim["supporting_evidence_ids"]),
            "contradicting_evidence_ids": sorted(claim["contradicting_evidence_ids"]),
            "supporting_source_groups": sorted(support),
            "contradicting_source_groups": sorted(oppose),
            "supporting_group_count": len(support),
            "contradicting_group_count": len(oppose),
            "consensus": consensus,
        })

    normalized_records = sorted(records, key=lambda item: item["evidence_id"])
    payload = {
        "schema_version": "1.0",
        "classification": "no_evidence" if not records else "evidence_fused",
        "claims": fused_claims,
        "evidence_records": normalized_records,
        "probability_claimed": False,
        "confidence_semantics": "caller_assessed_weight_not_probability",
    }
    return {**payload, "bundle_sha256": _digest(payload)}
