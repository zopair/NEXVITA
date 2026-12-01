import pytest

from nexvita_governance.generation_manager import (
    GenerationPlanError,
    build_successor_generation_plan,
)


def artifact(artifact_id, **changes):
    value = {
        "artifact_id": artifact_id,
        "kind": "module_contract",
        "source_generation": "gen-001",
        "lifecycle_state": "validated",
        "artifact_sha256": "a" * 64,
        "evidence_sha256": "b" * 64,
        "compatible": True,
        "integrity_verified": True,
        "revoked": False,
    }
    value.update(changes)
    return value


def plan(artifacts):
    return build_successor_generation_plan(
        parent_generation="gen-001",
        generation_id="gen-002",
        artifacts=artifacts,
    )


def test_generation_plan_inherits_only_validated_parent_artifacts():
    result = plan([
        artifact("module-A"),
        artifact("knowledge-B", kind="knowledge_artifact", lifecycle_state="approved"),
    ])

    assert [item["artifact_id"] for item in result["inherited_artifacts"]] == [
        "knowledge-B", "module-A"
    ]
    assert result["inheritance_count"] == 2
    assert result["promotion_permitted"] is False
    assert result["execution_permitted"] is False
    assert len(result["plan_sha256"]) == 64


def test_generation_plan_excludes_experimental_revoked_and_incompatible_artifacts():
    result = plan([
        artifact("experimental", lifecycle_state="experimental"),
        artifact("revoked", lifecycle_state="revoked", revoked=True),
        artifact("incompatible", compatible=False),
        artifact("unverified", integrity_verified=False),
        artifact("sibling", source_generation="gen-sibling"),
    ])

    assert result["inherited_artifacts"] == []
    assert {item["artifact_id"] for item in result["excluded_artifacts"]} == {
        "experimental", "revoked", "incompatible", "unverified", "sibling"
    }


def test_generation_plan_rejects_duplicate_ids_and_unknown_fields():
    with pytest.raises(GenerationPlanError, match="unique"):
        plan([artifact("same"), artifact("same")])
    with pytest.raises(GenerationPlanError, match="fields"):
        plan([{**artifact("candidate"), "execute": True}])


def test_generation_plan_rejects_invalid_digest_and_boolean_flags():
    with pytest.raises(GenerationPlanError, match="SHA-256"):
        plan([artifact("bad-digest", artifact_sha256="pending")])
    with pytest.raises(GenerationPlanError, match="boolean"):
        plan([artifact("bad-flag", compatible=1)])


def test_generation_plan_requires_distinct_generation_ids_and_stable_digest():
    first = plan([artifact("module-A")])
    second = plan([artifact("module-A")])
    assert first["plan_sha256"] == second["plan_sha256"]
    with pytest.raises(GenerationPlanError, match="distinct"):
        build_successor_generation_plan(
            parent_generation="gen-001", generation_id="gen-001", artifacts=[]
        )


def test_generation_plan_rejects_unhashable_kind_and_state():
    with pytest.raises(GenerationPlanError, match="kind"):
        plan([artifact("bad-kind", kind=[])])
    with pytest.raises(GenerationPlanError, match="lifecycle_state"):
        plan([artifact("bad-state", lifecycle_state=[])])
