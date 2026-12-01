"""Self-discovery from explicit component inventories; no repository scanning."""
from __future__ import annotations

from hashlib import sha256
import json
import re
from typing import Any


class SelfDiscoveryError(ValueError):
    """Raised when the supplied component inventory is malformed."""


_FIELDS = {
    "component_id",
    "name",
    "capabilities",
    "lifecycle_state",
    "test_status",
    "integrity_verified",
    "artifact_sha256",
    "dependencies",
    "limitations",
}
_LIFECYCLE = {
    "proposed", "experimental", "validated", "approved",
    "active", "deprecated", "revoked",
}
_TEST_STATES = {"passed", "failed", "not_run"}
_HEX_64 = re.compile(r"^[0-9a-f]{64}$")


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise SelfDiscoveryError(f"{field} must be a non-empty trimmed string")
    return value


def _string_list(value: Any, field: str, *, allow_empty: bool) -> list[str]:
    if not isinstance(value, list) or (not allow_empty and not value):
        raise SelfDiscoveryError(f"{field} must be a {'possibly empty' if allow_empty else 'non-empty'} list")
    if any(not isinstance(item, str) or not item.strip() or item != item.strip() for item in value):
        raise SelfDiscoveryError(f"{field} entries must be non-empty trimmed strings")
    if len(value) != len(set(value)):
        raise SelfDiscoveryError(f"{field} entries must be unique")
    return list(value)


def _digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def _classify(item: dict[str, Any]) -> str:
    state = item["lifecycle_state"]
    if state == "revoked":
        return "revoked"
    if state == "deprecated":
        return "deprecated"
    if state in {"proposed", "experimental"}:
        return "planned_or_experimental"
    if (
        state in {"validated", "approved", "active"}
        and item["test_status"] == "passed"
        and item["integrity_verified"] is True
        and isinstance(item["artifact_sha256"], str)
        and _HEX_64.fullmatch(item["artifact_sha256"])
    ):
        return "verified_implementation"
    return "unverified_implementation"


def build_capability_profile(
    inventory: list[dict[str, Any]],
    *,
    desired_capabilities: list[str] | None = None,
) -> dict[str, Any]:
    """Summarize declared capabilities, evidence state, gaps, and limitations."""
    if not isinstance(inventory, list):
        raise SelfDiscoveryError("inventory must be a list")
    desired = _string_list(
        [] if desired_capabilities is None else desired_capabilities,
        "desired_capabilities",
        allow_empty=True,
    )

    seen_ids: set[str] = set()
    components = []
    coverage: dict[str, list[tuple[str, str]]] = {}
    limitations = []
    for raw in inventory:
        if not isinstance(raw, dict) or set(raw) != _FIELDS:
            raise SelfDiscoveryError("Component fields must match the self-discovery contract exactly")
        component_id = _text(raw["component_id"], "component_id")
        if component_id in seen_ids:
            raise SelfDiscoveryError("component_id values must be unique")
        seen_ids.add(component_id)
        name = _text(raw["name"], "name")
        capabilities = _string_list(raw["capabilities"], "capabilities", allow_empty=False)
        dependencies = _string_list(raw["dependencies"], "dependencies", allow_empty=True)
        component_limitations = _string_list(raw["limitations"], "limitations", allow_empty=True)
        state = raw["lifecycle_state"]
        test_status = raw["test_status"]
        if not isinstance(state, str) or state not in _LIFECYCLE:
            raise SelfDiscoveryError("lifecycle_state is unsupported")
        if not isinstance(test_status, str) or test_status not in _TEST_STATES:
            raise SelfDiscoveryError("test_status is unsupported")
        if not isinstance(raw["integrity_verified"], bool):
            raise SelfDiscoveryError("integrity_verified must be a boolean")
        artifact_digest = raw["artifact_sha256"]
        if artifact_digest is not None and (
            not isinstance(artifact_digest, str) or not _HEX_64.fullmatch(artifact_digest)
        ):
            raise SelfDiscoveryError("artifact_sha256 must be a lowercase SHA-256 digest or null")
        if state in {"validated", "approved", "active"} and artifact_digest is None:
            raise SelfDiscoveryError("validated or active components require an artifact SHA-256")

        item = {
            "component_id": component_id,
            "name": name,
            "capabilities": capabilities,
            "lifecycle_state": state,
            "test_status": test_status,
            "integrity_verified": raw["integrity_verified"],
            "artifact_sha256": artifact_digest,
            "dependencies": dependencies,
            "limitations": component_limitations,
        }
        item["status"] = _classify(item)
        components.append(item)
        for capability in capabilities:
            coverage.setdefault(capability, []).append((component_id, item["status"]))
        limitations.extend(
            {"component_id": component_id, "limitation": limitation}
            for limitation in component_limitations
        )

    capability_coverage = []
    for capability in sorted(coverage):
        states = [state for _, state in coverage[capability]]
        if all(state == "verified_implementation" for state in states):
            status = "verified_implementation"
        elif any(state == "verified_implementation" for state in states):
            status = "mixed"
        elif all(state == "revoked" for state in states):
            status = "revoked"
        elif all(state == "deprecated" for state in states):
            status = "deprecated"
        else:
            status = "planned_or_unverified"
        capability_coverage.append({
            "capability": capability,
            "component_ids": sorted(component_id for component_id, _ in coverage[capability]),
            "status": status,
        })

    available = set(coverage)
    payload = {
        "schema_version": "1.0",
        "components": sorted(components, key=lambda item: item["component_id"]),
        "capability_coverage": capability_coverage,
        "desired_capabilities": desired,
        "missing_capabilities": sorted(set(desired) - available),
        "limitations": sorted(limitations, key=lambda item: (item["component_id"], item["limitation"])),
        "execution_permitted": False,
    }
    return {**payload, "profile_sha256": _digest(payload)}
