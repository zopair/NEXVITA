"""Evidence-gated successor-generation planning without activation."""
from __future__ import annotations

from hashlib import sha256
import json
import re
from typing import Any


class GenerationPlanError(ValueError):
    """Raised when generation lineage or artifact evidence is malformed."""


_FIELDS = {
    "artifact_id",
    "kind",
    "source_generation",
    "lifecycle_state",
    "artifact_sha256",
    "evidence_sha256",
    "compatible",
    "integrity_verified",
    "revoked",
}
_KINDS = {"gdm_defense", "knowledge_artifact", "module_contract", "policy"}
_LIFECYCLE_STATES = {
    "proposed", "experimental", "validated", "approved",
    "active", "deprecated", "revoked",
}
_HEX_64 = re.compile(r"^[0-9a-f]{64}$")


def _require_generation(value: Any, field: str) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or value != value.strip()
        or len(value) > 128
    ):
        raise GenerationPlanError(f"{field} must be a non-empty trimmed generation ID")
    return value


def _canonical_digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def _validate_artifact(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or set(raw) != _FIELDS:
        raise GenerationPlanError("Artifact fields must match the generation evidence contract exactly")
    artifact_id = raw["artifact_id"]
    if not isinstance(artifact_id, str) or not artifact_id.strip() or artifact_id != artifact_id.strip():
        raise GenerationPlanError("artifact_id must be a non-empty trimmed string")
    if not isinstance(raw["kind"], str) or raw["kind"] not in _KINDS:
        raise GenerationPlanError("Artifact kind is unsupported")
    if not isinstance(raw["lifecycle_state"], str) or raw["lifecycle_state"] not in _LIFECYCLE_STATES:
        raise GenerationPlanError("Artifact lifecycle_state is unsupported")
    _require_generation(raw["source_generation"], "source_generation")
    for field in ("artifact_sha256", "evidence_sha256"):
        value = raw[field]
        if not isinstance(value, str) or not _HEX_64.fullmatch(value):
            raise GenerationPlanError(f"{field} must be a lowercase SHA-256 digest")
    for field in ("compatible", "integrity_verified", "revoked"):
        if not isinstance(raw[field], bool):
            raise GenerationPlanError(f"{field} must be a boolean")
    return dict(raw)


def build_successor_generation_plan(
    *,
    parent_generation: str,
    generation_id: str,
    artifacts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Select inheritable artifacts from the exact parent generation only.

    Only validated/approved, compatible, integrity-verified, non-revoked
    artifacts are inherited. Ancestor traversal is intentionally not inferred:
    source_generation must exactly match parent_generation. The returned plan
    is evidence metadata only and never grants runtime permissions.
    """
    parent = _require_generation(parent_generation, "parent_generation")
    successor = _require_generation(generation_id, "generation_id")
    if parent == successor:
        raise GenerationPlanError("parent_generation and generation_id must be distinct")
    if not isinstance(artifacts, list):
        raise GenerationPlanError("artifacts must be a list")

    seen_ids: set[str] = set()
    inherited: list[dict[str, str]] = []
    excluded: list[dict[str, str]] = []
    for raw in artifacts:
        item = _validate_artifact(raw)
        artifact_id = item["artifact_id"]
        if artifact_id in seen_ids:
            raise GenerationPlanError("artifact_id values must be unique")
        seen_ids.add(artifact_id)

        if item["revoked"] or item["lifecycle_state"] == "revoked":
            reason = "revoked"
        elif item["lifecycle_state"] not in {"validated", "approved"}:
            reason = "not_validated_or_approved"
        elif not item["compatible"]:
            reason = "incompatible"
        elif not item["integrity_verified"]:
            reason = "integrity_not_verified"
        elif item["source_generation"] != parent:
            reason = "not_from_parent_generation"
        else:
            inherited.append({
                "artifact_id": artifact_id,
                "kind": item["kind"],
                "artifact_sha256": item["artifact_sha256"],
                "evidence_sha256": item["evidence_sha256"],
            })
            continue
        excluded.append({"artifact_id": artifact_id, "reason": reason})

    inherited.sort(key=lambda item: item["artifact_id"])
    excluded.sort(key=lambda item: item["artifact_id"])
    payload = {
        "schema_version": "1.0",
        "parent_generation": parent,
        "generation_id": successor,
        "inherited_artifacts": inherited,
        "excluded_artifacts": excluded,
        "inheritance_count": len(inherited),
        "promotion_permitted": False,
        "execution_permitted": False,
    }
    return {**payload, "plan_sha256": _canonical_digest(payload)}
