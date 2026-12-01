"""Generate review-only capability proposal scaffolds.

The factory emits documentation and an incomplete NMC template only. It never
writes repository files, generates executable code, or grants permissions.
"""
from __future__ import annotations

from hashlib import sha256
import json
import re
from typing import Any

from .module_contract import validate_module_manifest


class CapabilityFactoryError(ValueError):
    """Raised when a capability proposal is unsafe or incomplete."""


_FIELDS = {
    "module_id",
    "name",
    "purpose",
    "hypothesis",
    "risk_tier",
    "requested_permissions",
    "inputs",
    "outputs",
    "failure_modes",
    "recovery_strategy",
}
_MODULE_ID = re.compile(r"^nexvita\.[a-z0-9][a-z0-9._-]*$")
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")
_RISK_TIERS = {"low", "medium", "high", "critical"}


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise CapabilityFactoryError(f"{field} must be a non-empty trimmed string")
    return value


def _require_identifier_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise CapabilityFactoryError(f"{field} must be a non-empty list")
    if any(
        not isinstance(item, str) or not _IDENTIFIER.fullmatch(item)
        for item in value
    ):
        raise CapabilityFactoryError(f"{field} entries must be safe lowercase identifiers")
    if len(value) != len(set(value)):
        raise CapabilityFactoryError(f"{field} entries must be unique")
    return list(value)


