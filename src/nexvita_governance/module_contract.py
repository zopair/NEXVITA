"""Strict, dependency-light validation for the NEXVITA Module Contract (NMC)."""
from __future__ import annotations

from hashlib import sha256
import json
import re
from typing import Any


_REQUIRED_FIELDS = {
    "module_id",
    "name",
    "purpose",
    "version",
    "contract_version",
    "compatibility",
    "inputs",
    "outputs",
    "permissions",
    "dependencies",
    "health_signals",
    "failure_modes",
    "recovery",
    "evidence",
    "integrity",
    "lineage",
}
_MODULE_ID = re.compile(r"^nexvita\.[a-z0-9][a-z0-9._-]*$")
_VERSION = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_VERSION_CONSTRAINT = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(x|[0-9]+)$")
_HEX_40 = re.compile(r"^[0-9a-f]{40}$")
_HEX_64 = re.compile(r"^[0-9a-f]{64}$")


def _digest(value: dict[str, Any]) -> str:
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def _version_tuple(value: Any) -> tuple[int, int, int] | None:
    if not isinstance(value, str):
        return None
    match = _VERSION.fullmatch(value)
    return tuple(int(part) for part in match.groups()) if match else None


def _version_matches(actual: Any, constraint: Any) -> bool:
    parsed = _version_tuple(actual)
    if parsed is None or not isinstance(constraint, str):
        return False
    match = _VERSION_CONSTRAINT.fullmatch(constraint)
    if not match:
        return False
    major, minor, patch = match.groups()
    if parsed[0] != int(major) or parsed[1] != int(minor):
        return False
    return patch == "x" or parsed[2] == int(patch)


def _safe_schema_reference(value: Any) -> bool:
    if not _is_text(value) or "\\" in value or any(char.isspace() for char in value):
        return False
    parts = value.split("/")
    return (
        len(parts) >= 2
        and parts[0] in {"schemas", "contracts"}
        and all(part not in {"", ".", ".."} for part in parts)
        and "%" not in value
        and ":" not in value
        and not value.startswith("/")
    )


def _validate_string_list(value: Any, path: str, errors: list[dict[str, str]]) -> list[str]:
    if not isinstance(value, list) or any(not _is_text(item) for item in value):
        errors.append({"code": "invalid_string_list", "path": path, "message": "Expected a list of non-empty trimmed strings"})
        return []
    if len(value) != len(set(value)):
        errors.append({"code": "duplicate_values", "path": path, "message": "Values must be unique"})
    return value


def _validate_io_schemas(value: Any, path: str, errors: list[dict[str, str]]) -> None:
    if not isinstance(value, list):
        errors.append({"code": "invalid_io_list", "path": path, "message": "Expected a list"})
        return
    names = set()
    for index, item in enumerate(value):
        item_path = f"{path}[{index}]"
        if not isinstance(item, dict) or set(item) != {"name", "schema"}:
            errors.append({"code": "invalid_io_entry", "path": item_path, "message": "Each entry must contain only name and schema"})
            continue
        if not _is_text(item["name"]) or item["name"] in names:
            errors.append({"code": "invalid_io_name", "path": f"{item_path}.name", "message": "Name must be non-empty and unique"})
        if _is_text(item["name"]):
            names.add(item["name"])
        if not _safe_schema_reference(item["schema"]):
            errors.append({"code": "invalid_schema_reference", "path": f"{item_path}.schema", "message": "Schema reference must be a safe relative path under schemas/ or contracts/"})


def _normalize_permissions(value: Any, path: str, errors: list[dict[str, str]]) -> list[tuple[str, str]]:
    if not isinstance(value, list):
        errors.append({"code": "invalid_permissions", "path": path, "message": "Expected a list"})
        return []
    normalized = []
    for index, item in enumerate(value):
        item_path = f"{path}[{index}]"
        if not isinstance(item, dict) or set(item) != {"action", "resource_scope"}:
            errors.append({"code": "invalid_permission", "path": item_path, "message": "Each permission must contain action and resource_scope"})
            continue
        action, scope = item["action"], item["resource_scope"]
        if not _is_text(action) or not _is_text(scope):
            errors.append({"code": "invalid_permission", "path": item_path, "message": "Action and resource_scope must be non-empty trimmed strings"})
            continue
        normalized.append((action, scope))
    if len(normalized) != len(set(normalized)):
        errors.append({"code": "duplicate_permissions", "path": path, "message": "Permissions must be unique"})
    return normalized


