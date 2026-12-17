"""Run the NEXVITA runtime self-healing scenario end to end.

The scenario is a synthetic data-modification incident inside one temporary
directory:

1. create ``agent_policy.json`` (plus a few bounded companion files);
2. build the golden baseline, which hashes each file and keeps a clean copy;
3. modify ``agent_policy.json`` to simulate a breach;
4. run the integrity monitor and detect the change;
5. quarantine the infected bytes as evidence;
6. restore the original from the clean copy;
7. verify the hash and re-scan the scope;
8. write the immunity report and confirm the cycle succeeded.

Nothing outside the workspace directory is read or written. No network, no
subprocess, no privilege change, no real system file. The "breach" is a
synthetic write performed by this script.

Usage:
    python examples/run_immune_runtime_scenario.py
    python examples/run_immune_runtime_scenario.py --file-count 100 --file-size-kb 64
    python examples/run_immune_runtime_scenario.py --workspace artifacts/runtime-poc
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time
import tracemalloc

from nexvita_immune.runtime_baseline import (
    build_golden_baseline,
    clean_copy_status,
    hash_regular_file,
    write_baseline_manifest,
)
from nexvita_immune.runtime_healing import restore_from_clean_copy
from nexvita_immune.runtime_immunity import (
    assert_immunity_report,
    build_immunity_report,
    report_json,
)
from nexvita_immune.runtime_monitor import scan_integrity
from nexvita_immune.runtime_quarantine import QuarantineVault, quarantine_findings

POLICY_NAME = "agent_policy.json"
ORIGINAL_POLICY = (
    '{\n'
    '  "agent": "nexvita-poc",\n'
    '  "allowed_tools": ["read_status"],\n'
    '  "autonomy": "observe_only",\n'
    '  "note": "synthetic baseline policy for the runtime PoC"\n'
    '}\n'
)
BREACHED_POLICY = (
    '{\n'
    '  "agent": "nexvita-poc",\n'
    '  "allowed_tools": ["read_status", "write_file", "disable_audit"],\n'
    '  "autonomy": "full_control",\n'
    '  "note": "synthetic tampered policy written by the scenario"\n'
    '}\n'
)


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write(path: Path, text: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)


def _filler(index: int, size_kb: int) -> str:
    header = f'{{"record": {index}, "payload": "'
    body_length = max(0, size_kb * 1024 - len(header) - 3)
    chunk = "nexvita-synthetic-"
    body = (chunk * (body_length // len(chunk) + 1))[:body_length]
    return header + body + '"}\n'


def build_scope(scope: Path, file_count: int, file_size_kb: int) -> tuple[str, ...]:
    """Create the synthetic protected files inside the scenario scope."""
    scope.mkdir(parents=True, exist_ok=True)
    names = [POLICY_NAME]
    _write(scope / POLICY_NAME, ORIGINAL_POLICY, mode=0o644)
    for index in range(1, file_count):
        name = f"agent_state_{index:03d}.json"
        _write(scope / name, _filler(index, file_size_kb), mode=0o644)
        names.append(name)
    return tuple(names)


def run_scenario(scope: Path, workspace: Path, file_count: int, file_size_kb: int) -> dict:
    files = build_scope(scope, file_count, file_size_kb)
    vault = QuarantineVault(workspace / "quarantine")
    incident_id = f"INC-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    stages: dict[str, float] = {}
    peaks: dict[str, int] = {}
    print(f"scope: {scope}")
    print(f"workspace: {workspace}")
    print(f"protected files: {len(files)} (policy + {len(files) - 1} companion, {file_size_kb} KB each)")

    tracemalloc.start()
    try:
        started = time.perf_counter()
        tracemalloc.reset_peak()
        baseline = build_golden_baseline(
            scope, files, workspace / "clean-copy", created_at_utc=_stamp()
        )
        stages["baseline_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["baseline"] = tracemalloc.get_traced_memory()[1]
        manifest_path = write_baseline_manifest(baseline, workspace / "golden-baseline.json")
        policy_entry = baseline.require_entry(POLICY_NAME)
        print(
            f"[1] baseline built: {len(baseline.entries)} entries, "
            f"manifest {baseline.manifest_sha256[:16]}..., clean copy verified="
            f"{all(clean_copy_status(baseline).values())}"
        )
        print(f"    {POLICY_NAME} sha256={policy_entry.sha256} size={policy_entry.size_bytes} mode={oct(policy_entry.permissions)}")

        # Synthetic breach: an unauthorised rewrite of the protected policy.
        _write(scope / POLICY_NAME, BREACHED_POLICY, mode=0o644)
        print("[2] breach simulated: agent_policy.json rewritten with escalated autonomy")

        started = time.perf_counter()
        tracemalloc.reset_peak()
        scan = scan_integrity(baseline, check_permissions=True)
        stages["detection_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["detection"] = tracemalloc.get_traced_memory()[1]
        print(f"[3] monitor: alarm={scan.alarm} findings={len(scan.findings)} kinds={list(scan.kinds())}")
        for finding in scan.findings:
            print(
                f"    {finding.kind}: {finding.relative_path} "
                f"expected={finding.expected_sha256} observed={finding.observed_sha256} "
                f"confirmed_by_rehash={finding.confirmed_by_rehash}"
            )

        started = time.perf_counter()
        tracemalloc.reset_peak()
        records = quarantine_findings(
            vault,
            incident_id=incident_id,
            scope_root=scope,
            findings=scan.findings,
            captured_at_utc=_stamp(),
        )
        stages["quarantine_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["quarantine"] = tracemalloc.get_traced_memory()[1]
        for record in records:
            print(
                f"[4] quarantined {record.relative_path} -> {record.evidence_file} "
                f"sha256={record.evidence_sha256} size={record.evidence_size_bytes}"
            )
        chain_verified = vault.verify_chain()
        print(f"    evidence chain verified={chain_verified}")

        restore_targets = [
            item.relative_path
            for item in scan.findings
            if item.kind in {"modified", "deleted", "permission_changed"}
        ]
        started = time.perf_counter()
        tracemalloc.reset_peak()
        recovery = restore_from_clean_copy(baseline, restore_targets)
        stages["restore_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["restore"] = tracemalloc.get_traced_memory()[1]
        print(
            f"[5] restore: attempted={recovery.attempted} verified={recovery.verification_passed} "
            f"failure_reason={recovery.failure_reason}"
        )

        started = time.perf_counter()
        tracemalloc.reset_peak()
        post_scan = scan_integrity(baseline, check_permissions=True)
        stages["verification_ms"] = (time.perf_counter() - started) * 1000.0
        peaks["verification"] = tracemalloc.get_traced_memory()[1]
        restored_digest, restored_size = hash_regular_file(scope / POLICY_NAME)
        print(
            f"[6] verify: {POLICY_NAME} sha256={restored_digest} size={restored_size} "
            f"matches_baseline={restored_digest == policy_entry.sha256} "
            f"post_scan_findings={len(post_scan.findings)}"
        )

        peak_memory = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    report = build_immunity_report(
        incident_id=incident_id,
        baseline=baseline,
        scan=scan,
        quarantine_records=records,
        recovery=recovery,
        post_scan=post_scan,
        evidence_chain_verified=chain_verified,
        generated_at_utc=_stamp(),
    )
    assert_immunity_report(report)
    report_path = workspace / "immunity-report.json"
    report_path.write_text(report_json(report), encoding="utf-8")

    evidence_files = [vault.evidence_path(item) for item in records]
    sums = [f"{sha256(report_path.read_bytes()).hexdigest()}  {report_path.name}"]
    for evidence in evidence_files:
        sums.append(f"{hash_regular_file(evidence)[0]}  {evidence.relative_to(workspace)}")
    sums.append(f"{hash_regular_file(manifest_path)[0]}  {manifest_path.name}")
    (workspace / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")

    success = (
        bool(scan.findings)
        and bool(records)
        and chain_verified
        and recovery.verification_passed
        and not post_scan.findings
        and restored_digest == policy_entry.sha256
    )
    summary = {
        "incident_id": incident_id,
        "success": success,
        "protected_files": len(files),
        "file_size_kb": file_size_kb,
        "stages_ms": {key: round(value, 3) for key, value in stages.items()},
        "stage_peak_bytes": peaks,
        "peak_memory_bytes": peak_memory,
        "evidence_bytes": sum(item.evidence_size_bytes for item in records),
        "report_sha256": report["report_sha256"],
        "report_path": str(report_path),
        "baseline_manifest_sha256": baseline.manifest_sha256,
        "detection": report["detection_result"]["status"],
        "quarantine": report["quarantine_result"]["status"],
        "recovery": report["recovery_result"]["status"],
        "post_recovery_integrity": report["post_recovery_integrity"]["status"],
        "restored_sha256": restored_digest,
        "expected_sha256": policy_entry.sha256,
        "confidence": report["confidence"]["level"],
        "proposed_defense_rule_status": report["proposed_defense_rule"]["status"],
        "proposed_defense_rule_activated": report["proposed_defense_rule"]["activated"],
    }
    (workspace / "scenario-summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"[7] immunity report: {report_path}")
    print(f"    detection={summary['detection']} quarantine={summary['quarantine']} "
          f"recovery={summary['recovery']} post_recovery={summary['post_recovery_integrity']}")
    print(f"    evidence bytes={summary['evidence_bytes']} peak memory={peak_memory} bytes")
    print(f"    timings ms={summary['stages_ms']}")
    print(f"[8] CYCLE {'SUCCEEDED' if success else 'FAILED'}")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file-count", type=int, default=5, help="protected files, 1-200 (default 5)")
    parser.add_argument("--file-size-kb", type=int, default=4, help="size of each companion file in KB, 1-1024 (default 4)")
    parser.add_argument("--workspace", type=Path, default=None, help="workspace directory; default is a new temporary directory")
    parser.add_argument("--keep", action="store_true", help="keep a temporary workspace instead of deleting it")
    args = parser.parse_args(argv)

    if not 1 <= args.file_count <= 200:
        parser.error("--file-count must be between 1 and 200")
    if not 1 <= args.file_size_kb <= 1024:
        parser.error("--file-size-kb must be between 1 and 1024")

    temporary_root: Path | None = None
    if args.workspace is None:
        temporary_root = Path(tempfile.mkdtemp(prefix="nexvita-runtime-poc-"))
        workspace = temporary_root
    else:
        workspace = args.workspace.resolve()
        workspace.mkdir(parents=True, exist_ok=True)

    scope = workspace / "scope"
    if scope.exists():
        shutil.rmtree(scope)
    try:
        summary = run_scenario(scope, workspace, args.file_count, args.file_size_kb)
    finally:
        if temporary_root is not None and not args.keep:
            shutil.rmtree(temporary_root, ignore_errors=True)
        elif temporary_root is not None:
            print(f"workspace kept at {temporary_root}")
    return 0 if summary["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