def _validate_permissions(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise CapabilityFactoryError("requested_permissions must be a list")
    permissions = []
    for permission in value:
        if not isinstance(permission, dict) or set(permission) != {
            "action", "resource_scope"
        }:
            raise CapabilityFactoryError(
                "Each permission must contain only action and resource_scope"
            )
        action = _require_text(permission["action"], "permission action")
        scope = _require_text(permission["resource_scope"], "permission resource_scope")
        permissions.append({"action": action, "resource_scope": scope})
    keys = [(item["action"], item["resource_scope"]) for item in permissions]
    if len(keys) != len(set(keys)):
        raise CapabilityFactoryError("requested_permissions entries must be unique")
    return permissions


def _canonical_digest(files: dict[str, str]) -> str:
    encoded = json.dumps(
        files,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def generate_capability_scaffold(proposal: dict[str, Any]) -> dict[str, Any]:
    """Return deterministic proposal docs and an intentionally incomplete NMC template."""
    if not isinstance(proposal, dict) or set(proposal) != _FIELDS:
        raise CapabilityFactoryError(
            "proposal fields must match the declared capability proposal contract exactly"
        )

    module_id = _require_text(proposal["module_id"], "module_id")
    if not _MODULE_ID.fullmatch(module_id):
        raise CapabilityFactoryError("module_id must use the nexvita.<safe-name> format")

    name = _require_text(proposal["name"], "name")
    purpose = _require_text(proposal["purpose"], "purpose")
    hypothesis = _require_text(proposal["hypothesis"], "hypothesis")
    recovery = _require_text(proposal["recovery_strategy"], "recovery_strategy")
    risk_tier = proposal["risk_tier"]
    if not isinstance(risk_tier, str) or risk_tier not in _RISK_TIERS:
        raise CapabilityFactoryError("risk_tier must be low, medium, high, or critical")

    permissions = _validate_permissions(proposal["requested_permissions"])
    inputs = _require_identifier_list(proposal["inputs"], "inputs")
    outputs = _require_identifier_list(proposal["outputs"], "outputs")
    failure_modes = _require_identifier_list(proposal["failure_modes"], "failure_modes")

    normalized = {
        "module_id": module_id,
        "name": name,
        "purpose": purpose,
        "hypothesis": hypothesis,
        "risk_tier": risk_tier,
        "requested_permissions": permissions,
        "inputs": inputs,
        "outputs": outputs,
        "failure_modes": failure_modes,
        "recovery_strategy": recovery,
        "lifecycle_state": "proposed",
        "execution_permitted": False,
    }
    manifest_template = {
        "module_id": module_id,
        "name": name,
        "purpose": purpose,
        "version": "0.1.0",
        "contract_version": "0.1",
        "compatibility": {"nexvita": "0.1.x"},
        "inputs": [
            {"name": item, "schema": f"schemas/{item}.schema.json"}
            for item in inputs
        ],
        "outputs": [
            {"name": item, "schema": f"schemas/{item}.schema.json"}
            for item in outputs
        ],
        "permissions": permissions,
        "dependencies": [],
        "health_signals": ["status"],
        "failure_modes": failure_modes,
        "recovery": {"strategy": recovery},
        "evidence": {"status": "proposed", "tests": []},
        "integrity": {"algorithm": "sha256", "artifact_hash": "PENDING"},
        "lineage": {"generation": "prototype-0"},
    }

    files = {
        "CAPABILITY_PROPOSAL.json": json.dumps(
            normalized, indent=2, ensure_ascii=False, sort_keys=True
        ) + "\n",
        "NMC_MANIFEST.template.json": json.dumps(
            manifest_template, indent=2, ensure_ascii=False, sort_keys=True
        ) + "\n",
        "README.md": (
            f"# {name}\n\n"
            f"**Module ID:** {module_id}  \n"
            f"**Lifecycle:** proposed  \n"
            f"**Risk tier:** {risk_tier}  \n"
            "**Execution permitted:** no\n\n"
            f"## Purpose\n{purpose}\n\n"
            f"## Hypothesis\n{hypothesis}\n\n"
            "## Requested permissions\n"
            + (
                "\n".join(
                    f"- {item['action']} on {item['resource_scope']}"
                    for item in permissions
                )
                if permissions else "- None requested."
            )
            + "\n\n## Safety boundary\n"
            "This factory output is a proposal scaffold, not an implemented or validated module. "
            "The NMC template intentionally contains a PENDING artifact integrity value and cannot pass "
            "the NMC validator until a real artifact is built, hashed, tested, and reviewed. "
            "No executable source code is generated.\n"
        ),
        "TEST_PLAN.md": (
            f"# Test Plan — {name}\n\n"
            "Before validation or promotion, provide reproducible evidence for:\n"
            "- Functional behavior for every declared input and output.\n"
            "- Invalid, missing, malformed, and boundary inputs.\n"
            "- Permission-ceiling enforcement and denied-by-default behavior.\n"
            "- Declared failure modes and recovery behavior.\n"
            "- Compatibility, dependency integrity, and schema conformance.\n"
            "- Regression, robustness, and relevant adversarial cases.\n\n"
            "All tests must run in an isolated environment with synthetic data unless a separately "
            "approved test plan explicitly permits otherwise.\n"
        ),
    }
    return {
        "schema_version": "1.0",
        "factory_version": "0.1.0",
        "lifecycle_state": "proposed",
        "files": files,
        "bundle_sha256": _canonical_digest(files),
        "execution_permitted": False,
    }


def finalize_capability_manifest(
    manifest_template: dict[str, Any] | str,
    *,
    artifact_sha256: str,
    supported_contract_versions: list[str],
    nexvita_version: str,
    permission_ceiling: list[dict[str, str]],
    available_dependencies: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Insert a real artifact digest and run the canonical static NMC validator.

    A successful static contract check leaves lifecycle state at proposed. It
    does not establish maturity, provenance, independent approval, or execution
    permission.
    """
    if not isinstance(artifact_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", artifact_sha256):
        raise CapabilityFactoryError("artifact_sha256 must be a lowercase SHA-256 digest")
    if isinstance(manifest_template, str):
        try:
            candidate = json.loads(manifest_template)
        except json.JSONDecodeError as exc:
            raise CapabilityFactoryError("manifest_template must contain valid JSON") from exc
    elif isinstance(manifest_template, dict):
        try:
            candidate = json.loads(json.dumps(manifest_template))
        except (TypeError, ValueError) as exc:
            raise CapabilityFactoryError(
                "manifest_template must contain JSON-compatible values"
            ) from exc
    else:
        raise CapabilityFactoryError("manifest_template must be a JSON object or JSON string")

    if not isinstance(candidate, dict):
        raise CapabilityFactoryError("manifest_template must decode to an object")
    integrity = candidate.get("integrity")
    if (
        not isinstance(integrity, dict)
        or integrity.get("algorithm") != "sha256"
        or integrity.get("artifact_hash") != "PENDING"
    ):
        raise CapabilityFactoryError("manifest integrity must contain the PENDING SHA-256 placeholder")

    candidate["integrity"]["artifact_hash"] = artifact_sha256
    try:
        report = validate_module_manifest(
            candidate,
            supported_contract_versions=supported_contract_versions,
            nexvita_version=nexvita_version,
            permission_ceiling=permission_ceiling,
            available_dependencies=available_dependencies,
        )
    except ValueError as exc:
        raise CapabilityFactoryError(f"NMC validation inputs are invalid: {exc}") from exc

    return {
        "manifest": candidate,
        "contract_validation": report,
        "lifecycle_state": "proposed",
        "execution_permitted": False,
    }
