import json

import pytest

from nexvita_governance.capability_factory import (
    CapabilityFactoryError,
    generate_capability_scaffold,
    finalize_capability_manifest,
)


PROPOSAL = {
    "module_id": "nexvita.intelligence.test_analyzer",
    "name": "Test Analyzer",
    "purpose": "Analyze a supplied synthetic input and report a bounded result.",
    "hypothesis": "A deterministic analyzer can reduce repeated manual checks.",
    "risk_tier": "low",
    "requested_permissions": [],
    "inputs": ["source_text"],
    "outputs": ["analysis_report"],
    "failure_modes": ["invalid_input", "stale_source"],
    "recovery_strategy": "Disable the candidate and preserve its last valid report.",
}


def test_factory_creates_reviewable_non_executable_scaffold():
    result = generate_capability_scaffold(PROPOSAL)

    assert result["lifecycle_state"] == "proposed"
    assert result["execution_permitted"] is False
    assert len(result["bundle_sha256"]) == 64
    assert set(result["files"]) == {
        "CAPABILITY_PROPOSAL.json",
        "README.md",
        "TEST_PLAN.md",
        "NMC_MANIFEST.template.json",
    }
    assert "PENDING" in result["files"]["NMC_MANIFEST.template.json"]
    assert ".py" not in " ".join(result["files"])


def test_factory_binds_all_scaffold_files_into_digest():
    first = generate_capability_scaffold(PROPOSAL)
    changed = {**PROPOSAL, "hypothesis": "A different testable hypothesis."}
    second = generate_capability_scaffold(changed)

    assert first["bundle_sha256"] != second["bundle_sha256"]


def test_factory_rejects_unknown_fields_and_invalid_module_ids():
    with pytest.raises(CapabilityFactoryError, match="fields"):
        generate_capability_scaffold({**PROPOSAL, "execute": True})
    with pytest.raises(CapabilityFactoryError, match="module_id"):
        generate_capability_scaffold({**PROPOSAL, "module_id": "nexvita../escape"})


def test_factory_rejects_duplicate_or_unsafe_io_names():
    with pytest.raises(CapabilityFactoryError, match="unique"):
        generate_capability_scaffold({**PROPOSAL, "inputs": ["source_text", "source_text"]})
    with pytest.raises(CapabilityFactoryError, match="identifier"):
        generate_capability_scaffold({**PROPOSAL, "outputs": ["../report"]})


def test_factory_rejects_permission_expansion_shapes_and_duplicate_permissions():
    invalid = [{"action": "network", "resource_scope": "*", "admin": True}]
    with pytest.raises(CapabilityFactoryError, match="permission"):
        generate_capability_scaffold({**PROPOSAL, "requested_permissions": invalid})
    permission = {"action": "read", "resource_scope": "synthetic_input"}
    with pytest.raises(CapabilityFactoryError, match="unique"):
        generate_capability_scaffold({**PROPOSAL, "requested_permissions": [permission, permission]})


def test_factory_rejects_invalid_risk_and_empty_recovery_strategy():
    with pytest.raises(CapabilityFactoryError, match="risk_tier"):
        generate_capability_scaffold({**PROPOSAL, "risk_tier": "unrestricted"})
    with pytest.raises(CapabilityFactoryError, match="recovery_strategy"):
        generate_capability_scaffold({**PROPOSAL, "recovery_strategy": " "})


def test_factory_rejects_unhashable_risk_tier():
    with pytest.raises(CapabilityFactoryError, match="risk_tier"):
        generate_capability_scaffold({**PROPOSAL, "risk_tier": []})


def finalize(proposal=PROPOSAL, permission_ceiling=None):
    scaffold = generate_capability_scaffold(proposal)
    return finalize_capability_manifest(
        scaffold["files"]["NMC_MANIFEST.template.json"],
        artifact_sha256="a" * 64,
        supported_contract_versions=["0.1"],
        nexvita_version="0.1.0",
        permission_ceiling=[] if permission_ceiling is None else permission_ceiling,
    )


def test_finalizer_reuses_nmc_validator_without_promoting_candidate():
    result = finalize()

    assert result["contract_validation"]["valid"] is True
    assert result["manifest"]["integrity"]["artifact_hash"] == "a" * 64
    assert result["manifest"]["evidence"]["status"] == "proposed"
    assert result["lifecycle_state"] == "proposed"
    assert result["execution_permitted"] is False


def test_finalizer_reports_permission_ceiling_failure_without_granting_access():
    permission = {"action": "read", "resource_scope": "synthetic_input"}
    proposal = {**PROPOSAL, "requested_permissions": [permission]}
    result = finalize(proposal, permission_ceiling=[])

    assert result["contract_validation"]["valid"] is False
    assert result["lifecycle_state"] == "proposed"
    assert result["execution_permitted"] is False


def test_finalizer_rejects_bad_digest_and_non_pending_template():
    scaffold = generate_capability_scaffold(PROPOSAL)
    template = scaffold["files"]["NMC_MANIFEST.template.json"]
    with pytest.raises(CapabilityFactoryError, match="artifact_sha256"):
        finalize_capability_manifest(
            template, artifact_sha256="not-a-digest",
            supported_contract_versions=["0.1"], nexvita_version="0.1.0",
            permission_ceiling=[],
        )

    manifest = json.loads(template)
    manifest["integrity"]["artifact_hash"] = "b" * 64
    with pytest.raises(CapabilityFactoryError, match="PENDING"):
        finalize_capability_manifest(
            manifest, artifact_sha256="a" * 64,
            supported_contract_versions=["0.1"], nexvita_version="0.1.0",
            permission_ceiling=[],
        )


def test_finalizer_rejects_non_json_manifest_objects():
    with pytest.raises(CapabilityFactoryError, match="JSON-compatible"):
        finalize_capability_manifest(
            {"invalid": object()}, artifact_sha256="a" * 64,
            supported_contract_versions=["0.1"], nexvita_version="0.1.0",
            permission_ceiling=[],
        )
