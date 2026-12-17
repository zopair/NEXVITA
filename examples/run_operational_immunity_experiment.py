"""NEXVITA Operational Immunity Experiment v1.

Reproduces the runtime immunity cycle with an independent test agent, then runs
the sixteen earlier fault scenarios plus the new regression cases, and a longer
clean run. Results are labelled:

* HISTORICAL - a result reported by an earlier PoC in this repository.
* REPRODUCED - an earlier scenario re-run here, with its own new numbers.
* NEW - something this experiment measures that was not measured before.
* NON_REPRODUCIBLE - something the earlier report claimed that this run cannot
  reproduce, with the reason.

Nothing from an earlier report is presented as if this run produced it.

    python examples/run_operational_immunity_experiment.py
    python examples/run_operational_immunity_experiment.py --clean-window 5 --keep
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from nexvita_immune.linux_env import collect_environment
from nexvita_immune.runtime_agent import agent_dir, create_agent_files, heartbeat_path
from nexvita_immune.runtime_baseline import build_golden_baseline, clean_copy_status
from nexvita_immune.runtime_health import observe_health, run_external_health_check
from nexvita_immune.runtime_process_immunity import (
    PASSED,
    detect_runtime_faults,
    run_runtime_immunity_cycle,
)
from nexvita_immune.runtime_quarantine import QuarantineVault
from nexvita_immune.runtime_scenarios import inject_fault, run_all_scenarios
from nexvita_immune.runtime_supervisor import (
    AgentSpec,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
    count_marked_processes,
    terminate_marked_processes,
)

HISTORICAL = {
    "source": "reports/LINUX_RUNTIME_IMMUNITY_POC.md (previous branch)",
    "scenarios_passed": 16,
    "tests_passed": 295,
    "primary_cycle_ms": 116.468,
    "note": "recorded by the previous PoC; this experiment does not claim these numbers",
}


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_run(workspace: Path, *, window_s: float, interval_ms: int) -> dict:
    """A clean run longer than the earlier one, with a stated window and sample count."""
    create_agent_files(workspace)
    baseline = build_golden_baseline(
        agent_dir(workspace), ["policy.json", "state.json"], workspace / "clean-copy"
    )
    expected = baseline.require_entry("policy.json").sha256
    supervisor = ProcessSupervisor(
        AgentSpec(workspace=workspace, run_id="clean-run", interval_ms=interval_ms),
        guard=RestartGuard(RestartPolicy(max_attempts=2)),
    )
    started = supervisor.start()
    if not started.started:  # pragma: no cover - defensive
        raise RuntimeError(f"clean run agent did not start: {started.detail}")
    try:
        health = observe_health(
            heartbeat_file=heartbeat_path(workspace),
            expected_run_id="clean-run",
            expected_policy_sha256=expected,
            identity=started.identity,
            identity_alive=supervisor.is_alive,
            observation_seconds=window_s,
            sample_interval_s=0.05,
            stall_threshold_s=1.0,
            health_check=lambda: run_external_health_check(
                workspace, expected_policy_sha256=expected
            ),
        )
        detection = detect_runtime_faults(
            workspace=workspace,
            baseline=baseline,
            identity=started.identity,
            process_alive=supervisor.is_alive(),
            stall_threshold_s=1.0,
            expected_policy_sha256=expected,
        )
        sequences = [sample.sequence for sample in health.samples if sample.sequence is not None]
        return {
            "label": "NEW",
            "window_s": window_s,
            "heartbeat_interval_ms": interval_ms,
            "sample_count": len(health.samples),
            "sequence_first": sequences[0] if sequences else None,
            "sequence_last": sequences[-1] if sequences else None,
            "sequence_span": (sequences[-1] - sequences[0]) if len(sequences) > 1 else 0,
            "health_passed": health.passed,
            "checks": health.checks,
            "false_alarm": detection.alarm,
            "clean_copy_verified": all(clean_copy_status(baseline).values()),
        }
    finally:
        supervisor.stop()
        terminate_marked_processes(workspace)


def repeated_faults(workspace: Path, *, faults: int) -> dict:
    """Several faults in a row, then one more after the restart limit is reached."""
    create_agent_files(workspace)
    baseline = build_golden_baseline(
        agent_dir(workspace), ["policy.json", "state.json"], workspace / "clean-copy"
    )
    vault = QuarantineVault(workspace / "quarantine")
    supervisor = ProcessSupervisor(
        AgentSpec(workspace=workspace, run_id="repeat", interval_ms=40),
        guard=RestartGuard(RestartPolicy(max_attempts=3, max_consecutive_failures=2)),
    )
    supervisor.start()
    statuses: list[str] = []
    attempts: list[int] = []
    blocked = None
    try:
        for index in range(faults):
            inject_fault(workspace, "policy_modified")
            result = run_runtime_immunity_cycle(
                workspace=workspace,
                supervisor=supervisor,
                baseline=baseline,
                vault=vault,
                incident_id=f"INC-REPEAT-{index + 1}",
                observation_seconds=0.3,
                stall_threshold_s=0.6,
            )
            statuses.append(result.status)
            attempts.append(result.restart_guard["attempt_count"])
        inject_fault(workspace, "policy_modified")
        blocked = run_runtime_immunity_cycle(
            workspace=workspace,
            supervisor=supervisor,
            baseline=baseline,
            vault=vault,
            incident_id="INC-REPEAT-BLOCKED",
            observation_seconds=0.3,
            stall_threshold_s=0.6,
        )
    finally:
        supervisor.stop()
        terminate_marked_processes(workspace)
    return {
        "label": "NEW",
        "statuses": statuses,
        "attempt_counts": attempts,
        "loop_blocked": bool(blocked and blocked.restart and blocked.restart.get("started") is False),
        "blocked_detail": None if blocked is None else blocked.restart.get("detail"),
        "blocked_status": None if blocked is None else blocked.status,
        "guard": supervisor.guard.to_dict(),
    }


def no_effect_on_other_processes(root: Path) -> dict:
    """A bystander process must be untouched by detection, containment and cleanup."""
    workspace = root / "bystander-scope"
    workspace.mkdir(parents=True, exist_ok=True)
    create_agent_files(workspace)
    baseline = build_golden_baseline(
        agent_dir(workspace), ["policy.json", "state.json"], workspace / "clean-copy"
    )
    bystander = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    supervisor = ProcessSupervisor(
        AgentSpec(workspace=workspace, run_id="bystander", interval_ms=40)
    )
    supervisor.start()
    try:
        inject_fault(workspace, "policy_modified")
        result = run_runtime_immunity_cycle(
            workspace=workspace,
            supervisor=supervisor,
            baseline=baseline,
            vault=QuarantineVault(workspace / "quarantine"),
            incident_id="INC-BYS",
            observation_seconds=0.3,
            stall_threshold_s=0.6,
        )
    finally:
        supervisor.stop()
        terminate_marked_processes(workspace)
    alive = bystander.poll() is None
    bystander.kill()
    bystander.wait(timeout=5)
    return {
        "label": "NEW",
        "cycle_status": result.status,
        "bystander_pid": bystander.pid,
        "bystander_alive_after_cycle": alive,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean-window", type=float, default=3.0, help="clean observation window in seconds")
    parser.add_argument("--heartbeat-ms", type=int, default=40)
    parser.add_argument("--repeat-faults", type=int, default=3)
    parser.add_argument("--workspace", type=Path, default=None)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args(argv)

    root = args.workspace.resolve() if args.workspace else Path(tempfile.mkdtemp(prefix="nexvita-experiment-"))
    root.mkdir(parents=True, exist_ok=True)
    started_at = _stamp()
    environment = collect_environment(root)
    print(f"NEXVITA Operational Immunity Experiment v1 - {started_at}")
    print(f"workspace: {root}")
    print(f"environment: {environment.distribution} / kernel {environment.kernel_release} / "
          f"python {environment.python_version} / uid {environment.uid}")

    results: dict[str, object] = {}
    exit_code = 0
    try:
        print("\n[1] HISTORICAL (not measured by this run)")
        print(f"    {HISTORICAL['source']}: {HISTORICAL['scenarios_passed']} scenarios, "
              f"{HISTORICAL['tests_passed']} tests, primary cycle {HISTORICAL['primary_cycle_ms']} ms")

        print("\n[2] REPRODUCED - the sixteen earlier fault scenarios, re-run now")
        matrix_started = time.perf_counter()
        scenario_results = run_all_scenarios(root=root / "scenarios")
        matrix_ms = (time.perf_counter() - matrix_started) * 1000.0
        for item in scenario_results:
            print(f"    {item.scenario_id} {item.verdict:<7} {item.name:<42} {item.duration_ms:8.1f} ms")
        passed = sum(1 for item in scenario_results if item.passed)
        print(f"    reproduced: {passed}/{len(scenario_results)} passed in {matrix_ms:.0f} ms")
        results["reproduced"] = {
            "label": "REPRODUCED",
            "scenarios": [item.to_dict() for item in scenario_results],
            "passed": passed,
            "total": len(scenario_results),
            "matrix_ms": round(matrix_ms, 3),
        }
        if passed != len(scenario_results):
            exit_code = 2

        print(f"\n[3] NEW - clean run, {args.clean_window:.1f} s window, {args.heartbeat_ms} ms heartbeat")
        clean = clean_run(root / "clean", window_s=args.clean_window, interval_ms=args.heartbeat_ms)
        print(f"    samples {clean['sample_count']}, sequence {clean['sequence_first']} -> "
              f"{clean['sequence_last']} (span {clean['sequence_span']}), "
              f"health passed={clean['health_passed']}, false alarm={clean['false_alarm']}")
        results["clean_run"] = clean
        if not clean["health_passed"] or clean["false_alarm"]:
            exit_code = 2

        print(f"\n[4] NEW - {args.repeat_faults} repeated faults, then the restart limit")
        repeated = repeated_faults(root / "repeat", faults=args.repeat_faults)
        print(f"    statuses {repeated['statuses']}, attempts {repeated['attempt_counts']}, "
              f"loop blocked={repeated['loop_blocked']} ({repeated['blocked_detail']})")
        results["repeated_faults"] = repeated
        if any(status != PASSED for status in repeated["statuses"]):
            exit_code = 2
        if not repeated["loop_blocked"]:
            exit_code = 2

        print("\n[5] NEW - no effect on a process the tool did not start")
        bystander = no_effect_on_other_processes(root)
        print(f"    bystander pid {bystander['bystander_pid']} alive after the cycle="
              f"{bystander['bystander_alive_after_cycle']}")
        results["bystander"] = bystander
        if not bystander["bystander_alive_after_cycle"]:
            exit_code = 2

        print("\n[6] NON-REPRODUCIBLE")
        non_reproducible = [
            {
                "item": "systemd unit supervision",
                "reason": f"systemd is not running here (running={environment.systemd['systemd_running']})",
            },
            {
                "item": "resistance to an attacker who controls the same account",
                "reason": "out of scope by construction: the baseline, clean copy and vault are writable by that account",
            },
            {
                "item": "production recovery timings",
                "reason": "single container, 1 CPU; earlier timings are not a benchmark and are not reproduced as such",
            },
        ]
        for item in non_reproducible:
            print(f"    - {item['item']}: {item['reason']}")
        results["non_reproducible"] = non_reproducible

        orphans = count_marked_processes(root)
        print(f"\n[7] cleanup: processes carrying this workspace = {orphans}")
        results["orphans_after_cleanup"] = orphans
        if orphans:
            exit_code = 2
    finally:
        terminate_marked_processes(root)

    summary = {
        "experiment": "NEXVITA Operational Immunity Experiment v1",
        "started_at_utc": started_at,
        "finished_at_utc": _stamp(),
        "environment": environment.to_dict(),
        "historical": HISTORICAL,
        "results": results,
        "exit_code": exit_code,
    }
    report_path = root / "operational-immunity-experiment.json"
    report_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"\nreport: {report_path}")
    print(f"report sha256: {sha256(report_path.read_bytes()).hexdigest()}")
    print(f"result: {'PASSED' if exit_code == 0 else 'FAILED'} (exit {exit_code})")
    if not args.keep and args.workspace is None:
        shutil.rmtree(root, ignore_errors=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