def validate_module_manifest(
    manifest: dict[str, Any],
    *,
    supported_contract_versions: list[str],
    nexvita_version: str,
    permission_ceiling: list[dict[str, str]],
    available_dependencies: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Validate module structure, compatibility, dependency integrity, and permissions.

    This is a static contract check only. It does not load, execute, import, or
    deploy the module. The permission ceiling and dependency inventory are
    trusted policy inputs supplied by the caller.
    """
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be an object")
    if not isinstance(supported_contract_versions, list) or not supported_contract_versions or any(not _is_text(item) for item in supported_contract_versions):
        raise ValueError("supported_contract_versions must be a non-empty list of strings")
    if _version_tuple(nexvita_version) is None:
        raise ValueError("nexvita_version must be a semantic version")
    if not isinstance(permission_ceiling, list):
        raise ValueError("permission_ceiling must be a list")
    if available_dependencies is not None and not isinstance(available_dependencies, dict):
        raise ValueError("available_dependencies must be an object")

    errors: list[dict[str, str]] = []
    missing = sorted(_REQUIRED_FIELDS - set(manifest))
    unknown = sorted(set(manifest) - _REQUIRED_FIELDS)
    for field in missing:
        errors.append({"code": "missing_field", "path": field, "message": "Required manifest field is missing"})
    if unknown:
        errors.append({"code": "unknown_manifest_fields", "path": "$", "message": "Unknown fields: " + ", ".join(unknown)})

    module_id = manifest.get("module_id")
    if not isinstance(module_id, str) or not _MODULE_ID.fullmatch(module_id):
        errors.append({"code": "invalid_module_id", "path": "module_id", "message": "module_id must use the nexvita.<domain> identifier form"})
    for field in ("name", "purpose"):
        if not _is_text(manifest.get(field)):
            errors.append({"code": "invalid_text", "path": field, "message": "Field must be a non-empty trimmed string"})

    if _version_tuple(manifest.get("version")) is None:
        errors.append({"code": "invalid_version", "path": "version", "message": "version must use MAJOR.MINOR.PATCH"})
    contract_version = manifest.get("contract_version")
    if contract_version not in supported_contract_versions:
        errors.append({"code": "unsupported_contract_version", "path": "contract_version", "message": "Contract version is not supported"})

    compatibility = manifest.get("compatibility")
    if not isinstance(compatibility, dict) or set(compatibility) != {"nexvita"}:
        errors.append({"code": "invalid_compatibility", "path": "compatibility", "message": "Compatibility must declare only nexvita"})
    required_runtime = compatibility.get("nexvita") if isinstance(compatibility, dict) else None
    compatibility_passed = _version_matches(nexvita_version, required_runtime)
    if not compatibility_passed:
        errors.append({"code": "incompatible_runtime", "path": "compatibility.nexvita", "message": "Manifest does not declare a supported compatible NEXVITA version"})

    _validate_io_schemas(manifest.get("inputs"), "inputs", errors)
    _validate_io_schemas(manifest.get("outputs"), "outputs", errors)

    requested_permissions = _normalize_permissions(
        manifest.get("permissions"), "permissions", errors
    )
    ceiling_permissions = _normalize_permissions(
        permission_ceiling, "permission_ceiling", errors
    )
    exceeded = sorted(set(requested_permissions) - set(ceiling_permissions))
    if exceeded:
        errors.append({"code": "permission_expansion", "path": "permissions", "message": "Requested permissions exceed the supplied ceiling"})
    permission_check = {
        "passed": not exceeded,
        "requested_permissions": [
            {"action": action, "resource_scope": scope}
            for action, scope in sorted(set(requested_permissions))
        ],
        "permission_ceiling": [
            {"action": action, "resource_scope": scope}
            for action, scope in sorted(set(ceiling_permissions))
        ],
        "exceeded_permissions": [
            {"action": action, "resource_scope": scope}
            for action, scope in exceeded
        ],
    }

    dependencies = manifest.get("dependencies")
    if not isinstance(dependencies, list):
        errors.append({"code": "invalid_dependencies", "path": "dependencies", "message": "Expected a list"})
        dependencies = []
    seen_dependencies = set()
    for index, dependency in enumerate(dependencies):
        dep_path = f"dependencies[{index}]"
        if not isinstance(dependency, dict) or set(dependency) != {"module_id", "version", "artifact_sha256"}:
            errors.append({"code": "invalid_dependency", "path": dep_path, "message": "Dependency must contain module_id, version, and artifact_sha256"})
            continue
        dep_id = dependency["module_id"]
        if not isinstance(dep_id, str) or not _MODULE_ID.fullmatch(dep_id):
            errors.append({"code": "invalid_dependency_id", "path": f"{dep_path}.module_id", "message": "Dependency module_id must be valid and unique"})
        elif dep_id in seen_dependencies:
            errors.append({"code": "invalid_dependency_id", "path": f"{dep_path}.module_id", "message": "Dependency module_id must be unique"})
        else:
            seen_dependencies.add(dep_id)
        if not isinstance(dependency["version"], str) or not _VERSION_CONSTRAINT.fullmatch(dependency["version"]):
            errors.append({"code": "invalid_dependency_version", "path": f"{dep_path}.version", "message": "Dependency version must be exact MAJOR.MINOR.PATCH or MAJOR.MINOR.x"})
        if not isinstance(dependency["artifact_sha256"], str) or not _HEX_64.fullmatch(dependency["artifact_sha256"]):
            errors.append({"code": "invalid_dependency_digest", "path": f"{dep_path}.artifact_sha256", "message": "Dependency artifact digest must be lowercase SHA-256"})
        if available_dependencies is not None and isinstance(dep_id, str):
            available = available_dependencies.get(dep_id)
            if not isinstance(available, dict):
                errors.append({"code": "missing_dependency", "path": dep_path, "message": "Declared dependency is not available"})
            else:
                if not _version_matches(available.get("version"), dependency["version"]):
                    errors.append({"code": "dependency_version_mismatch", "path": f"{dep_path}.version", "message": "Available dependency version does not satisfy the declared constraint"})
                if available.get("artifact_sha256") != dependency["artifact_sha256"]:
                    errors.append({"code": "dependency_integrity_mismatch", "path": f"{dep_path}.artifact_sha256", "message": "Available dependency digest does not match the manifest"})

    health_signals = _validate_string_list(manifest.get("health_signals"), "health_signals", errors)
    failure_modes = _validate_string_list(manifest.get("failure_modes"), "failure_modes", errors)
    if not health_signals:
        errors.append({"code": "missing_health_signals", "path": "health_signals", "message": "At least one health signal is required"})
    if not failure_modes:
        errors.append({"code": "missing_failure_modes", "path": "failure_modes", "message": "At least one failure mode is required"})

    recovery = manifest.get("recovery")
    if not isinstance(recovery, dict) or set(recovery) != {"strategy"} or not _is_text(recovery.get("strategy")):
        errors.append({"code": "invalid_recovery", "path": "recovery", "message": "Recovery must declare one non-empty strategy"})

    evidence = manifest.get("evidence")
    if not isinstance(evidence, dict) or set(evidence) != {"status", "tests"}:
        errors.append({"code": "invalid_evidence", "path": "evidence", "message": "Evidence must contain status and tests"})
    else:
        status = evidence.get("status")
        if not isinstance(status, str) or status not in {"proposed", "experimental", "validated", "approved", "active", "deprecated", "revoked"}:
            errors.append({"code": "invalid_evidence_status", "path": "evidence.status", "message": "Unknown lifecycle state"})
        tests = evidence.get("tests")
        if not isinstance(tests, list):
            errors.append({"code": "invalid_evidence_tests", "path": "evidence.tests", "message": "Evidence tests must be a list"})
            tests = []
        passed_tests = 0
        non_passing_tests = 0
        for index, test in enumerate(tests):
            test_path = f"evidence.tests[{index}]"
            if not isinstance(test, dict) or set(test) != {"name", "result", "report_sha256"}:
                errors.append({"code": "invalid_evidence_test", "path": test_path, "message": "Test evidence must contain name, result, and report_sha256"})
                continue
            if not _is_text(test["name"]) or not isinstance(test["result"], str) or test["result"] not in {"passed", "failed", "blocked"} or not isinstance(test["report_sha256"], str) or not _HEX_64.fullmatch(test["report_sha256"]):
                errors.append({"code": "invalid_evidence_test", "path": test_path, "message": "Test evidence fields are invalid"})
            if test["result"] == "passed":
                passed_tests += 1
            elif isinstance(test["result"], str):
                non_passing_tests += 1
        if status in {"validated", "approved", "active"} and passed_tests == 0:
            errors.append({"code": "missing_validation_evidence", "path": "evidence.tests", "message": "Validated or active modules require at least one passed test report"})
        if status in {"validated", "approved", "active"} and non_passing_tests > 0:
            errors.append({"code": "non_passing_validation_evidence", "path": "evidence.tests", "message": "Validated or active modules cannot contain failed or blocked test reports"})
        if status == "revoked":
            errors.append({"code": "revoked_module", "path": "evidence.status", "message": "Revoked modules cannot pass contract validation"})

    integrity = manifest.get("integrity")
    if (
        not isinstance(integrity, dict)
        or set(integrity) != {"algorithm", "artifact_hash"}
        or integrity.get("algorithm") != "sha256"
        or not isinstance(integrity.get("artifact_hash"), str)
        or not _HEX_64.fullmatch(integrity.get("artifact_hash", ""))
    ):
        errors.append({"code": "invalid_artifact_digest", "path": "integrity", "message": "Integrity must declare a lowercase SHA-256 artifact_hash"})

    lineage = manifest.get("lineage")
    if not isinstance(lineage, dict) or "generation" not in lineage or set(lineage) - {"generation", "source_revision", "parent_artifacts"}:
        errors.append({"code": "invalid_lineage", "path": "lineage", "message": "Lineage must declare generation and only supported lineage fields"})
    else:
        if not _is_text(lineage.get("generation")):
            errors.append({"code": "invalid_lineage_generation", "path": "lineage.generation", "message": "Generation must be a non-empty string"})
        if "source_revision" in lineage and (
            not isinstance(lineage["source_revision"], str)
            or not _HEX_40.fullmatch(lineage["source_revision"])
        ):
            errors.append({"code": "invalid_source_revision", "path": "lineage.source_revision", "message": "source_revision must be a 40-character commit SHA"})
        if "parent_artifacts" in lineage:
            parents = lineage["parent_artifacts"]
            if not isinstance(parents, list) or any(not isinstance(item, str) or not _HEX_64.fullmatch(item) for item in parents):
                errors.append({"code": "invalid_parent_artifacts", "path": "lineage.parent_artifacts", "message": "parent_artifacts must be SHA-256 digests"})

    try:
        manifest_digest = _digest(manifest)
    except (TypeError, ValueError):
        manifest_digest = None
        errors.append({"code": "non_json_manifest", "path": "$", "message": "Manifest must contain JSON-compatible values"})

    return {
        "schema_version": "1.0",
        "classification": "SIMULATION_ONLY",
        "module_id": module_id,
        "valid": not errors,
        "errors": errors,
        "manifest_sha256": manifest_digest,
        "compatibility": {
            "passed": compatibility_passed,
            "required_nexvita": required_runtime,
            "actual_nexvita": nexvita_version,
        },
        "permission_check": permission_check,
        "execution_permitted": False,
    }
