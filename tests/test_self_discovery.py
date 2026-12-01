import pytest

from nexvita_intelligence import SelfDiscoveryError, build_capability_profile


def component(component_id, **changes):
    item = {
        "component_id": component_id,
        "name": component_id.replace("-", " ").title(),
        "capabilities": ["knowledge_fusion"],
        "lifecycle_state": "validated",
        "test_status": "passed",
        "integrity_verified": True,
        "artifact_sha256": "a" * 64,
        "dependencies": [],
        "limitations": ["Caller-supplied evidence is not authenticated."],
    }
    item.update(changes)
    return item


def test_self_discovery_marks_verified_coverage_and_preserves_limitations():
    result = build_capability_profile(
        [component("fusion-core")], desired_capabilities=["knowledge_fusion", "world_explorer"]
    )

    assert result["capability_coverage"][0]["status"] == "verified_implementation"
    assert result["missing_capabilities"] == ["world_explorer"]
    assert result["components"][0]["status"] == "verified_implementation"
    assert result["execution_permitted"] is False
    assert result["limitations"]


def test_self_discovery_does_not_mislabel_proposed_or_revoked_components():
    result = build_capability_profile([
        component("planned", lifecycle_state="proposed", test_status="not_run", integrity_verified=False, artifact_sha256=None),
        component("revoked", lifecycle_state="revoked"),
    ])

    states = {item["component_id"]: item["status"] for item in result["components"]}
    assert states == {"planned": "planned_or_experimental", "revoked": "revoked"}


def test_self_discovery_marks_failed_integrity_or_tests_as_unverified():
    result = build_capability_profile([
        component("failed-tests", test_status="failed"),
        component("bad-integrity", integrity_verified=False),
    ])

    assert all(item["status"] == "unverified_implementation" for item in result["components"])


def test_self_discovery_detects_mixed_coverage_and_duplicate_component_ids():
    result = build_capability_profile([
        component("verified"),
        component("candidate", lifecycle_state="experimental", test_status="not_run", integrity_verified=False, artifact_sha256=None),
    ])
    assert result["capability_coverage"][0]["status"] == "mixed"

    with pytest.raises(SelfDiscoveryError, match="unique"):
        build_capability_profile([component("duplicate"), component("duplicate")])


def test_self_discovery_rejects_invalid_digest_and_unknown_fields():
    with pytest.raises(SelfDiscoveryError, match="SHA-256"):
        build_capability_profile([component("bad", artifact_sha256="pending")])
    with pytest.raises(SelfDiscoveryError, match="fields"):
        build_capability_profile([{**component("unknown"), "run_code": True}])


def test_self_discovery_rejects_unhashable_state_and_missing_artifact_digest():
    with pytest.raises(SelfDiscoveryError, match="lifecycle_state"):
        build_capability_profile([component("bad-state", lifecycle_state=[])])
    with pytest.raises(SelfDiscoveryError, match="require an artifact"):
        build_capability_profile([component("missing-digest", artifact_sha256=None)])
