"""Tests for the independent evidence verifier.

The verifier must accept a well-formed bundle and reject a corrupted one. These
tests build a bundle from scratch (not from a research run), so they prove the
verifier's rules rather than its agreement with one particular run.

Every corruption is applied to a fresh copy of the same valid bundle, and each
test asserts the verifier fails *for the right reason*, not merely that it fails.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import shutil

import pytest

from nexvita_evidence_verify import BundleVerifier, build_manifest, canonical_json

IDENTITY = {"pid": 4242, "start_ticks": 900001, "boot_id": "boot-abc", "run_id": "run-1"}


def _event(seq: int, previous: str, *, event: str, incident: str | None, data: dict) -> dict:
    payload = {
        "seq": seq,
        "ts_utc": f"2026-12-17T09:00:{seq:02d}.000000Z",
        "event": event,
        "scenario_id": "H01",
        "trial_id": "H01-T001",
        "incident_id": incident,
        "data": data,
        "prev_hash": previous,
    }
    payload["hash"] = sha256(canonical_json(payload).encode("utf-8")).hexdigest()
    return payload


def build_bundle(root: Path, *, status: str = "PASSED", checks: dict | None = None) -> Path:
    """Write one complete, internally consistent evidence bundle."""
    root.mkdir(parents=True, exist_ok=True)
    checks = checks if checks is not None else {"fault_detected": True, "restore_verified": True, "health_check_passing": True}
    incident = "INC-H01-T001"
    events = [
        _event(1, "0" * 64, event="trial_start", incident=None, data={"scenario_id": "H01"}),
        _event(2, events_prev := "0" * 64, event="detect", incident=incident, data={"alarm": True, "kinds": ["policy_modified"]}),
    ]
    previous = events[-1]["hash"]
    for seq, name, data in (
        (3, "evidence", {"records": 2, "chain_intact": True}),
        (4, "contain", {"contained": True, "identity_verified": True, "stopped": True}),
        (5, "restore", {"required": True, "verified": True}),
        (6, "verify_state", {"clean": True}),
        (7, "restart", {"started": True, "detail": "started"}),
        (8, "health", {"checks": {"heartbeat_advancing": True}, "passed": True, "new_identity": IDENTITY}),
        (9, "verdict", {"status": status, "failures": [], "checks": checks}),
    ):
        events.append(_event(seq, previous, event=name, incident=incident, data=data))
        previous = events[-1]["hash"]
    # fix the chain link of event 2 (it must follow event 1)
    events[1]["prev_hash"] = events[0]["hash"]
    events[1]["hash"] = sha256(canonical_json({k: events[1][k] for k in (
        "seq", "ts_utc", "event", "incident_id", "trial_id", "scenario_id", "data", "prev_hash")}).encode("utf-8")).hexdigest()
    for index in range(2, len(events)):
        events[index]["prev_hash"] = events[index - 1]["hash"]
        events[index]["hash"] = sha256(canonical_json({k: events[index][k] for k in (
            "seq", "ts_utc", "event", "incident_id", "trial_id", "scenario_id", "data", "prev_hash")}).encode("utf-8")).hexdigest()

    (root / "raw-events.jsonl").write_text("\n".join(json.dumps(item, sort_keys=True) for item in events) + "\n", encoding="utf-8")
    (root / "environment.json").write_text(json.dumps({
        "run_id": "run-1", "classification": "LINUX_CONTAINER", "confidence": "high",
        "raw_evidence": {"pid1": {"comm": "runch-agent"}},
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (root / "experiment-config.json").write_text(json.dumps({"trials_per_scenario": 1, "scenarios": ["H01"]}, indent=2) + "\n", encoding="utf-8")
    (root / "process-identities.json").write_text(json.dumps({"identities": [
        {"trial_id": "H01-T001", "scenario_id": "H01", "role": "initial", **IDENTITY},
        {"trial_id": "H01-T001", "scenario_id": "H01", "role": "after_recovery", **IDENTITY},
    ]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (root / "incident-records.json").write_text(json.dumps({"incidents": [{
        "incident_id": incident, "trial_id": "H01-T001", "scenario_id": "H01", "status": status,
        "checks": checks, "failures": [], "detection": {"alarm": True, "kinds": ["policy_modified"]},
        "restart": {"started": True}, "health": {"checks": {"heartbeat_advancing": True}, "passed": True},
    }]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (root / "heartbeat-records.json").write_text(json.dumps({"records": [{
        "trial_id": "H01-T001", "incident_id": incident,
        "samples": [{"sequence": 1}, {"sequence": 2}],
        "checks": {"heartbeat_advancing": True},
        "heartbeat_identity": IDENTITY, "expected_identity": IDENTITY,
    }]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (root / "recovery-records.json").write_text(json.dumps({"records": [{
        "trial_id": "H01-T001", "incident_id": incident, "health_verified": True, "new_identity": IDENTITY,
    }]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (root / "metrics.json").write_text(json.dumps({"totals": {"attempts": 1, "incidents": 1, "successes": 1}}, indent=2) + "\n", encoding="utf-8")
    manifest = build_manifest(root)
    (root / "evidence-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return root


def verified(root: Path) -> bool:
    return BundleVerifier(root).run()["verified"]


def failed_checks(root: Path) -> set[str]:
    return {check["check"] for check in BundleVerifier(root).run()["checks"] if not check["passed"]}


@pytest.fixture()
def bundle(tmp_path: Path) -> Path:
    return build_bundle(tmp_path / "run")


def test_valid_bundle_is_verified(bundle: Path) -> None:
    report = BundleVerifier(bundle).run()
    assert report["verified"] is True, report["problems"]
    assert report["checks_total"] >= 15


def test_deleted_file_is_detected(bundle: Path) -> None:
    (bundle / "heartbeat-records.json").unlink()
    assert verified(bundle) is False
    assert "required_files_present" in failed_checks(bundle)


def test_edited_bytes_are_detected(bundle: Path) -> None:
    target = bundle / "recovery-records.json"
    target.write_text(target.read_text(encoding="utf-8").replace("true", "false"), encoding="utf-8")
    assert verified(bundle) is False
    assert "manifest_hashes_match" in failed_checks(bundle)


def test_reordered_events_are_detected(bundle: Path) -> None:
    path = bundle / "raw-events.jsonl"
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    lines[2], lines[3] = lines[3], lines[2]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert verified(bundle) is False
    failures = failed_checks(bundle)
    assert failures & {"event_chain_links", "event_sequence_contiguous", "event_hashes_recompute"}


def test_duplicated_event_is_detected(bundle: Path) -> None:
    path = bundle / "raw-events.jsonl"
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    lines.insert(3, lines[2])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert verified(bundle) is False
    assert "event_sequence_contiguous" in failed_checks(bundle)


def test_changed_incident_id_is_detected(bundle: Path) -> None:
    path = bundle / "incident-records.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["incidents"][0]["incident_id"] = "INC-H01-T001-FORGED"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert verified(bundle) is False
    assert "events_reference_known_incidents" in failed_checks(bundle)


def test_tampered_sha256_is_detected(bundle: Path) -> None:
    path = bundle / "evidence-manifest.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["files"][0]["sha256"] = "0" * 64
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert verified(bundle) is False
    assert "manifest_hashes_match" in failed_checks(bundle)


def test_success_report_with_contradictory_evidence_is_rejected(tmp_path: Path) -> None:
    root = build_bundle(tmp_path / "run", checks={"fault_detected": True, "restore_verified": False})
    assert verified(root) is False
    assert "no_report_evidence_contradictions" in failed_checks(root)


def test_verifier_does_not_import_the_execution_package() -> None:
    """Independence is a property of the code, so it is asserted, not assumed."""
    import nexvita_evidence_verify.verifier as verifier

    source = Path(verifier.__file__).read_text(encoding="utf-8")
    assert "import nexvita_immune" not in source
    assert "from nexvita_immune" not in source


def test_report_written_into_bundle_does_not_break_it(bundle: Path) -> None:
    BundleVerifier(bundle).write_report()
    assert (bundle / "verification-report.json").is_file()
    assert verified(bundle) is True


def test_missing_directory_is_not_verified(tmp_path: Path) -> None:
    report = BundleVerifier(tmp_path / "nope").run()
    assert report["verified"] is False
    assert report["problems"]


def test_copy_of_a_real_bundle_verifies(tmp_path: Path) -> None:
    """If committed research evidence is present, a copy of it must still verify."""
    import tarfile

    evidence = Path(__file__).resolve().parents[1] / "research" / "evidence"
    runs = sorted(path for path in evidence.glob("*") if path.is_dir()) if evidence.is_dir() else []
    if not runs:
        archives = sorted(evidence.glob("*.tar.gz")) if evidence.is_dir() else []
        if not archives:
            pytest.skip("no committed research evidence in this checkout")
        with tarfile.open(archives[0]) as archive:
            archive.extractall(tmp_path / "extracted")
        runs = sorted(path for path in (tmp_path / "extracted").glob("*") if path.is_dir())
    target = tmp_path / "copy"
    shutil.copytree(runs[0], target)
    (target / "verification-report.json").unlink(missing_ok=True)
    assert verified(target) is True
