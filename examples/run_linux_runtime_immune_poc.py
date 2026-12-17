"""End-to-end Linux runtime immunity PoC.

One run does this, in this order:

1. inspect the Linux environment and print the facts and their limits;
2. create a temporary workspace;
3. create the synthetic agent (policy, state, heartbeat protocol);
4. build the trusted baseline and its clean copy;
5. start the agent process;
6. verify the first heartbeat;
7. inject one synthetic fault (default: policy file modified);
8. detect it;
9. record evidence;
10. contain the process;
11. restore policy and state from the verified clean copy;
12. restart the process;
13. verify the new heartbeat;
14. verify file integrity;
15. verify the evidence log;
16. write the JSON run report and print the summary;
17. stop every test process and clean up.

It exits non-zero when recovery or verification did not pass. Nothing outside the
workspace directory is read or written, no privilege is requested, no service is
touched, and no network connection is opened.

    python examples/run_linux_runtime_immune_poc.py
    python examples/run_linux_runtime_immune_poc.py --fault process_kill --keep
    python examples/run_linux_runtime_immune_poc.py --skip-scenarios
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

from nexvita_immune.linux_env import collect_environment
from nexvita_immune.runtime_agent import (
    agent_dir,
    create_agent_files,
    digest_of_bytes,
    heartbeat_path,
    policy_path,
    state_path,
)
from nexvita_immune.runtime_baseline import build_golden_baseline
from nexvita_immune.runtime_health import wait_for_heartbeat
from nexvita_immune.runtime_process_immunity import (
    NO_ACTION,
    PASSED,
    run_runtime_immunity_cycle,
)
from nexvita_immune.runtime_quarantine import QuarantineVault
from nexvita_immune.runtime_report import (
    build_run_report,
    summary_lines,
    validate_run_report,
    write_run_report,
)
from nexvita_immune.runtime_scenarios import (
    FAULT_KINDS,
    SCENARIO_IDS,
    inject_fault,
    run_all_scenarios,
)
from nexvita_immune.runtime_supervisor import (
    AgentSpec,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
    count_marked_processes,
    terminate_marked_processes,
)

RUN_AND_TEST_COMMANDS = (
    "python -m pytest tests/test_linux_runtime_immunity.py -v",
    "python -m pytest",
    "python examples/run_linux_runtime_immune_poc.py",
    "python examples/run_linux_runtime_immune_poc.py --fault process_kill --keep",
    "python examples/run_linux_runtime_immune_poc.py --skip-scenarios",
)


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _digest(path: Path) -> str | None:
    try:
        return digest_of_bytes(path.read_bytes())
    except OSError:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fault",
        default="policy_modified",
        choices=list(FAULT_KINDS) + ["heartbeat_stall"],
        help="synthetic fault to inject (default: policy_modified)",
    )
    parser.add_argument("--workspace", type=Path, default=None, help="workspace directory")
    parser.add_argument("--keep", action="store_true", help="keep the workspace for inspection")
    parser.add_argument("--json-report", type=Path, default=None, help="where to write the JSON report")
    parser.add_argument("--skip-scenarios", action="store_true", help="skip the F01-F16 matrix")
    parser.add_argument("--observation-seconds", type=float, default=0.5)
    parser.add_argument(
        "--tests-new", type=int, default=None, help="new tests passed, recorded in the report"
    )
    parser.add_argument(
        "--tests-total", type=int, default=None, help="full suite tests passed, recorded in the report"
    )
    parser.add_argument(
        "--tests-failed", type=int, default=None, help="full suite failures, recorded in the report"
    )
    args = parser.parse_args(argv)

    started_at = _stamp()
    run_id = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"

    print("[1] inspecting the Linux environment")
    environment = collect_environment(tempfile.gettempdir())
    facts = environment.to_dict()
    print(f"    distribution : {facts['distribution']} ({facts['distribution_version']})")
    print(f"    kernel       : {facts['kernel_release']} {facts['architecture']}")
    print(f"    python       : {facts['python_version']} ({facts['python_implementation']})")
    print(f"    identity     : uid {facts['uid']} gid {facts['gid']} groups {facts['groups']}")
    print(f"    memory/disk  : {facts['memory_total_kb']} kB total, {facts['free_space_bytes']} B free")
    print(
        f"    environment  : {facts['virtualisation']['kind']} "
        f"(proven={facts['virtualisation']['proven']}) - {facts['virtualisation']['conclusion']}"
    )
    print(f"    systemd      : running={facts['systemd']['systemd_running']} ({facts['systemd']['detail']})")
    print(f"    capabilities : CapEff={facts['privileges']['effective_capabilities']} "
          f"no_new_privileges={facts['privileges']['no_new_privileges']}")
    print(f"    not available: {', '.join(facts['unsupported'])}")

    temporary_root: Path | None = None
    if args.workspace is None:
        temporary_root = Path(tempfile.mkdtemp(prefix="nexvita-runtime-immunity-"))
        workspace = temporary_root / "trial"
    else:
        workspace = args.workspace.resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    print(f"[2] workspace: {workspace}")

    supervisor = ProcessSupervisor(
        AgentSpec(
            workspace=workspace,
            run_id=f"{run_id}-main",
            interval_ms=40,
            memory_limit_mb=256,
            extra_args=("--stall-after", "3") if args.fault == "heartbeat_stall" else (),
        ),
        guard=RestartGuard(RestartPolicy(max_attempts=3)),
    )
    report_path = args.json_report or (workspace / "runtime-immunity-report.json")
    scenario_results: list = []
    cycle = None
    cleanup: dict = {}
    exit_code = 1
    try:
        print("[3] creating the synthetic agent files")
        digests = create_agent_files(workspace)
        print(f"    policy sha256={digests['policy_sha256']}")
        print(f"    state  sha256={digests['state_sha256']}")

        print("[4] building the trusted baseline")
        baseline = build_golden_baseline(
            agent_dir(workspace), ["policy.json", "state.json"], workspace / "clean-copy"
        )
        print(f"    manifest sha256={baseline.manifest_sha256}")
        expected_policy = baseline.require_entry("policy.json").sha256

        print("[5] starting the agent process")
        start = supervisor.start()
        if not start.started:
            raise RuntimeError(f"agent did not start: {start.detail}")
        print(f"    pid={start.identity.pid} start_ticks={start.identity.start_ticks} "
              f"run_id={start.identity.run_id}")

        print("[6] verifying the first heartbeat")
        first_beat = wait_for_heartbeat(
            heartbeat_path(workspace), run_id=start.identity.run_id, min_sequence=2
        )
        if first_beat is None:
            raise RuntimeError("no advancing heartbeat after start")
        print(f"    sequence={first_beat.sequence} healthy={first_beat.healthy} "
              f"policy_sha256={first_beat.policy_sha256}")

        print(f"[7] injecting the synthetic fault: {args.fault}")
        injection = inject_fault(workspace, args.fault, supervisor=supervisor) if args.fault in FAULT_KINDS else {
            "fault": args.fault,
            "target": "heartbeat writer",
        }
        print(f"    target: {injection['target']}")
        if args.fault == "heartbeat_stall":
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                age = time.time() - heartbeat_path(workspace).stat().st_mtime
                if age > 0.7:
                    break
                time.sleep(0.02)

        hashes_before = {
            "policy.json": _digest(policy_path(workspace)),
            "state.json": _digest(state_path(workspace)),
        }
        vault = QuarantineVault(workspace / "quarantine")
        print("[8-15] running detect, evidence, contain, restore, restart, verify")
        cycle = run_runtime_immunity_cycle(
            workspace=workspace,
            supervisor=supervisor,
            baseline=baseline,
            vault=vault,
            incident_id=f"INC-{run_id}",
            observation_seconds=args.observation_seconds,
            stall_threshold_s=0.6,
        )
        print(f"    [8]  detected: {list(cycle.detection.kinds()) or 'nothing'}")
        print(f"    [9]  evidence: {len(cycle.quarantine_records)} record(s), "
              f"{cycle.evidence_bytes} bytes, chain_intact={cycle.evidence_chain_intact}")
        if cycle.containment:
            print(f"    [10] contained: stopped={cycle.containment.stopped} "
                  f"identity_verified={cycle.containment.identity_verified} "
                  f"orphans={len(cycle.containment.orphans)}")
        if cycle.restore:
            print(f"    [11] restore: verified={cycle.restore.verification_passed} "
                  f"files={[item.relative_path for item in cycle.restore.restored]}")
        elif cycle.restore_required:
            print("    [11] restore: refused")
        else:
            print("    [11] restore: not required (no file damage)")
        if cycle.restart:
            print(f"    [12] restart: started={cycle.restart.get('started')} "
                  f"pid={(cycle.restart.get('identity') or {}).get('pid')}")
        if cycle.health:
            print(f"    [13] heartbeat: advancing={cycle.health.checks.get('heartbeat_advancing')} "
                  f"samples={len(cycle.health.samples)}")
        print(f"    [14] file integrity: repaired_state_clean={cycle.checks.get('repaired_state_clean')} "
              f"policy_hash_intact={cycle.checks.get('policy_hash_intact')}")
        print(f"    [15] evidence log: intact={cycle.evidence_chain_intact}")
        print(f"    status: {cycle.status}")
        for failure in cycle.failures:
            print(f"    failure: {failure}")

        if not args.skip_scenarios:
            print(f"[extra] running the fault matrix {SCENARIO_IDS[0]}-{SCENARIO_IDS[-1]}")
            scenario_results = list(run_all_scenarios(root=workspace / "scenarios"))

        hashes_after = {
            "policy.json": _digest(policy_path(workspace)),
            "state.json": _digest(state_path(workspace)),
        }
        file_hashes = {
            name: {
                "before_fault": hashes_before[name],
                "after_recovery": hashes_after[name],
                "baseline": baseline.require_entry(name).sha256,
                "match": hashes_after[name] == baseline.require_entry(name).sha256,
            }
            for name in ("policy.json", "state.json")
        }
        evidence_files = [vault.evidence_path(item) for item in cycle.quarantine_records]
        if cycle.process_evidence_path:
            evidence_files.append(Path(cycle.process_evidence_path))

        cleanup = {
            "stopped": supervisor.stop().to_dict(),
            "force_terminated": terminate_marked_processes(workspace),
            "orphans_after_cleanup": count_marked_processes(workspace),
        }
        scenario_orphans = sum(
            item.details.get("cleanup", {}).get("orphans_after_cleanup", 0)
            for item in scenario_results
        )
        cleanup["scenario_orphans_after_cleanup"] = scenario_orphans

        resource_use = {
            "memory_limit_mb": supervisor.spec.memory_limit_mb,
            "cpu_limit_seconds": supervisor.spec.cpu_limit_seconds,
            "open_file_limit": supervisor.spec.open_file_limit,
            "agent_resource_usage": supervisor.resource_usage(),
            "cycle_timings_ms": {key: round(value, 3) for key, value in cycle.timings_ms.items()},
            "scenario_total_ms": round(sum(item.duration_ms for item in scenario_results), 3),
        }

        fault_scenarios = scenario_results or [
            type(
                "PrimaryOnly",
                (),
                {
                    "scenario_id": "PRIMARY",
                    "name": f"primary cycle with {args.fault}",
                    "expected": {"status": PASSED},
                    "actual": {"status": cycle.status, "detected_kinds": list(cycle.detection.kinds())},
                    "verdict": cycle.status if cycle.status != NO_ACTION else PASSED,
                    "details": {},
                    "duration_ms": sum(cycle.timings_ms.values()),
                    "passed": cycle.status in {PASSED, NO_ACTION},
                    "to_dict": lambda self: {
                        "scenario_id": "PRIMARY",
                        "name": self.name,
                        "expected": self.expected,
                        "actual": self.actual,
                        "verdict": self.verdict,
                        "details": {},
                        "duration_ms": round(self.duration_ms, 3),
                    },
                },
            )()
        ]

        report = build_run_report(
            environment=environment,
            run_id=run_id,
            started_at_utc=started_at,
            finished_at_utc=_stamp(),
            scenario_results=fault_scenarios,
            primary_cycle=cycle,
            workspace_label=str(workspace),
            run_and_test_commands=RUN_AND_TEST_COMMANDS,
            actual_test_results={
                "commands": list(RUN_AND_TEST_COMMANDS[:2]),
                "new_tests_passed": args.tests_new,
                "full_suite_passed": args.tests_total,
                "full_suite_failed": args.tests_failed,
                "note": (
                    "counts are supplied from the pytest run that preceded this run; "
                    "None means the caller did not supply them"
                ),
            },
            file_hashes_before_after=file_hashes,
            evidence_files=evidence_files,
            important_files=[
                policy_path(workspace),
                state_path(workspace),
                heartbeat_path(workspace),
                workspace / "clean-copy" / "files" / "policy.json",
            ],
            cleanup_results=cleanup,
            resource_use=resource_use,
            extra_notes={
                "fault_injected": injection,
                "primary_status": cycle.status,
                "primary_checks": cycle.checks,
                "primary_failures": list(cycle.failures),
                "scenarios_run": len(scenario_results),
            },
        )
        print("[16] writing the JSON run report")
        write_run_report(report, report_path)
        problems = validate_run_report(report)
        print(f"    report: {report_path}")
        print(f"    report sha256: {sha256(report_path.read_bytes()).hexdigest()}")
        if problems:
            print(f"    report validation problems: {problems}")
        for line in summary_lines(report):
            print(f"    {line}")

        scenarios_ok = all(item.passed for item in scenario_results)
        exit_code = 0 if (
            cycle.status in {PASSED, NO_ACTION}
            and scenarios_ok
            and cleanup["orphans_after_cleanup"] == 0
            and scenario_orphans == 0
            and not problems
        ) else 1
    finally:
        if supervisor.identity is not None:
            supervisor.stop()
        terminate_marked_processes(workspace)
        if temporary_root is not None:
            if args.keep:
                print(f"[17] workspace kept at {workspace}")
            else:
                shutil.rmtree(temporary_root, ignore_errors=True)
        else:
            print(f"[17] workspace kept at {workspace}")

    print(f"[done] exit code {exit_code} ({'recovery verified' if exit_code == 0 else 'recovery or verification failed'})")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
