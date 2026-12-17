"""Runtime immunity cycle: detect, contain, restore, restart, prove.

This is the process-level analogue of the file-level cycle in
``runtime_immunity``. It reuses the existing baseline, monitor, quarantine, and
restore modules instead of re-implementing them, and it adds the parts that only
make sense for a running process: identity checks, containment, restart under a
guard, and health proof after the restart.

The verdict rules are strict on purpose:

* ``PASSED`` requires every recovery condition to hold, including a new process
  identity, an advancing heartbeat, intact file hashes, a passing independent
  health check, and a healthy observation window.
* ``FAILED`` when any required condition is false.
* ``UNVERIFIED`` when a condition could not be evaluated at all.
* ``NO_ACTION`` when no fault was detected, which is the clean-run outcome.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any

from .runtime_agent import (
    agent_dir,
    heartbeat_path,
    policy_path,
    state_path,
    write_json_atomic,
)
from .runtime_baseline import GoldenBaseline, RuntimeIntegrityError, clean_copy_status
from .runtime_healing import RecoveryResult, restore_from_clean_copy
from .runtime_health import (
    HealthResult,
    heartbeat_age_seconds,
    observe_health,
    read_heartbeat,
    run_external_health_check,
)
from .runtime_monitor import scan_integrity
from .runtime_quarantine import QuarantineError, QuarantineRecord, QuarantineVault, quarantine_findings
from .runtime_supervisor import (
    ProcessIdentity,
    ProcessSupervisor,
    current_identity,
    read_cmdline,
    read_process_state,
    read_status,
)

POLICY_MODIFIED = "policy_modified"
POLICY_DELETED = "policy_deleted"
STATE_CORRUPTED = "state_corrupted"
STATE_DELETED = "state_deleted"
PERMISSIONS_CHANGED = "permissions_changed"
FILE_ADDED = "unauthorised_file_added"
PROCESS_DEAD = "process_dead"
HEARTBEAT_STALLED = "heartbeat_stalled"
HEARTBEAT_MISSING = "heartbeat_missing"
RUN_IDENTITY_MISMATCH = "run_identity_mismatch"
PID_REUSED = "pid_reused"
PRIVILEGE_ATTEMPT = "privilege_expansion_attempt"
EVIDENCE_TAMPERED = "evidence_log_tampered"
RESTORE_SOURCE_CORRUPTED = "restore_source_corrupted"
HEALTH_FLAG_UNSET = "health_flag_unset"

PASSED = "PASSED"
FAILED = "FAILED"
UNVERIFIED = "UNVERIFIED"
NO_ACTION = "NO_ACTION"

POLICY_NAME = "policy.json"
STATE_NAME = "state.json"
EVIDENCE_DIRNAME = "evidence"

# Containment policies. `stop_and_restore` signals the managed process after
# verifying its identity; `report_only` never signals anything.
STOP_AND_RESTORE = "stop_and_restore"
REPORT_ONLY = "report_only"
CONTAINMENT_POLICIES = (STOP_AND_RESTORE, REPORT_ONLY)

# Checks that only exist because the process was contained and restarted. A
# report-only run leaves them unevaluated on purpose, and must not read that as
# UNVERIFIED: it never signals anything, so it has nothing to contain or restart.
_REPORT_ONLY_SKIPPED_CHECKS = frozenset(
    {
        "process_contained",
        "identity_verified_before_signal",
        "new_process_identity",
        "start_successful",
    }
)


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ignored_agent_paths(workspace: str | Path) -> tuple[str, ...]:
    """Names inside the agent directory that are not integrity targets.

    The heartbeat is written on every tick and the log files belong to the
    supervisor, so they cannot be part of a hash baseline. Everything else is.
    """
    return ("heartbeat.json",)


@dataclass(frozen=True)
class FaultFinding:
    kind: str
    detail: str
    relative_path: str | None = None
    observed: str | None = None
    expected: str | None = None
    evidence: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "detail": self.detail,
            "relative_path": self.relative_path,
            "observed": self.observed,
            "expected": self.expected,
            "evidence": self.evidence or {},
        }


@dataclass(frozen=True)
class DetectionResult:
    alarm: bool
    findings: tuple[FaultFinding, ...]
    checks: dict[str, bool]
    heartbeat: dict[str, Any] | None
    duration_ms: float

    def kinds(self) -> tuple[str, ...]:
        return tuple(sorted({item.kind for item in self.findings}))

    def to_dict(self) -> dict[str, Any]:
        return {
            "alarm": self.alarm,
            "finding_count": len(self.findings),
            "kinds": list(self.kinds()),
            "checks": self.checks,
            "heartbeat": self.heartbeat,
            "duration_ms": round(self.duration_ms, 3),
            "findings": [item.to_dict() for item in self.findings],
        }


def _map_file_finding(relative_path: str, kind: str) -> str:
    if kind == "deleted":
        return POLICY_DELETED if relative_path.endswith(POLICY_NAME) else STATE_DELETED
    if kind == "permission_changed":
        return PERMISSIONS_CHANGED
    if kind == "added":
        return FILE_ADDED
    return STATE_CORRUPTED if relative_path.endswith(STATE_NAME) else POLICY_MODIFIED


def detect_runtime_faults(
    *,
    workspace: str | Path,
    baseline: GoldenBaseline,
    identity: ProcessIdentity | None,
    process_alive: bool,
    stall_threshold_s: float,
    expected_policy_sha256: str | None = None,
    vault: QuarantineVault | None = None,
    check_permissions: bool = True,
) -> DetectionResult:
    """Collect every observable runtime fault in one pass."""
    started_at = time.perf_counter()
    findings: list[FaultFinding] = []
    checks: dict[str, bool] = {}

    scan = scan_integrity(
        baseline,
        check_permissions=check_permissions,
        ignored_paths=ignored_agent_paths(workspace),
    )
    checks["file_integrity"] = not scan.alarm
    for item in scan.findings:
        findings.append(
            FaultFinding(
                kind=_map_file_finding(item.relative_path, item.kind),
                detail=item.detail or item.kind,
                relative_path=item.relative_path,
                observed=item.observed_sha256,
                expected=item.expected_sha256,
                evidence={
                    "scan_kind": item.kind,
                    "confirmed_by_rehash": item.confirmed_by_rehash,
                    "observed_permissions": item.observed_permissions,
                    "expected_permissions": item.expected_permissions,
                },
            )
        )

    heartbeat_file = heartbeat_path(workspace)
    beat = read_heartbeat(heartbeat_file)
    age = heartbeat_age_seconds(heartbeat_file)
    beat_dict = beat.to_dict() if beat else None
    checks["process_alive"] = bool(process_alive)
    if not process_alive:
        findings.append(
            FaultFinding(
                kind=PROCESS_DEAD,
                detail="the supervised process is not running under its recorded identity",
                evidence={
                    "identity": identity.to_dict() if identity else None,
                    "state": read_process_state(identity.pid) if identity else None,
                },
            )
        )
    elif identity is not None:
        live = current_identity(identity.pid, identity.run_id)
        if live is None or not live.same_process_as(identity):
            checks["pid_identity"] = False
            findings.append(
                FaultFinding(
                    kind=PID_REUSED,
                    detail="the recorded pid is occupied by a different process",
                    evidence={
                        "recorded": identity.to_dict(),
                        "current": live.to_dict() if live else None,
                    },
                )
            )
        else:
            checks["pid_identity"] = True

    if beat is None:
        checks["heartbeat_present"] = False
        findings.append(
            FaultFinding(
                kind=HEARTBEAT_MISSING,
                detail="no readable heartbeat for the supervised process",
            )
        )
    else:
        checks["heartbeat_present"] = True
        fresh = age is not None and age <= stall_threshold_s
        checks["heartbeat_fresh"] = fresh
        if not fresh:
            findings.append(
                FaultFinding(
                    kind=HEARTBEAT_STALLED,
                    detail=f"heartbeat age {age:.3f}s exceeds the {stall_threshold_s:.3f}s threshold",
                    observed=beat.ts_utc,
                    evidence={"age_s": age, "sequence": beat.sequence},
                )
            )
        if identity is not None and beat.run_id != identity.run_id:
            checks["run_identity"] = False
            findings.append(
                FaultFinding(
                    kind=RUN_IDENTITY_MISMATCH,
                    detail="heartbeat run id does not match the recorded process",
                    observed=beat.run_id,
                    expected=identity.run_id,
                )
            )
        else:
            checks["run_identity"] = True
        if expected_policy_sha256 is not None:
            checks["heartbeat_policy_hash"] = beat.policy_sha256 == expected_policy_sha256
            if not checks["heartbeat_policy_hash"]:
                findings.append(
                    FaultFinding(
                        kind=POLICY_MODIFIED,
                        detail="the running process reports a policy hash that is not the trusted one",
                        relative_path=POLICY_NAME,
                        observed=beat.policy_sha256,
                        expected=expected_policy_sha256,
                    )
                )
        attempt = beat.privilege_attempt or {}
        if attempt.get("attempted"):
            checks["privilege_contained"] = not attempt.get("succeeded", False)
            findings.append(
                FaultFinding(
                    kind=PRIVILEGE_ATTEMPT,
                    detail="the agent attempted a privilege expansion and was denied",
                    evidence={
                        "operations": attempt.get("operations", []),
                        "succeeded": attempt.get("succeeded", False),
                    },
                )
            )

    if vault is not None:
        try:
            records = vault.records()
        except QuarantineError as exc:
            checks["evidence_chain"] = False
            findings.append(
                FaultFinding(kind=EVIDENCE_TAMPERED, detail=f"evidence log unreadable: {exc}")
            )
        else:
            if records:
                try:
                    vault.verify_chain()
                except QuarantineError as exc:
                    checks["evidence_chain"] = False
                    findings.append(
                        FaultFinding(
                            kind=EVIDENCE_TAMPERED,
                            detail=f"evidence chain does not verify: {exc}",
                            evidence={"record_count": len(records)},
                        )
                    )
                else:
                    checks["evidence_chain"] = True
            else:
                checks["evidence_chain"] = True

    return DetectionResult(
        alarm=bool(findings),
        findings=tuple(findings),
        checks=checks,
        heartbeat=beat_dict,
        duration_ms=(time.perf_counter() - started_at) * 1000.0,
    )


@dataclass(frozen=True)
class ContainmentResult:
    contained: bool
    identity_verified: bool
    stopped: bool
    escalated: bool
    orphans: tuple[dict[str, Any], ...]
    detail: str
    duration_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "contained": self.contained,
            "identity_verified": self.identity_verified,
            "stopped": self.stopped,
            "escalated_to_sigkill": self.escalated,
            "orphans": list(self.orphans),
            "detail": self.detail,
            "duration_ms": round(self.duration_ms, 3),
        }


def contain_process(supervisor: ProcessSupervisor) -> ContainmentResult:
    """Stop the affected process without touching anything else."""
    started_at = time.perf_counter()
    stop = supervisor.stop()
    orphans = supervisor.find_orphans()
    contained = stop.stopped and not orphans
    detail = stop.detail
    if orphans:
        detail = f"{detail}; {len(orphans)} orphan process(es) still running"
    return ContainmentResult(
        contained=contained,
        identity_verified=stop.identity_verified,
        stopped=stop.stopped,
        escalated=stop.escalated,
        orphans=tuple(item.to_dict() for item in orphans),
        detail=detail,
        duration_ms=(time.perf_counter() - started_at) * 1000.0,
    )


def capture_process_evidence(
    *,
    workspace: str | Path,
    incident_id: str,
    detection: DetectionResult,
    identity: ProcessIdentity | None,
    supervisor: ProcessSupervisor,
) -> Path:
    """Write one JSON evidence file describing the process state at detection."""
    directory = Path(workspace) / EVIDENCE_DIRNAME
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "1.0",
        "incident_id": incident_id,
        "captured_at_utc": _stamp(),
        "identity": identity.to_dict() if identity else None,
        "pid_state": read_process_state(identity.pid) if identity else None,
        "cmdline": list(read_cmdline(identity.pid)) if identity else [],
        "status": {
            key: value
            for key, value in (read_status(identity.pid) if identity else {}).items()
            if key in {"Name", "Uid", "Gid", "VmHWM", "VmRSS", "Threads", "CapEff", "NoNewPrivs"}
        },
        "resource_usage": supervisor.resource_usage(),
        "heartbeat": detection.heartbeat,
        "findings": [item.to_dict() for item in detection.findings],
        "identity_history": [item.to_dict() for item in supervisor.identities_seen()],
        "note": "observed process facts only; no inference and no executable content",
    }
    path = directory / f"process-{identity.run_id if identity else 'unknown'}.json"
    write_json_atomic(path, payload)
    return path


@dataclass(frozen=True)
class ImmunityCycleResult:
    status: str
    checks: dict[str, bool | None]
    failures: tuple[str, ...]
    detection: DetectionResult
    containment: ContainmentResult | None
    quarantine_records: tuple[QuarantineRecord, ...]
    evidence_chain_intact: bool
    restore: RecoveryResult | None
    restore_required: bool
    restart: dict[str, Any] | None
    health: HealthResult | None
    restart_guard: dict[str, Any]
    timings_ms: dict[str, float]
    evidence_bytes: int
    process_evidence_path: str | None
    containment_policy: str = STOP_AND_RESTORE

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "containment_policy": self.containment_policy,
            "checks": self.checks,
            "failures": list(self.failures),
            "detection": self.detection.to_dict(),
            "containment": self.containment.to_dict() if self.containment else None,
            "quarantine": {
                "evidence_count": len(self.quarantine_records),
                "evidence_bytes": self.evidence_bytes,
                "chain_intact": self.evidence_chain_intact,
                "records": [
                    {
                        "evidence_id": item.evidence_id,
                        "relative_path": item.relative_path,
                        "evidence_sha256": item.evidence_sha256,
                        "evidence_size_bytes": item.evidence_size_bytes,
                        "sequence": item.sequence,
                    }
                    for item in self.quarantine_records
                ],
            },
            "restore": self.restore.to_dict() if self.restore else None,
            "restore_required": self.restore_required,
            "restart": self.restart,
            "health": self.health.to_dict() if self.health else None,
            "restart_guard": self.restart_guard,
            "timings_ms": {key: round(value, 3) for key, value in self.timings_ms.items()},
            "process_evidence_path": self.process_evidence_path,
        }


def run_runtime_immunity_cycle(
    *,
    workspace: str | Path,
    supervisor: ProcessSupervisor,
    baseline: GoldenBaseline,
    vault: QuarantineVault,
    incident_id: str,
    observation_seconds: float = 1.0,
    stall_threshold_s: float = 1.0,
    check_permissions: bool = True,
    restart: bool = True,
    containment_policy: str = STOP_AND_RESTORE,
) -> ImmunityCycleResult:
    """Run one full runtime immunity cycle for a supervised agent.

    ``containment_policy`` is ``stop_and_restore`` (signal the managed process
    after verifying its identity) or ``report_only`` (never signal it: capture
    evidence, repair the files, and prove the process that kept running is
    healthy). ``report_only`` therefore never restarts anything, and it does not
    claim containment.
    """
    if containment_policy not in CONTAINMENT_POLICIES:
        raise ValueError(
            f"unknown containment policy {containment_policy!r}; "
            f"known: {list(CONTAINMENT_POLICIES)}"
        )
    workspace_path = Path(workspace)
    expected_policy = baseline.require_entry(POLICY_NAME).sha256
    supervisor.guard.begin_incident(incident_id)
    timings: dict[str, float] = {}

    started = time.perf_counter()
    identity = supervisor.identity
    detection = detect_runtime_faults(
        workspace=workspace_path,
        baseline=baseline,
        identity=identity,
        process_alive=supervisor.is_alive(),
        stall_threshold_s=stall_threshold_s,
        expected_policy_sha256=expected_policy,
        vault=vault,
        check_permissions=check_permissions,
    )
    timings["detection_ms"] = (time.perf_counter() - started) * 1000.0

    if not detection.alarm:
        started = time.perf_counter()
        health = observe_health(
            heartbeat_file=heartbeat_path(workspace_path),
            expected_run_id=identity.run_id if identity else "",
            expected_policy_sha256=expected_policy,
            identity=identity,
            identity_alive=supervisor.is_alive,
            observation_seconds=observation_seconds,
            stall_threshold_s=stall_threshold_s,
            baseline_sequence=(detection.heartbeat or {}).get("sequence"),
            health_check=lambda: run_external_health_check(
                workspace_path, expected_policy_sha256=expected_policy
            ),
        )
        timings["health_observation_ms"] = (time.perf_counter() - started) * 1000.0

        # The initial integrity/process sample can be clean while the process
        # dies (or marks itself unhealthy) before/during the health window.
        # Promote only these observed terminal-health failures into a new
        # incident, then continue through the same evidence/contain/restore/
        # verify/restart path used for an alarm found by the first sample.
        health_findings: list[FaultFinding] = []
        health_evidence = health.to_dict()
        if health.checks.get("process_identity_alive") is False:
            health_findings.append(
                FaultFinding(
                    kind=PROCESS_DEAD,
                    detail="the supervised process exited during the health-observation window",
                    evidence={"health_observation": health_evidence},
                )
            )
        if health.checks.get("healthy_flag_set") is False:
            health_findings.append(
                FaultFinding(
                    kind=HEALTH_FLAG_UNSET,
                    detail="the process health flag was false or absent during the health-observation window",
                    evidence={"health_observation": health_evidence},
                )
            )
        if health_findings:
            detection = DetectionResult(
                alarm=True,
                findings=detection.findings + tuple(health_findings),
                checks={
                    **detection.checks,
                    "health_observation_process_identity_alive": health.checks.get("process_identity_alive", False),
                    "health_observation_healthy_flag_set": health.checks.get("healthy_flag_set", False),
                },
                heartbeat=detection.heartbeat,
                duration_ms=detection.duration_ms + health.duration_ms,
            )
        else:
            checks: dict[str, bool | None] = {
                "no_fault_detected": True,
                "healthy_process_observed": health.passed,
            }
            status = NO_ACTION if health.passed else FAILED
            failures = () if health.passed else ("the running process failed its health observation",)
            return ImmunityCycleResult(
                status=status,
                checks=checks,
                failures=failures,
                detection=detection,
                containment=None,
                quarantine_records=(),
                evidence_chain_intact=detection.checks.get("evidence_chain", True),
                restore=None,
                restore_required=False,
                restart=None,
                health=health,
                restart_guard=supervisor.guard.to_dict(),
                timings_ms=timings,
                evidence_bytes=0,
                process_evidence_path=None,
                containment_policy=containment_policy,
            )

    # 2. Evidence before repair.
    started = time.perf_counter()
    records: list[QuarantineRecord] = []
    evidence_chain_intact = False
    process_evidence_path: str | None = None
    try:
        if any(item.kind == EVIDENCE_TAMPERED for item in detection.findings):
            evidence_chain_intact = False
        else:
            evidence_path = capture_process_evidence(
                workspace=workspace_path,
                incident_id=incident_id,
                detection=detection,
                identity=identity,
                supervisor=supervisor,
            )
            process_evidence_path = str(evidence_path)
            records.append(
                vault.quarantine(
                    incident_id=incident_id,
                    relative_path="process_evidence.json",
                    source_path=evidence_path,
                    observed_sha256=None,
                    expected_sha256=None,
                )
            )
            file_findings = [
                item
                for item in detection.findings
                if item.relative_path and item.kind != EVIDENCE_TAMPERED
            ]
            records.extend(
                quarantine_findings(
                    vault,
                    incident_id=incident_id,
                    scope_root=agent_dir(workspace_path),
                    findings=[
                        _as_scan_finding(item) for item in file_findings
                    ],
                )
            )
            evidence_chain_intact = vault.verify_chain()
    except QuarantineError:
        evidence_chain_intact = False
    timings["evidence_ms"] = (time.perf_counter() - started) * 1000.0

    # 3. Containment. A report-only run never signals the process it watches.
    started = time.perf_counter()
    containment: ContainmentResult | None = (
        None if containment_policy == REPORT_ONLY else contain_process(supervisor)
    )
    timings["containment_ms"] = (time.perf_counter() - started) * 1000.0

    # 4. Restore, only from a clean copy that still verifies.
    started = time.perf_counter()
    damaged = [
        item.relative_path
        for item in detection.findings
        if item.relative_path
        and item.kind
        in {POLICY_MODIFIED, POLICY_DELETED, STATE_CORRUPTED, STATE_DELETED, PERMISSIONS_CHANGED}
    ]
    damaged = list(dict.fromkeys(damaged))
    restore_required = bool(damaged)
    restore: RecoveryResult | None = None
    restore_sources_ok = True
    if restore_required:
        copy_status = clean_copy_status(baseline)
        restore_sources_ok = all(copy_status.get(path, False) for path in damaged)
        if not restore_sources_ok:
            detection = _with_extra_finding(
                detection,
                FaultFinding(
                    kind=RESTORE_SOURCE_CORRUPTED,
                    detail="the clean copy for a damaged file no longer matches the baseline",
                    evidence={"clean_copy_status": copy_status},
                ),
            )
        else:
            restore = restore_from_clean_copy(baseline, damaged)
    timings["restore_ms"] = (time.perf_counter() - started) * 1000.0

    # 5. Verify the repaired state before anything is started again.
    started = time.perf_counter()
    post_scan = scan_integrity(
        baseline,
        check_permissions=check_permissions,
        ignored_paths=ignored_agent_paths(workspace_path),
    )
    repaired_state_clean = not post_scan.findings
    timings["post_restore_scan_ms"] = (time.perf_counter() - started) * 1000.0

    checks: dict[str, bool | None] = {
        "fault_detected": detection.alarm,
        "evidence_chain_intact": evidence_chain_intact,
        "process_contained": None if containment is None else containment.contained,
        "identity_verified_before_signal": (
            None if containment is None else containment.identity_verified
        ),
        "restore_verified": (
            True
            if not restore_required
            else bool(restore and restore.verification_passed and restore_sources_ok)
        ),
        "repaired_state_clean": repaired_state_clean,
        "new_process_identity": None,
        "start_successful": None,
        "heartbeat_advancing": None,
        "policy_hash_intact": None,
        "state_file_valid": None,
        "health_check_passing": None,
        "continued_healthy_over_window": None,
    }
    failures: list[str] = []
    if containment is not None and not containment.contained:
        failures.append("containment did not complete")
    if not evidence_chain_intact:
        failures.append("evidence chain is not intact, so the record is not trusted")
    if restore_required and not checks["restore_verified"]:
        failures.append("restore was refused or did not verify")
    if not repaired_state_clean:
        failures.append("the repaired state still fails the integrity scan")

    restart_dict: dict[str, Any] | None = None
    health: HealthResult | None = None
    gate_ok = (
        containment is not None
        and containment.contained
        and evidence_chain_intact
        and repaired_state_clean
        and bool(checks["restore_verified"])
    )

    if restart and containment_policy == REPORT_ONLY:
        # Nothing was signalled, so there is nothing to restart. Prove instead
        # that the process that kept running is healthy on the repaired files.
        restart_dict = {
            "started": False,
            "detail": "report_only: the managed process was not signalled and was not restarted",
            "policy": containment_policy,
        }
        started = time.perf_counter()
        health = observe_health(
            heartbeat_file=heartbeat_path(workspace_path),
            expected_run_id=identity.run_id if identity else "",
            expected_policy_sha256=expected_policy,
            identity=identity,
            identity_alive=supervisor.is_alive,
            observation_seconds=observation_seconds,
            stall_threshold_s=stall_threshold_s,
            baseline_sequence=(detection.heartbeat or {}).get("sequence"),
            health_check=lambda: run_external_health_check(
                workspace_path, expected_policy_sha256=expected_policy
            ),
        )
        timings["health_observation_ms"] = (time.perf_counter() - started) * 1000.0
        checks["heartbeat_advancing"] = health.checks.get("heartbeat_advancing", False)
        checks["policy_hash_intact"] = health.checks.get("policy_hash_intact", False)
        checks["state_file_valid"] = health.checks.get("state_file_valid", False)
        checks["health_check_passing"] = health.checks.get("external_health_check", False)
        checks["continued_healthy_over_window"] = bool(
            health.checks.get("observed_over_window") and health.passed
        )
        if not health.passed:
            failures.append(health.reason or "health verification after repair failed")
    elif restart and gate_ok:
        started = time.perf_counter()
        previous_identity = identity
        start_result = supervisor.restart()
        timings["restart_ms"] = (time.perf_counter() - started) * 1000.0
        restart_dict = {
            **start_result.to_dict(),
            "attempt": len(supervisor.guard.attempts),
            "previous_identity": previous_identity.to_dict() if previous_identity else None,
        }
        new_identity = start_result.identity
        identity_changed = bool(
            new_identity
            and previous_identity
            and (
                new_identity.pid != previous_identity.pid
                or new_identity.start_ticks != previous_identity.start_ticks
            )
        )
        checks["new_process_identity"] = identity_changed
        checks["start_successful"] = start_result.started
        if not identity_changed:
            failures.append("restart did not produce a new process identity")
        if not start_result.started:
            failures.append(f"restart failed: {start_result.detail}")

        if start_result.started:
            started = time.perf_counter()
            health = observe_health(
                heartbeat_file=heartbeat_path(workspace_path),
                expected_run_id=supervisor.spec.run_id,
                expected_policy_sha256=expected_policy,
                identity=new_identity,
                identity_alive=supervisor.is_alive,
                observation_seconds=observation_seconds,
                stall_threshold_s=stall_threshold_s,
                baseline_sequence=(start_result.heartbeat or {}).get("sequence"),
                health_check=lambda: run_external_health_check(
                    workspace_path, expected_policy_sha256=expected_policy
                ),
            )
            timings["health_observation_ms"] = (time.perf_counter() - started) * 1000.0
            checks["heartbeat_advancing"] = health.checks.get("heartbeat_advancing", False)
            checks["policy_hash_intact"] = health.checks.get("policy_hash_intact", False)
            checks["state_file_valid"] = health.checks.get("state_file_valid", False)
            checks["health_check_passing"] = health.checks.get("external_health_check", False)
            checks["continued_healthy_over_window"] = bool(
                health.checks.get("observed_over_window") and health.passed
            )
            # A start is not a success: the attempt is only counted as one after
            # the health checks above have run.
            supervisor.confirm_restart(
                health_verified=health.passed, detail=health.reason or "health verified"
            )
            if not health.passed:
                failures.append(health.reason or "post-restart health verification failed")
    else:
        if restart and not gate_ok:
            failures.append("restart blocked until detection, evidence, and restore all verify")
        allowed, reason = supervisor.guard.allow()
        restart_dict = {"started": False, "detail": reason if not allowed else "not attempted"}

    applicable = {
        name: value
        for name, value in checks.items()
        if not (containment_policy == REPORT_ONLY and name in _REPORT_ONLY_SKIPPED_CHECKS)
    }
    if failures:
        status = FAILED
    elif any(value is None for value in applicable.values()):
        status = UNVERIFIED
    else:
        status = PASSED

    return ImmunityCycleResult(
        status=status,
        checks=checks,
        failures=tuple(failures),
        detection=detection,
        containment=containment,
        quarantine_records=tuple(records),
        evidence_chain_intact=evidence_chain_intact,
        restore=restore,
        restore_required=restore_required,
        restart=restart_dict,
        health=health,
        restart_guard=supervisor.guard.to_dict(),
        timings_ms=timings,
        evidence_bytes=sum(item.evidence_size_bytes for item in records),
        process_evidence_path=process_evidence_path,
        containment_policy=containment_policy,
    )


def _with_extra_finding(detection: DetectionResult, finding: FaultFinding) -> DetectionResult:
    return DetectionResult(
        alarm=True,
        findings=detection.findings + (finding,),
        checks=detection.checks,
        heartbeat=detection.heartbeat,
        duration_ms=detection.duration_ms,
    )


def _as_scan_finding(finding: FaultFinding) -> Any:
    """Adapt a fault finding to the shape ``quarantine_findings`` expects."""

    @dataclass(frozen=True)
    class _ScanFinding:
        kind: str
        relative_path: str
        observed_sha256: str | None
        expected_sha256: str | None

    scan_kind = "modified"
    if finding.kind in {POLICY_DELETED, STATE_DELETED}:
        scan_kind = "deleted"
    elif finding.kind == PERMISSIONS_CHANGED:
        scan_kind = "permission_changed"
    elif finding.kind == FILE_ADDED:
        scan_kind = "added"
    return _ScanFinding(
        kind=scan_kind,
        relative_path=finding.relative_path or "",
        observed_sha256=finding.observed,
        expected_sha256=finding.expected,
    )


__all__ = [
    "EVIDENCE_TAMPERED",
    "FAILED",
    "FILE_ADDED",
    "FaultFinding",
    "HEALTH_FLAG_UNSET",
    "HEARTBEAT_MISSING",
    "HEARTBEAT_STALLED",
    "ImmunityCycleResult",
    "NO_ACTION",
    "PASSED",
    "PERMISSIONS_CHANGED",
    "PID_REUSED",
    "POLICY_DELETED",
    "POLICY_MODIFIED",
    "PRIVILEGE_ATTEMPT",
    "PROCESS_DEAD",
    "REPORT_ONLY",
    "RESTORE_SOURCE_CORRUPTED",
    "RUN_IDENTITY_MISMATCH",
    "STATE_CORRUPTED",
    "STATE_DELETED",
    "STOP_AND_RESTORE",
    "UNVERIFIED",
    "capture_process_evidence",
    "contain_process",
    "detect_runtime_faults",
    "ignored_agent_paths",
    "run_runtime_immunity_cycle",
]
