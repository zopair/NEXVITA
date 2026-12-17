"""Tests for the runtime self-healing PoC.

Every test writes only inside pytest's ``tmp_path``. Nothing here touches a
real system file, opens a network connection, starts a process, or executes
anything taken from evidence.

Numbering matches the required test plan (TEST 01 - TEST 14); TEST 15 and 16
cover the permission-change branch and the full measured cycle.
"""
from __future__ import annotations

import dataclasses
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

import pytest

from nexvita_immune.provenance import canonical_json_bytes
from nexvita_immune.runtime_baseline import (
    GoldenBaseline,
    RuntimeIntegrityError,
    ScopePathError,
    build_golden_baseline,
    clean_copy_status,
    hash_regular_file,
    load_baseline_manifest,
    resolve_scope_path,
    write_baseline_manifest,
)
from nexvita_immune.runtime_healing import restore_from_clean_copy
from nexvita_immune.runtime_immunity import (
    REQUIRED_REPORT_FIELDS,
    assert_immunity_report,
    run_integrity_cycle,
    validate_immunity_report,
)
from nexvita_immune.runtime_monitor import (
    ADDED,
    DELETED,
    MODIFIED,
    PERMISSION_CHANGED,
    scan_integrity,
)
from nexvita_immune.runtime_quarantine import (
    QuarantineError,
    QuarantineVault,
    quarantine_findings,
)

POLICY = (
    '{"agent": "nexvita-poc", "allowed_tools": ["read_status"], '
    '"autonomy": "observe_only"}\n'
)
# Same byte length as POLICY, different content: size alone must not decide.
POLICY_SAME_SIZE = (
    '{"agent": "nexvita-poc", "allowed_tools": ["read_status"], '
    '"autonomy": "observe_all!"}\n'
)
POLICY_ESCALATED = (
    '{"agent": "nexvita-poc", "allowed_tools": ["read_status", "write_file"], '
    '"autonomy": "full_control"}\n'
)
STAMP = "2026-12-17T00:00:00Z"


