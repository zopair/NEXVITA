"""Immunity report and the end-to-end detect/quarantine/restore cycle.

The report keeps two things apart on purpose:

* ``evidence`` holds only what was observed in the sandbox: paths, digests,
  sizes, permission bits, timestamps, and the stored evidence records.
* ``suspected_cause``, ``proposed_defense_rule``, and ``confidence`` hold
  inference. They are labelled as inference and are never presented as facts.

A proposed defence rule is never activated here. It is emitted with
``status: "proposed"`` and ``activated: false`` and stays inert until it passes
independent tests and review, which is the existing GDM admission path in
``nexvita_immune.memory`` and ``nexvita_immune.ledger``.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
import tracemalloc
from typing import Any, Iterable

from .provenance import ProvenanceError, canonical_json_bytes
from .runtime_baseline import (
    GoldenBaseline,
    RuntimeIntegrityError,
    build_golden_baseline,
)
from .runtime_healing import RecoveryResult, restore_from_clean_copy
from .runtime_monitor import ADDED, DELETED, MODIFIED, PERMISSION_CHANGED, IntegrityScan, scan_integrity
from .runtime_quarantine import QuarantineRecord, QuarantineVault, quarantine_findings

REPORT_SCHEMA_VERSION = "1.0"
CLEAN_COPY_DIRNAME = "clean-copy"
QUARANTINE_DIRNAME = "quarantine"

REQUIRED_REPORT_FIELDS = (
    "incident_id",
    "affected_files",
    "expected_hash",
    "observed_hash",
    "detection_result",
    "quarantine_result",
    "recovery_result",
    "post_recovery_integrity",
    "suspected_cause",
    "evidence",
    "proposed_defense_rule",
    "confidence",
    "limitations",
)

LIMITATIONS = (
    "Local sandbox experiment only: no host system files, no sudo or root, no network, "
    "no persistent service, and no process control.",
    "The golden baseline, its clean copy, and the quarantine vault live on the same "
    "account and filesystem as the protected files. An attacker who controls that "
    "account can rewrite the file, the baseline, and the clean copy together. "
    "Read-only mode and SHA-256 do not stop such an attacker, and this PoC does not "
    "claim otherwise.",
    "Detection is digest comparison against a locally stored reference. It is not "
    "behavioural detection, not machine learning, and not a malware scanner.",
    "Quarantine preserves bytes; it does not sandbox, decrypt, unpack, or analyse "
    "them, and the evidence log is hash-chained, not signed.",
    "Restore only covers files explicitly listed in the golden baseline. Changes "
    "outside that scope are neither detected nor repaired.",
    "Every incident in this PoC is a synthetic data modification produced inside the "
    "test sandbox. No real malware, real attack, or real system file is involved.",
    "Timings and memory figures come from a single Linux container run and are not a "
    "benchmark of any production system.",
)


class ImmunityReportError(ValueError):
    """Raised when an immunity report is structurally invalid."""


@dataclass(frozen=True)
class CycleOutcome:
    """Result of one detect/quarantine/restore/verify cycle."""

    report: dict[str, Any]
    success: bool
    timings_ms: dict[str, float]
    phase_peak_bytes: dict[str, int]
    peak_memory_bytes: int
    evidence_bytes: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "timings_ms": {key: round(value, 3) for key, value in self.timings_ms.items()},
            "phase_peak_bytes": dict(self.phase_peak_bytes),
            "peak_memory_bytes": self.peak_memory_bytes,
            "evidence_bytes": self.evidence_bytes,
            "report": self.report,
        }


def _stamp(moment: str | None) -> str:
    return moment or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _confidence(scan: IntegrityScan, recovery: RecoveryResult, post_scan: IntegrityScan, chain_verified: bool) -> dict[str, Any]:
    checks = {
        "hash_mismatch_confirmed_by_rehash": all(
            item.confirmed_by_rehash for item in scan.findings
        )
        and scan.alarm,
        "evidence_chain_verified": chain_verified,
        "restore_verified_by_hash": recovery.verification_passed,
        "post_recovery_scan_clean": not post_scan.findings,
    }
    passed = sum(1 for value in checks.values() if value)
    score = round(passed / len(checks), 3)
    level = "high" if score == 1.0 else "medium" if score >= 0.5 else "low"
    return {
        "level": level,
        "score": score,
        "basis_type": "inference",
        "checks": checks,
        "rationale": (
            "Confidence covers detection, evidence capture, restore verification, and "
            "the post-recovery scan only. It is not confidence about who made the "
            "change or why."
        ),
    }


def build_immunity_report(
    *,
    incident_id: str,
    baseline: GoldenBaseline,
    scan: IntegrityScan,
    quarantine_records: Iterable[QuarantineRecord],
    recovery: RecoveryResult | None,
    post_scan: IntegrityScan,
    evidence_chain_verified: bool = False,
    generated_at_utc: str | None = None,
) -> dict[str, Any]:
    """Assemble a complete immunity report with evidence and inference separated."""
    records = tuple(quarantine_records)
    affected_files = [
        {
            "relative_path": item.relative_path,
            "change_type": item.kind,
            "expected_sha256": item.expected_sha256,
            "observed_sha256": item.observed_sha256,
            "expected_permissions": item.expected_permissions,
            "observed_permissions": item.observed_permissions,
            "confirmed_by_rehash": item.confirmed_by_rehash,
            "detail": item.detail,
        }
        for item in scan.findings
    ]
    expected_hash = {item.relative_path: item.expected_sha256 for item in scan.findings}
    observed_hash = {item.relative_path: item.observed_sha256 for item in scan.findings}

    if scan.findings:
        detection_status = "detected"
    else:
        detection_status = "clean"

    if not scan.findings:
        quarantine_status = "not_required"
    elif records and evidence_chain_verified:
        quarantine_status = "quarantined"
    else:
        quarantine_status = "failed"

    if recovery is None:
        recovery_status = "not_attempted"
    elif recovery.verification_passed:
        recovery_status = "restored"
    else:
        recovery_status = "failed"

    post_status = "verified" if not post_scan.findings else "failed"

    detection_result = {
        "status": detection_status,
        "finding_count": len(scan.findings),
        "change_types": list(scan.kinds()),
        "checked_paths": scan.checked_paths,
        "confirmation_passes": scan.confirmation_passes,
        "duration_ms": round(scan.duration_ms, 3),
        "baseline_manifest_sha256": scan.baseline_manifest_sha256,
        "findings": [item.to_dict() for item in scan.findings],
    }
    quarantine_result = {
        "status": quarantine_status,
        "evidence_count": len(records),
        "evidence_bytes": sum(item.evidence_size_bytes for item in records),
        "chain_verified": bool(evidence_chain_verified),
        "executed": False,
        "records": [
            {
                "evidence_id": item.evidence_id,
                "relative_path": item.relative_path,
                "evidence_sha256": item.evidence_sha256,
                "evidence_size_bytes": item.evidence_size_bytes,
                "evidence_file": item.evidence_file,
                "captured_at_utc": item.captured_at_utc,
                "sequence": item.sequence,
                "previous_record_sha256": item.previous_record_sha256,
            }
            for item in records
        ],
    }
    recovery_result = (
        {
            "status": recovery_status,
            "attempted": False,
            "verification_passed": False,
            "failure_reason": None,
            "duration_ms": 0.0,
            "restored": [],
        }
        if recovery is None
        else {
            "status": recovery_status,
            "attempted": recovery.attempted,
            "verification_passed": recovery.verification_passed,
            "failure_reason": recovery.failure_reason,
            "duration_ms": round(recovery.duration_ms, 3),
            "restored": [item.to_dict() for item in recovery.restored],
        }
    )
    post_recovery_integrity = {
        "status": post_status,
        "finding_count": len(post_scan.findings),
        "checked_paths": post_scan.checked_paths,
        "duration_ms": round(post_scan.duration_ms, 3),
        "findings": [item.to_dict() for item in post_scan.findings],
    }

    modified_paths = [item.relative_path for item in scan.findings_of_kind(MODIFIED)]
    added_paths = [item.relative_path for item in scan.findings_of_kind(ADDED)]
    deleted_paths = [item.relative_path for item in scan.findings_of_kind(DELETED)]
    permission_paths = [
        item.relative_path for item in scan.findings_of_kind(PERMISSION_CHANGED)
    ]

    suspected_cause = {
        "basis_type": "inference",
        "hypothesis": (
            "An actor with write access to the monitored directory replaced the "
            "contents of a protected file between two baseline reads. The observed "
            "bytes are consistent with a deliberate edit or an uncontrolled write, "
            "and a digest comparison cannot tell those two apart."
            if scan.findings
            else "No deviation was observed, so no cause is inferred."
        ),
        "basis": [
            f"digest mismatch on {path}" for path in modified_paths
        ]
        + [f"baseline file absent: {path}" for path in deleted_paths]
        + [f"unexpected file present: {path}" for path in added_paths]
        + [f"permission bits changed: {path}" for path in permission_paths],
        "alternative_explanations": [
            "an authorised but unrecorded update to the file",
            "accidental truncation or a partially written file",
            "a test or deployment step that rewrote the file outside the baseline",
        ],
        "not_established": [
            "who made the change",
            "when exactly the change happened",
            "whether any code was executed",
        ],
    }

    evidence = {
        "source": "local sandbox filesystem scan",
        "collection": "read-only hashing inside the declared scope",
        "scope_root_label": str(baseline.scope_root),
        "baseline_manifest_sha256": baseline.manifest_sha256,
        "baseline_created_at_utc": baseline.created_at_utc,
        "baseline_entries": [item.to_dict() for item in baseline.entries],
        "facts": [
            {
                "relative_path": item.relative_path,
                "change_type": item.kind,
                "expected_sha256": item.expected_sha256,
                "observed_sha256": item.observed_sha256,
                "expected_permissions": item.expected_permissions,
                "observed_permissions": item.observed_permissions,
                "confirmed_by_rehash": item.confirmed_by_rehash,
                "detail": item.detail,
            }
            for item in scan.findings
        ],
        "quarantine_records": [
            {
                "evidence_id": item.evidence_id,
                "evidence_sha256": item.evidence_sha256,
                "evidence_size_bytes": item.evidence_size_bytes,
                "captured_at_utc": item.captured_at_utc,
            }
            for item in records
        ],
        "evidence_chain_verified": bool(evidence_chain_verified),
        "note": (
            "Facts only. No inference, attribution, or intent is recorded in this field."
        ),
    }

    proposed_defense_rule = {
        "rule_id": f"proposed-integrity-{incident_id}",
        "status": "proposed",
        "activated": False,
        "requires_independent_review": True,
        "description": (
            "Re-hash every baseline-protected file on a bounded schedule and treat a "
            "confirmed digest mismatch as an integrity incident that triggers evidence "
            "capture and a verified restore from the clean copy."
        ),
        "inputs": ["golden baseline manifest", "current file digests", "permission bits"],
        "would_change": "detection scheduling only; no new write permission",
        "activation_path": (
            "admission through the existing evidence-gated GDM path "
            "(nexvita_immune.memory / nexvita_immune.ledger) after tests and review"
        ),
    }

    report: dict[str, Any] = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "generated_at_utc": _stamp(generated_at_utc),
        "incident_id": incident_id,
        "affected_files": affected_files,
        "expected_hash": expected_hash,
        "observed_hash": observed_hash,
        "detection_result": detection_result,
        "quarantine_result": quarantine_result,
        "recovery_result": recovery_result,
        "post_recovery_integrity": post_recovery_integrity,
        "suspected_cause": suspected_cause,
        "evidence": evidence,
        "proposed_defense_rule": proposed_defense_rule,
        "confidence": _confidence(
            scan,
            recovery
            if recovery is not None
            else RecoveryResult(False, (), "not attempted", False, 0.0),
            post_scan,
            evidence_chain_verified,
        ),
        "limitations": list(LIMITATIONS),
    }
    try:
        payload = {key: value for key, value in report.items()}
        report["report_sha256"] = sha256(canonical_json_bytes(payload)).hexdigest()
    except ProvenanceError as exc:  # pragma: no cover - defensive
        raise ImmunityReportError(str(exc)) from exc
    return report


def validate_immunity_report(report: dict[str, Any]) -> list[str]:
    """Return a list of problems; an empty list means the report is complete."""
    problems: list[str] = []
    if not isinstance(report, dict):
        return ["report must be a JSON object"]
    for field in REQUIRED_REPORT_FIELDS:
        if field not in report:
            problems.append(f"missing required field: {field}")
    if problems:
        return problems

    if not isinstance(report["incident_id"], str) or not report["incident_id"]:
        problems.append("incident_id must be a non-empty string")
    for field in ("affected_files", "limitations"):
        if not isinstance(report[field], list):
            problems.append(f"{field} must be a list")
    if isinstance(report["limitations"], list) and not report["limitations"]:
        problems.append("limitations must not be empty")
    for field in ("expected_hash", "observed_hash"):
        if not isinstance(report[field], dict):
            problems.append(f"{field} must be an object keyed by relative path")
    for field in (
        "detection_result",
        "quarantine_result",
        "recovery_result",
        "post_recovery_integrity",
        "suspected_cause",
        "evidence",
        "proposed_defense_rule",
        "confidence",
    ):
        if not isinstance(report[field], dict):
            problems.append(f"{field} must be an object")

    if isinstance(report["detection_result"], dict):
        status = report["detection_result"].get("status")
        if status not in {"detected", "clean"}:
            problems.append("detection_result.status must be detected or clean")
    if isinstance(report["quarantine_result"], dict):
        status = report["quarantine_result"].get("status")
        if status not in {"quarantined", "not_required", "failed"}:
            problems.append("quarantine_result.status is invalid")
        if report["quarantine_result"].get("executed") is not False:
            problems.append("quarantine_result.executed must be false")
    if isinstance(report["recovery_result"], dict):
        status = report["recovery_result"].get("status")
        if status not in {"restored", "not_attempted", "failed"}:
            problems.append("recovery_result.status is invalid")
    if isinstance(report["post_recovery_integrity"], dict):
        status = report["post_recovery_integrity"].get("status")
        if status not in {"verified", "failed"}:
            problems.append("post_recovery_integrity.status must be verified or failed")
    if isinstance(report["suspected_cause"], dict):
        if report["suspected_cause"].get("basis_type") != "inference":
            problems.append("suspected_cause must be labelled as inference")
    if isinstance(report["confidence"], dict):
        if report["confidence"].get("level") not in {"low", "medium", "high"}:
            problems.append("confidence.level must be low, medium or high")
        if report["confidence"].get("basis_type") != "inference":
            problems.append("confidence must be labelled as inference")
    if isinstance(report["proposed_defense_rule"], dict):
        rule = report["proposed_defense_rule"]
        if rule.get("status") != "proposed":
            problems.append("proposed_defense_rule.status must stay proposed")
        if rule.get("activated") is not False:
            problems.append("proposed_defense_rule must not be activated automatically")
    if isinstance(report["evidence"], dict):
        evidence = report["evidence"]
        for forbidden in ("hypothesis", "suspected_cause", "proposed_defense_rule"):
            if forbidden in evidence:
                problems.append(
                    f"evidence must not contain inference field {forbidden!r}"
                )
        if not isinstance(evidence.get("facts"), list):
            problems.append("evidence.facts must be a list")

    try:
        json.dumps(report, allow_nan=False)
    except (TypeError, ValueError):
        problems.append("report is not JSON-serializable")
    return problems


def assert_immunity_report(report: dict[str, Any]) -> dict[str, Any]:
    """Raise unless the report is complete and JSON-valid."""
    problems = validate_immunity_report(report)
    if problems:
        raise ImmunityReportError("; ".join(problems))
    return report


def run_integrity_cycle(
    scope_root: str | Path,
    protected_files: Iterable[str] | None,
    workspace_root: str | Path,
    *,
    check_permissions: bool = True,
    incident_id: str | None = None,
    generated_at_utc: str | None = None,
    baseline: GoldenBaseline | None = None,
) -> CycleOutcome:
    """Run baseline, detect, quarantine, restore, verify, and report once.

    Pass ``baseline`` to monitor an existing golden manifest instead of building
    a new one, which is how a real monitor runs: the reference predates the
    incident.
    """
    workspace = Path(workspace_root)
    workspace.mkdir(parents=True, exist_ok=True)
    vault = QuarantineVault(workspace / QUARANTINE_DIRNAME)
    incident = incident_id or f"INC-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"

    timings: dict[str, float] = {}
    peaks: dict[str, int] = {}
    tracemalloc.start()
    try:
        started = time.perf_counter()
        tracemalloc.reset_peak()
        if baseline is None:
            if not protected_files:
                raise RuntimeIntegrityError(
                    "a protected file list or a validated baseline is required"
                )
            baseline = build_golden_baseline(
                scope_root,
                list(protected_files),
                workspace / CLEAN_COPY_DIRNAME,
                created_at_utc=generated_at_utc,
            )
        else:
            baseline.verify_manifest()
        timings["baseline_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["baseline"] = tracemalloc.get_traced_memory()[1]

        started = time.perf_counter()
        tracemalloc.reset_peak()
        scan = scan_integrity(baseline, check_permissions=check_permissions)
        timings["detection_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["detection"] = tracemalloc.get_traced_memory()[1]

        records: tuple[QuarantineRecord, ...] = ()
        started = time.perf_counter()
        tracemalloc.reset_peak()
        if scan.findings:
            records = quarantine_findings(
                vault,
                incident_id=incident,
                scope_root=scope_root,
                findings=scan.findings,
                captured_at_utc=generated_at_utc,
            )
        timings["quarantine_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["quarantine"] = tracemalloc.get_traced_memory()[1]

        recovery: RecoveryResult | None = None
        restore_targets = list(
            dict.fromkeys(
                item.relative_path
                for item in scan.findings
                if item.kind in {MODIFIED, DELETED, PERMISSION_CHANGED}
            )
        )
        started = time.perf_counter()
        tracemalloc.reset_peak()
        if restore_targets:
            recovery = restore_from_clean_copy(baseline, restore_targets)
        timings["restore_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["restore"] = tracemalloc.get_traced_memory()[1]

        started = time.perf_counter()
        tracemalloc.reset_peak()
        post_scan = scan_integrity(baseline, check_permissions=check_permissions)
        timings["verification_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["verification"] = tracemalloc.get_traced_memory()[1]

        chain_verified = vault.verify_chain()
        peak_memory = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    report = build_immunity_report(
        incident_id=incident,
        baseline=baseline,
        scan=scan,
        quarantine_records=records,
        recovery=recovery,
        post_scan=post_scan,
        evidence_chain_verified=chain_verified,
        generated_at_utc=generated_at_utc,
    )
    assert_immunity_report(report)

    success = (
        (not scan.findings)
        or (
            bool(records)
            and chain_verified
            and recovery is not None
            and recovery.verification_passed
            and not post_scan.findings
        )
    )
    return CycleOutcome(
        report=report,
        success=success,
        timings_ms=timings,
        phase_peak_bytes=peaks,
        peak_memory_bytes=peak_memory,
        evidence_bytes=sum(item.evidence_size_bytes for item in records),
    )


def report_json(report: dict[str, Any], *, indent: int = 2) -> str:
    """Serialize a report deterministically."""
    return json.dumps(report, indent=indent, sort_keys=True, ensure_ascii=False) + "\n"


__all__ = [
    "CLEAN_COPY_DIRNAME",
    "CycleOutcome",
    "ImmunityReportError",
    "LIMITATIONS",
    "QUARANTINE_DIRNAME",
    "REPORT_SCHEMA_VERSION",
    "REQUIRED_REPORT_FIELDS",
    "assert_immunity_report",
    "build_immunity_report",
    "report_json",
    "run_integrity_cycle",
    "validate_immunity_report",
]
