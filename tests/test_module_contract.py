import pytest

from nexvita_governance.module_contract import validate_module_manifest


def _manifest():
    return {
        "module_id": "nexvita.example.health-sensor",
        "name": "Example Health Sensor",
        "purpose": "Emit synthetic component health observations",
        "version": "0.1.0",
        "contract_version": "0.1",
        "compatibility": {"nexvita": "0.1.x"},
        "inputs": [],
        "outputs": [
            {
                "name": "health_observation",
                "schema": "schemas/health-observation.schema.json",
            }
        ],
        "permissions": [
            {
                "action": "read",
                "resource_scope": "contracts/health-observation.schema.json",
            }
        ],
        "dependencies": [
            {
                "module_id": "nexvita.core.immune",
                "version": "0.1.x",
                "artifact_sha256": "b" * 64,
            }
        ],
        "health_signals": ["status", "last_observation_at"],
        "failure_modes": ["stale_observation", "invalid_payload"],
        "recovery": {"strategy": "disable_sensor_and_preserve_last_valid_record"},
        "evidence": {
            "status": "experimental",
            "tests": [
                {
                    "name": "unit-tests",
                    "result": "passed",
                    "report_sha256": "c" * 64,
                }
            ],
        },
        "integrity": {"algorithm": "sha256", "artifact_hash": "d" * 64},
        "lineage": {
            "generation": "A",
            "source_revision": "a" * 40,
            "parent_artifacts": [],
        },
    }


def _validate(manifest=None, **overrides):
    args = {
        "supported_contract_versions": ["0.1"],
        "nexvita_version": "0.1.4",
        "permission_ceiling": [
            {
                "action": "read",
                "resource_scope": "contracts/health-observation.schema.json",
            }
        ],
        "available_dependencies": {
            "nexvita.core.immune": {
                "version": "0.1.2",
                "artifact_sha256": "b" * 64,
            }
        },
    }
    args.update(overrides)
    return validate_module_manifest(manifest or _manifest(), **args)


def test_valid_module_contract_passes_compatibility_and_permission_checks():
    report = _validate()

    assert report["valid"] is True
    assert report["errors"] == []
    assert report["compatibility"]["passed"] is True
    assert report["permission_check"]["passed"] is True
    assert report["execution_permitted"] is False
    assert report["manifest_sha256"]


def test_unsupported_contract_version_fails_closed():
    manifest = _manifest()
    manifest["contract_version"] = "9.9"

    report = _validate(manifest)

    assert report["valid"] is False
    assert any(error["code"] == "unsupported_contract_version" for error in report["errors"])


def test_incompatible_runtime_version_is_reported():
    report = _validate(nexvita_version="0.2.0")

    assert report["valid"] is False
    assert report["compatibility"]["passed"] is False


def test_schema_path_traversal_is_rejected():
    manifest = _manifest()
    manifest["outputs"][0]["schema"] = "../../secrets.json"

    report = _validate(manifest)

    assert report["valid"] is False
    assert any(error["code"] == "invalid_schema_reference" for error in report["errors"])


def test_permission_expansion_is_rejected():
    manifest = _manifest()
    manifest["permissions"].append(
        {"action": "network", "resource_scope": "external/*"}
    )

    report = _validate(manifest)

    assert report["valid"] is False
    assert report["permission_check"]["passed"] is False
    assert report["permission_check"]["exceeded_permissions"] == [
        {"action": "network", "resource_scope": "external/*"}
    ]


def test_missing_or_mismatched_dependency_is_rejected():
    report = _validate(available_dependencies={})

    assert report["valid"] is False
    assert any(error["code"] == "missing_dependency" for error in report["errors"])

    report = _validate(
        available_dependencies={
            "nexvita.core.immune": {
                "version": "0.1.2",
                "artifact_sha256": "f" * 64,
            }
        }
    )
    assert any(error["code"] == "dependency_integrity_mismatch" for error in report["errors"])


def test_validated_lifecycle_requires_passed_evidence():
    manifest = _manifest()
    manifest["evidence"] = {"status": "validated", "tests": []}

    report = _validate(manifest)

    assert report["valid"] is False
    assert any(error["code"] == "missing_validation_evidence" for error in report["errors"])


def test_invalid_artifact_digest_and_additional_manifest_fields_are_rejected():
    manifest = _manifest()
    manifest["integrity"]["artifact_hash"] = "PENDING"
    manifest["unexpected"] = True

    report = _validate(manifest)

    assert report["valid"] is False
    codes = {error["code"] for error in report["errors"]}
    assert "invalid_artifact_digest" in codes
    assert "unknown_manifest_fields" in codes


def test_manifest_digest_changes_when_contract_content_changes():
    first = _validate()
    manifest = _manifest()
    manifest["purpose"] = "Changed purpose"
    second = _validate(manifest)

    assert first["manifest_sha256"] != second["manifest_sha256"]


def test_invalid_manifest_and_policy_inputs_are_reported():
    with pytest.raises(ValueError, match="manifest"):
        validate_module_manifest(
            [],
            supported_contract_versions=["0.1"],
            nexvita_version="0.1.0",
            permission_ceiling=[],
        )

    with pytest.raises(ValueError, match="permission_ceiling"):
        validate_module_manifest(
            _manifest(),
            supported_contract_versions=["0.1"],
            nexvita_version="0.1.0",
            permission_ceiling="read",
        )


def test_malformed_dependency_id_and_encoded_schema_traversal_fail_without_crashing():
    manifest = _manifest()
    manifest["dependencies"][0]["module_id"] = ["not", "a", "module"]
    manifest["outputs"][0]["schema"] = "schemas/%2e%2e/secret.json"

    report = _validate(manifest, available_dependencies={})

    codes = {error["code"] for error in report["errors"]}
    assert "invalid_dependency_id" in codes
    assert "invalid_schema_reference" in codes


def test_validated_lifecycle_rejects_any_failed_or_blocked_test():
    manifest = _manifest()
    manifest["evidence"] = {
        "status": "validated",
        "tests": [
            {"name": "unit", "result": "passed", "report_sha256": "c" * 64},
            {"name": "security", "result": "failed", "report_sha256": "e" * 64},
        ],
    }

    report = _validate(manifest)

    assert report["valid"] is False
    assert any(error["code"] == "non_passing_validation_evidence" for error in report["errors"])