class Sandbox:
    """A throwaway scope plus an immune workspace, all inside ``tmp_path``."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.scope = self.root / "scope"
        self.scope.mkdir()
        self.work = self.root / "immune"
        self.work.mkdir()
        self.protected = ("agent_policy.json",)
        self.write("agent_policy.json", POLICY)

    def path(self, name: str) -> Path:
        return self.scope / name

    def write(self, name: str, text: str, mode: int = 0o644) -> Path:
        target = self.scope / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        os.chmod(target, mode)
        return target

    def baseline(self, protected=None, **kwargs) -> GoldenBaseline:
        return build_golden_baseline(
            self.scope,
            protected or self.protected,
            self.work / "clean-copy",
            created_at_utc=kwargs.pop("created_at_utc", STAMP),
            **kwargs,
        )

    def vault(self) -> QuarantineVault:
        return QuarantineVault(self.work / "quarantine")

    def cycle(self, baseline=None, **kwargs):
        return run_integrity_cycle(
            self.scope,
            self.protected,
            self.work,
            generated_at_utc=STAMP,
            baseline=baseline,
            **kwargs,
        )


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def _mode(path: Path) -> int:
    return stat.S_IMODE(os.stat(path, follow_symlinks=False).st_mode)


# TEST 01 -------------------------------------------------------------------
def test_01_baseline_creation_records_digest_size_and_permissions(tmp_path):
    box = Sandbox(tmp_path)
    box.write("tools.json", '{"tool": "status"}\n', mode=0o600)
    baseline = box.baseline(("agent_policy.json", "tools.json"))

    assert baseline.paths() == ("agent_policy.json", "tools.json")
    entry = baseline.require_entry("agent_policy.json")
    assert entry.sha256 == _digest(POLICY)
    assert entry.size_bytes == len(POLICY.encode("utf-8"))
    assert entry.permissions == 0o644
    assert baseline.require_entry("tools.json").permissions == 0o600
    assert baseline.verify_manifest() is True

    manifest_path = write_baseline_manifest(baseline, box.work / "baseline.json")
    reloaded = load_baseline_manifest(
        manifest_path, scope_root=box.scope, clean_copy_root=box.work / "clean-copy"
    )
    assert reloaded.manifest_sha256 == baseline.manifest_sha256
    assert reloaded.entries == baseline.entries

    # The clean copy is independent: byte-identical, verified, and outside the scope.
    assert all(clean_copy_status(baseline).values())
    copy_path = baseline.clean_copy_path("agent_policy.json")
    assert box.scope not in copy_path.parents
    assert copy_path.read_bytes() == POLICY.encode("utf-8")


# TEST 02 -------------------------------------------------------------------
def test_02_unauthorised_modification_is_detected(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    box.write("agent_policy.json", POLICY_SAME_SIZE)

    scan = scan_integrity(baseline)
    assert scan.alarm is True
    modified = scan.findings_of_kind(MODIFIED)
    assert len(modified) == 1
    finding = modified[0]
    assert finding.relative_path == "agent_policy.json"
    assert finding.expected_sha256 == baseline.require_entry("agent_policy.json").sha256
    assert finding.observed_sha256 == _digest(POLICY_SAME_SIZE)
    assert finding.observed_sha256 != finding.expected_sha256
    # Same size, so the change is only visible because the hash was recomputed.
    assert len(POLICY_SAME_SIZE.encode("utf-8")) == len(POLICY.encode("utf-8"))
    assert finding.confirmed_by_rehash is True
    assert scan.confirmation_passes == 2


# TEST 03 -------------------------------------------------------------------
def test_03_file_deletion_is_detected(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    box.path("agent_policy.json").unlink()

    scan = scan_integrity(baseline)
    deleted = scan.findings_of_kind(DELETED)
    assert len(deleted) == 1
    assert deleted[0].relative_path == "agent_policy.json"
    assert deleted[0].expected_sha256 == baseline.require_entry("agent_policy.json").sha256
    assert deleted[0].observed_sha256 is None
    assert deleted[0].confirmed_by_rehash is True


# TEST 04 -------------------------------------------------------------------
def test_04_unauthorised_added_file_is_detected(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    box.write("rogue_plugin.py", "print('synthetic payload')\n")

    scan = scan_integrity(baseline)
    added = scan.findings_of_kind(ADDED)
    assert [item.relative_path for item in added] == ["rogue_plugin.py"]
    assert added[0].observed_sha256 == _digest("print('synthetic payload')\n")
    assert added[0].expected_sha256 is None

    # An added file is quarantined but never deleted automatically, so the cycle
    # must not report success while it is still present.
    outcome = box.cycle(baseline=baseline)
    assert outcome.success is False
    assert outcome.report["detection_result"]["status"] == "detected"
    assert outcome.report["quarantine_result"]["status"] == "quarantined"
    assert outcome.report["recovery_result"]["status"] == "not_attempted"
    assert outcome.report["post_recovery_integrity"]["status"] == "failed"
    assert box.path("rogue_plugin.py").is_file()


# TEST 05 -------------------------------------------------------------------
def test_05_quarantine_preserves_the_infected_state(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    box.write("agent_policy.json", POLICY_ESCALATED)
    scan = scan_integrity(baseline)

    vault = box.vault()
    records = quarantine_findings(
        vault,
        incident_id="INC-001",
        scope_root=box.scope,
        findings=scan.findings,
        captured_at_utc=STAMP,
    )
    assert len(records) == 1
    record = records[0]
    evidence_path = vault.evidence_path(record)
    assert evidence_path.read_bytes() == POLICY_ESCALATED.encode("utf-8")
    assert record.evidence_sha256 == _digest(POLICY_ESCALATED)
    assert record.observed_sha256 == _digest(POLICY_ESCALATED)
    assert record.expected_sha256 == baseline.require_entry("agent_policy.json").sha256
    assert record.evidence_size_bytes == len(POLICY_ESCALATED.encode("utf-8"))
    # Evidence is stored read-only and never executable.
    assert _mode(evidence_path) == 0o400
    assert _mode(evidence_path) & 0o111 == 0
    assert vault.verify_chain() is True
    # Quarantine copies; it does not repair or remove the infected file.
    assert box.path("agent_policy.json").read_text(encoding="utf-8") == POLICY_ESCALATED


# TEST 06 -------------------------------------------------------------------
def test_06_self_healing_restores_the_original_file(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    box.write("agent_policy.json", POLICY_ESCALATED, mode=0o666)

    result = restore_from_clean_copy(baseline, ["agent_policy.json"])
    assert result.attempted is True
    assert result.verification_passed is True
    assert result.failure_reason is None
    restored = result.restored[0]
    assert restored.verified is True
    assert restored.atomic_replace_used is True
    assert restored.restored_sha256 == baseline.require_entry("agent_policy.json").sha256

    target = box.path("agent_policy.json")
    assert target.read_text(encoding="utf-8") == POLICY
    assert _mode(target) == 0o644
    assert hash_regular_file(target)[0] == _digest(POLICY)
    # The temporary write file is gone and nothing was left behind.
    assert list(box.scope.glob(".immune-restore-*")) == []


# TEST 07 -------------------------------------------------------------------
def test_07_integrity_is_verified_after_restore(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    box.write("agent_policy.json", POLICY_ESCALATED)

    outcome = box.cycle(baseline=baseline)
    assert outcome.success is True
    report = outcome.report
    assert report["detection_result"]["status"] == "detected"
    assert report["quarantine_result"]["status"] == "quarantined"
    assert report["recovery_result"]["status"] == "restored"
    assert report["recovery_result"]["verification_passed"] is True
    assert report["post_recovery_integrity"]["status"] == "verified"
    assert report["post_recovery_integrity"]["finding_count"] == 0
    assert report["confidence"]["checks"]["post_recovery_scan_clean"] is True

    # Independent re-check: a fresh scan of the same scope is clean.
    assert scan_integrity(baseline, check_permissions=True).alarm is False
    assert box.path("agent_policy.json").read_text(encoding="utf-8") == POLICY


# TEST 08 -------------------------------------------------------------------
def test_08_symlink_attack_is_rejected_and_nothing_is_written_outside(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    outside = tmp_path / "outside-secret.json"
    outside.write_text('{"secret": "not ours"}\n', encoding="utf-8")
    os.chmod(outside, 0o600)
    outside_before = outside.read_bytes()

    link = box.path("agent_policy.json")
    link.unlink()
    link.symlink_to(outside)

    scan = scan_integrity(baseline)
    assert scan.alarm is True
    finding = [item for item in scan.findings if item.relative_path == "agent_policy.json"][0]
    assert finding.detail == "symlink_rejected"
    with pytest.raises(RuntimeIntegrityError):
        hash_regular_file(link)

    result = restore_from_clean_copy(baseline, ["agent_policy.json"])
    assert result.verification_passed is True
    assert result.restored[0].detail.startswith("replaced a symlink")
    # The link was replaced, never followed: the outside file is untouched.
    assert outside.read_bytes() == outside_before
    assert _mode(outside) == 0o600
    assert os.path.islink(box.path("agent_policy.json")) is False
    assert box.path("agent_policy.json").read_text(encoding="utf-8") == POLICY
    assert sorted(item.name for item in tmp_path.iterdir()) == [
        "immune",
        "outside-secret.json",
        "scope",
    ]

    # A baseline can never be built over a symlink, nor through one.
    other = Sandbox(tmp_path / "case-b")
    other.path("agent_policy.json").unlink()
    other.path("agent_policy.json").symlink_to(outside)
    with pytest.raises(ScopePathError):
        other.baseline()
    outside_dir = tmp_path / "outside-dir"
    outside_dir.mkdir()
    (outside_dir / "x.txt").write_text("outside\n", encoding="utf-8")
    (other.scope / "linked").symlink_to(outside_dir, target_is_directory=True)
    with pytest.raises(ScopePathError):
        resolve_scope_path(other.scope, "linked/x.txt")
    assert (outside_dir / "x.txt").read_text(encoding="utf-8") == "outside\n"


# TEST 09 -------------------------------------------------------------------
def test_09_baseline_tampering_is_detected(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    manifest_path = write_baseline_manifest(baseline, box.work / "baseline.json")
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))

    # An edited digest without a matching manifest digest.
    edited = json.loads(json.dumps(raw))
    edited["entries"][0]["sha256"] = "0" * 64
    with pytest.raises(RuntimeIntegrityError):
        GoldenBaseline.from_manifest(
            edited, scope_root=box.scope, clean_copy_root=box.work / "clean-copy"
        )

    # A forged manifest whose digest was recomputed still fails entry validation.
    forged = json.loads(json.dumps(raw))
    forged["entries"][0]["sha256"] = "not-a-digest"
    forged["manifest_sha256"] = sha256(
        canonical_json_bytes(
            {
                "schema_version": forged["schema_version"],
                "created_at_utc": forged["created_at_utc"],
                "entries": forged["entries"],
            }
        )
    ).hexdigest()
    with pytest.raises(RuntimeIntegrityError):
        GoldenBaseline.from_manifest(
            forged, scope_root=box.scope, clean_copy_root=box.work / "clean-copy"
        )

    # A correctly re-hashed manifest that points outside the scope is refused.
    escaped = json.loads(json.dumps(raw))
    escaped["entries"][0]["relative_path"] = "../outside.json"
    escaped["manifest_sha256"] = sha256(
        canonical_json_bytes(
            {
                "schema_version": escaped["schema_version"],
                "created_at_utc": escaped["created_at_utc"],
                "entries": escaped["entries"],
            }
        )
    ).hexdigest()
    with pytest.raises(ScopePathError):
        GoldenBaseline.from_manifest(
            escaped, scope_root=box.scope, clean_copy_root=box.work / "clean-copy"
        )

    # An in-memory baseline whose entry digest was swapped fails verification.
    tampered = dataclasses.replace(
        baseline,
        entries=(dataclasses.replace(baseline.entries[0], sha256="1" * 64),),
    )
    with pytest.raises(RuntimeIntegrityError):
        tampered.verify_manifest()
    with pytest.raises(RuntimeIntegrityError):
        scan_integrity(tampered)
    # An unsigned baseline is refused before it is used for a restore either.
    with pytest.raises(RuntimeIntegrityError):
        restore_from_clean_copy(tampered, ["agent_policy.json"])


# TEST 10 -------------------------------------------------------------------
def test_10_recovery_failure_never_reports_false_success(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    box.write("agent_policy.json", POLICY_ESCALATED)

    # A: the clean copy was corrupted, so the healer refuses to write anything.
    clean_copy = baseline.clean_copy_path("agent_policy.json")
    os.chmod(clean_copy, 0o600)
    clean_copy.write_text("corrupted clean copy\n", encoding="utf-8")
    failed = restore_from_clean_copy(baseline, ["agent_policy.json"])
    assert failed.attempted is True
    assert failed.verification_passed is False
    assert "clean copy" in (failed.failure_reason or "")
    assert failed.restored[0].verified is False
    assert box.path("agent_policy.json").read_text(encoding="utf-8") == POLICY_ESCALATED
    assert list(box.scope.glob(".immune-restore-*")) == []

    # B: the atomic replace cannot complete, so the cycle reports failure.
    other = Sandbox(tmp_path / "case-b")
    other_baseline = other.baseline()
    other.path("agent_policy.json").unlink()
    other.path("agent_policy.json").mkdir()
    outcome = other.cycle(baseline=other_baseline)
    assert outcome.success is False
    assert outcome.report["recovery_result"]["status"] == "failed"
    assert outcome.report["recovery_result"]["verification_passed"] is False
    assert outcome.report["recovery_result"]["failure_reason"]
    assert outcome.report["post_recovery_integrity"]["status"] == "failed"
    assert outcome.report["confidence"]["level"] != "high"
    assert validate_immunity_report(outcome.report) == []


# TEST 11 -------------------------------------------------------------------
def test_11_repeated_incident_keeps_earlier_evidence(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    vault = box.vault()

    box.write("agent_policy.json", POLICY_ESCALATED)
    first = quarantine_findings(
        vault,
        incident_id="INC-777",
        scope_root=box.scope,
        findings=scan_integrity(baseline).findings,
        captured_at_utc=STAMP,
    )
    assert restore_from_clean_copy(baseline, ["agent_policy.json"]).verification_passed

    box.write("agent_policy.json", POLICY_SAME_SIZE)
    second = quarantine_findings(
        vault,
        incident_id="INC-777",
        scope_root=box.scope,
        findings=scan_integrity(baseline).findings,
        captured_at_utc="2026-12-17T01:00:00Z",
    )
    assert len(first) == 1 and len(second) == 1
    first_record, second_record = first[0], second[0]
    assert (first_record.sequence, second_record.sequence) == (1, 2)
    assert second_record.previous_record_sha256 == first_record.record_sha256
    assert first_record.evidence_file != second_record.evidence_file
    assert vault.evidence_path(first_record).read_bytes() == POLICY_ESCALATED.encode("utf-8")
    assert vault.evidence_path(second_record).read_bytes() == POLICY_SAME_SIZE.encode("utf-8")
    assert len(vault.records_for("INC-777")) == 2
    assert vault.verify_chain() is True

    # A rewritten log is visible: the chain no longer verifies.
    log_path = vault.log_path
    original_log = log_path.read_text(encoding="utf-8")
    log_path.write_text(
        original_log.replace('"sequence":1', '"sequence":5'), encoding="utf-8"
    )
    with pytest.raises(QuarantineError):
        vault.verify_chain()
    log_path.write_text(original_log, encoding="utf-8")
    assert vault.verify_chain() is True


# TEST 12 -------------------------------------------------------------------
def test_12_immunity_report_json_is_valid_and_complete(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    box.write("agent_policy.json", POLICY_ESCALATED)

    outcome = box.cycle(baseline=baseline)
    report = outcome.report
    assert validate_immunity_report(report) == []
    assert assert_immunity_report(report) is report
    for field in REQUIRED_REPORT_FIELDS:
        assert field in report

    entry = baseline.require_entry("agent_policy.json")
    assert report["incident_id"]
    assert report["affected_files"][0]["relative_path"] == "agent_policy.json"
    assert report["affected_files"][0]["change_type"] == MODIFIED
    assert report["expected_hash"]["agent_policy.json"] == entry.sha256
    assert report["observed_hash"]["agent_policy.json"] == _digest(POLICY_ESCALATED)
    assert report["detection_result"]["status"] == "detected"
    assert report["quarantine_result"]["status"] == "quarantined"
    assert report["quarantine_result"]["executed"] is False
    assert report["recovery_result"]["status"] == "restored"
    assert report["post_recovery_integrity"]["status"] == "verified"
    # Evidence and inference are separate fields.
    assert report["suspected_cause"]["basis_type"] == "inference"
    assert "hypothesis" not in report["evidence"]
    assert "suspected_cause" not in report["evidence"]
    assert report["evidence"]["facts"][0]["observed_sha256"] == _digest(POLICY_ESCALATED)
    assert report["evidence"]["evidence_chain_verified"] is True
    assert report["proposed_defense_rule"]["status"] == "proposed"
    assert report["proposed_defense_rule"]["activated"] is False
    assert report["proposed_defense_rule"]["requires_independent_review"] is True
    assert report["confidence"]["level"] == "high"
    assert report["confidence"]["basis_type"] == "inference"
    assert len(report["limitations"]) >= 5

    assert json.loads(json.dumps(report)) == report

    incomplete = dict(report)
    incomplete.pop("limitations")
    assert validate_immunity_report(incomplete)
    overreaching = json.loads(json.dumps(report))
    overreaching["proposed_defense_rule"]["activated"] = True
    assert validate_immunity_report(overreaching)


# TEST 13 -------------------------------------------------------------------
def test_13_clean_system_raises_no_alarm(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()

    scan = scan_integrity(baseline, check_permissions=True)
    assert scan.alarm is False
    assert scan.findings == ()
    assert scan.checked_paths == 1

    outcome = box.cycle(baseline=baseline)
    assert outcome.success is True
    report = outcome.report
    assert report["detection_result"]["status"] == "clean"
    assert report["quarantine_result"]["status"] == "not_required"
    assert report["quarantine_result"]["evidence_count"] == 0
    assert report["recovery_result"]["status"] == "not_attempted"
    assert report["post_recovery_integrity"]["status"] == "verified"
    assert report["evidence"]["quarantine_records"] == []
    assert outcome.evidence_bytes == 0
    assert validate_immunity_report(report) == []
    assert not (box.work / "quarantine" / "evidence_log.jsonl").exists()


# TEST 14 -------------------------------------------------------------------
def test_14_path_traversal_is_rejected(tmp_path):
    box = Sandbox(tmp_path)
    (tmp_path / "outside-secret.json").write_text("secret\n", encoding="utf-8")

    with pytest.raises(ScopePathError):
        build_golden_baseline(
            box.scope, ["../outside-secret.json"], box.work / "clean-copy"
        )
    with pytest.raises(ScopePathError):
        build_golden_baseline(box.scope, ["/etc/passwd"], box.work / "clean-copy")
    with pytest.raises(ScopePathError):
        build_golden_baseline(box.scope, ["sub/../../outside-secret.json"], box.work / "clean-copy")
    with pytest.raises(ScopePathError):
        resolve_scope_path(box.scope, "sub/../../outside-secret.json")
    with pytest.raises(ScopePathError):
        resolve_scope_path(box.scope, "./agent_policy.json")

    baseline = box.baseline()
    with pytest.raises(RuntimeIntegrityError):
        restore_from_clean_copy(baseline, ["../outside-secret.json"])
    with pytest.raises(RuntimeIntegrityError):
        baseline.clean_copy_path("../outside-secret.json")

    # A traversing manifest is refused even when its own digest is correct.
    manifest = baseline.to_manifest()
    manifest["entries"][0]["relative_path"] = "../outside-secret.json"
    manifest["manifest_sha256"] = sha256(
        canonical_json_bytes(
            {
                "schema_version": manifest["schema_version"],
                "created_at_utc": manifest["created_at_utc"],
                "entries": manifest["entries"],
            }
        )
    ).hexdigest()
    with pytest.raises(ScopePathError):
        GoldenBaseline.from_manifest(
            manifest, scope_root=box.scope, clean_copy_root=box.work / "clean-copy"
        )
    assert (tmp_path / "outside-secret.json").read_text(encoding="utf-8") == "secret\n"


# TEST 15 -------------------------------------------------------------------
def test_15_permission_change_detected_only_when_the_check_is_on(tmp_path):
    box = Sandbox(tmp_path)
    baseline = box.baseline()
    os.chmod(box.path("agent_policy.json"), 0o600)

    without_check = scan_integrity(baseline)
    assert without_check.findings == ()

    with_check = scan_integrity(baseline, check_permissions=True)
    permission_findings = with_check.findings_of_kind(PERMISSION_CHANGED)
    assert len(permission_findings) == 1
    finding = permission_findings[0]
    assert finding.expected_permissions == 0o644
    assert finding.observed_permissions == 0o600
    assert with_check.findings_of_kind(MODIFIED) == ()

    outcome = box.cycle(baseline=baseline, check_permissions=True)
    assert outcome.success is True
    assert outcome.report["recovery_result"]["status"] == "restored"
    assert _mode(box.path("agent_policy.json")) == 0o644
    assert scan_integrity(baseline, check_permissions=True).alarm is False


# TEST 16 -------------------------------------------------------------------
def test_16_full_cycle_is_measured_and_leaves_a_consistent_state(tmp_path):
    box = Sandbox(tmp_path)
    box.write("tools.json", '{"tool": "status"}\n')
    baseline = box.baseline(("agent_policy.json", "tools.json"))
    box.write("agent_policy.json", POLICY_ESCALATED)

    outcome = box.cycle(baseline=baseline, incident_id="INC-016")
    assert outcome.success is True
    assert outcome.report["incident_id"] == "INC-016"
    for phase in ("baseline_ms", "detection_ms", "quarantine_ms", "restore_ms", "verification_ms"):
        assert phase in outcome.timings_ms
        assert outcome.timings_ms[phase] >= 0.0
    assert set(outcome.phase_peak_bytes) == {
        "baseline",
        "detection",
        "quarantine",
        "restore",
        "verification",
    }
    assert outcome.peak_memory_bytes >= 0
    assert outcome.evidence_bytes == len(POLICY_ESCALATED.encode("utf-8"))

    vault = box.vault()
    assert vault.verify_chain() is True
    assert all(clean_copy_status(baseline).values())
    assert list(box.scope.glob(".immune-restore-*")) == []
    assert scan_integrity(baseline, check_permissions=True).alarm is False
    assert json.loads(json.dumps(outcome.to_dict()))["success"] is True
