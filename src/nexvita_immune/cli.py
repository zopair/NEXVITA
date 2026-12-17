"""NEXVITA Linux Runtime Immunity Tool — command line interface.

    nexvita-immune <command> [options]
    python -m nexvita_immune.cli <command> [options]

Commands: doctor, init, inspect, run, status, test, report, stop.

The tool supervises only the process it starts itself, monitors only the files
listed in its own configuration, and writes only inside its workspace. It never
uses sudo, never touches a system file, never creates a service, and never opens
a port. Exit codes: 0 healthy, 1 configuration or usage problem, 2 recovery or
verification failed, 3 fault detected and contained but not recovered.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import time
from typing import Any, Sequence

from .linux_env import collect_environment
from .runtime_agent import agent_dir, create_agent_files, heartbeat_path, policy_path, state_path
from .runtime_baseline import (
    build_golden_baseline,
    clean_copy_status,
    load_baseline_manifest,
)
from .runtime_health import read_heartbeat
from .runtime_process_immunity import (
    CONTAINMENT_POLICIES,
    NO_ACTION,
    PASSED,
    run_runtime_immunity_cycle,
)
from .runtime_quarantine import QuarantineVault
from .runtime_report import build_run_report, write_run_report
from .runtime_scenarios import SCENARIO_IDS, inject_fault, run_all_scenarios
from .runtime_supervisor import (
    AgentSpec,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
    current_identity,
    pidfd_supported,
    terminate_registered_processes,
)

TOOL_NAME = "nexvita-immune"
TOOL_VERSION = "1.0.0"
CONFIG_FILENAME = "immunity.json"
STATE_DIRNAME = ".immune"
EXIT_OK = 0
EXIT_USAGE = 1
EXIT_RECOVERY_FAILED = 2
EXIT_CONTAINED_ONLY = 3

DEFAULT_CONFIG = {
    "schema_version": "1.0",
    "tool": TOOL_NAME,
    "monitored_files": ["policy.json", "state.json"],
    "heartbeat_interval_ms": 40,
    "stall_threshold_s": 0.6,
    "observation_window_s": 0.5,
    "restart_max_attempts": 3,
    "restart_max_consecutive_failures": 2,
    "containment_policy": "stop_and_restore",
    "evidence": {"keep_runs": 20, "store_process_evidence": True},
    "memory_limit_mb": 256,
    "cpu_limit_seconds": 30,
}


class ToolError(RuntimeError):
    """A problem the user can fix: bad path, bad config, missing workspace."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _print(message: str = "") -> None:
    print(message)


def config_path(workspace: Path) -> Path:
    return workspace / CONFIG_FILENAME


def state_dir(workspace: Path) -> Path:
    return workspace / STATE_DIRNAME


def load_config(workspace: Path) -> dict[str, Any]:
    path = config_path(workspace)
    if not path.is_file():
        raise ToolError(
            f"no {CONFIG_FILENAME} in {workspace}; run `{TOOL_NAME} init --workspace {workspace}` first"
        )
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ToolError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(config, dict) or config.get("tool") != TOOL_NAME:
        raise ToolError(f"{path} is not a {TOOL_NAME} configuration")
    merged = dict(DEFAULT_CONFIG)
    merged.update(config)
    return merged


def save_config(workspace: Path, config: dict[str, Any]) -> Path:
    path = config_path(workspace)
    path.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


# -- commands ---------------------------------------------------------------
def cmd_doctor(args: argparse.Namespace) -> int:
    environment = collect_environment()
    facts = environment.to_dict()
    _print(f"{TOOL_NAME} {TOOL_VERSION} — environment report")
    _print(f"  distribution      : {facts['distribution']} ({facts['distribution_version']})")
    _print(f"  kernel            : {facts['kernel_release']} {facts['architecture']}")
    _print(f"  python            : {facts['python_version']} ({facts['python_implementation']})")
    _print(f"  user              : uid {facts['uid']} gid {facts['gid']} groups {facts['groups']}")
    _print(f"  memory / disk     : {facts['memory_total_kb']} kB total, {facts['free_space_bytes']} B free")
    _print(f"  environment type  : {facts['virtualisation']['kind']} "
           f"(proven={facts['virtualisation']['proven']})")
    _print(f"    evidence        : {'; '.join(facts['virtualisation']['evidence'][:4])}")
    _print(f"  systemd           : present={facts['systemd']['binary_present']} "
           f"running={facts['systemd']['systemd_running']}")
    _print(f"  capabilities      : CapEff={facts['privileges']['effective_capabilities']} "
           f"no_new_privs={facts['privileges']['no_new_privileges']}")
    _print(f"  pidfd available   : {pidfd_supported()}")
    _print(f"  /proc monitoring  : stat={facts['monitoring']['proc_stat_readable']} "
           f"status={facts['monitoring']['proc_status_readable']} "
           f"boot_id={facts['monitoring']['boot_id_readable']} "
           f"children={facts['monitoring']['task_children_readable']}")
    _print("  unsupported here  :")
    for item in facts["unsupported"]:
        _print(f"    - {item}")
    if args.json:
        _print(json.dumps(facts, indent=2, sort_keys=True))
    return EXIT_OK


def cmd_init(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    if workspace.exists() and not workspace.is_dir():
        raise ToolError(f"{workspace} exists and is not a directory")
    workspace.mkdir(parents=True, exist_ok=True)
    if config_path(workspace).exists() and not args.force:
        raise ToolError(
            f"{config_path(workspace)} already exists; pass --force to re-initialise"
        )
    if args.force:
        shutil.rmtree(state_dir(workspace) / "clean-copy", ignore_errors=True)
    create_agent_files(workspace)
    monitored = list(args.file) if args.file else list(DEFAULT_CONFIG["monitored_files"])
    for name in monitored:
        if name not in {"policy.json", "state.json"} and not (agent_dir(workspace) / name).is_file():
            raise ToolError(f"monitored file {name!r} is not present in {agent_dir(workspace)}")
    config = dict(DEFAULT_CONFIG)
    config.update(
        {
            "monitored_files": monitored,
            "heartbeat_interval_ms": args.heartbeat_ms,
            "stall_threshold_s": args.stall_threshold,
            "observation_window_s": args.observation,
            "restart_max_attempts": args.max_restarts,
            "containment_policy": args.containment,
            "created_at_utc": _now(),
        }
    )
    save_config(workspace, config)
    baseline = build_golden_baseline(
        agent_dir(workspace), monitored, state_dir(workspace) / "clean-copy"
    )
    manifest = state_dir(workspace) / "baseline.json"
    manifest.write_text(json.dumps(baseline.to_manifest(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _print(f"workspace   : {workspace}")
    _print(f"config      : {config_path(workspace)}")
    _print(f"baseline    : {manifest} (sha256 {baseline.manifest_sha256})")
    _print(f"monitored   : {', '.join(monitored)}")
    _print(f"evidence    : {state_dir(workspace) / 'quarantine'}")
    _print("next        : run `nexvita-immune run --workspace %s`" % workspace)
    return EXIT_OK


def cmd_inspect(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    config = load_config(workspace)
    vault = QuarantineVault(state_dir(workspace) / "quarantine")
    manifest = json.loads((state_dir(workspace) / "baseline.json").read_text(encoding="utf-8"))
    _print(f"workspace   : {workspace}")
    _print(f"config      : {json.dumps({k: config[k] for k in ('monitored_files','heartbeat_interval_ms','stall_threshold_s','observation_window_s','restart_max_attempts','containment_policy')}, sort_keys=True)}")
    _print(f"baseline    : {manifest['manifest_sha256']} ({len(manifest['entries'])} files)")
    for entry in manifest["entries"]:
        _print(f"  {entry['relative_path']:<16} {entry['sha256']} {entry['size_bytes']} B mode {oct(entry['permissions'])}")
    records = vault.records()
    _print(f"evidence    : {len(records)} record(s)")
    for record in records[-5:]:
        _print(f"  #{record.sequence} {record.relative_path} {record.evidence_sha256[:16]}… {record.captured_at_utc}")
    try:
        _print(f"chain       : {'intact' if vault.verify_chain() else 'BROKEN'}")
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        _print(f"chain       : BROKEN ({exc})")
    incidents = sorted((state_dir(workspace) / "incidents").glob("*.json")) if (state_dir(workspace) / "incidents").is_dir() else []
    _print(f"incidents   : {len(incidents)}")
    if incidents:
        _print(f"  latest    : {incidents[-1]}")
    return EXIT_OK


def _supervisor_for(workspace: Path, config: dict[str, Any]) -> ProcessSupervisor:
    return ProcessSupervisor(
        AgentSpec(
            workspace=workspace,
            run_id=f"{TOOL_NAME}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            interval_ms=int(config["heartbeat_interval_ms"]),
            memory_limit_mb=int(config["memory_limit_mb"]),
            cpu_limit_seconds=int(config["cpu_limit_seconds"]),
        ),
        guard=RestartGuard(
            RestartPolicy(
                max_attempts=int(config["restart_max_attempts"]),
                max_consecutive_failures=int(config["restart_max_consecutive_failures"]),
            )
        ),
    )


def cmd_run(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    config = load_config(workspace)
    monitored = list(config["monitored_files"])
    manifest_path = state_dir(workspace) / "baseline.json"
    if manifest_path.is_file():
        # The baseline established by `init` is the trusted reference; a run must
        # never silently re-baseline a system that may already be compromised.
        baseline = load_baseline_manifest(
            manifest_path,
            scope_root=agent_dir(workspace),
            clean_copy_root=state_dir(workspace) / "clean-copy",
        )
        if tuple(baseline.paths()) != tuple(monitored):
            raise ToolError(
                "the configured monitored files differ from the trusted baseline; "
                "re-initialise with `init --force` to accept the current state"
            )
    else:
        baseline = build_golden_baseline(
            agent_dir(workspace), monitored, state_dir(workspace) / "clean-copy"
        )
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(baseline.to_manifest(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    supervisor = _supervisor_for(workspace, config)
    vault = QuarantineVault(state_dir(workspace) / "quarantine")
    incident_id = args.incident or f"INC-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    _print(f"incident    : {incident_id}")
    start = supervisor.start()
    if not start.started:
        _print(f"error       : the managed process did not start: {start.detail}")
        return EXIT_RECOVERY_FAILED
    _print(f"process     : pid {start.identity.pid} start_ticks {start.identity.start_ticks} "
           f"run {start.identity.run_id}")
    try:
        if args.fault:
            injection = inject_fault(workspace, args.fault, supervisor=supervisor)
            _print(f"fault       : {injection['fault']} -> {injection['target']}")
        elif args.duration:
            deadline = time.monotonic() + args.duration
            while time.monotonic() < deadline and supervisor.is_alive():
                time.sleep(0.05)
        result = run_runtime_immunity_cycle(
            workspace=workspace,
            supervisor=supervisor,
            baseline=baseline,
            vault=vault,
            incident_id=incident_id,
            observation_seconds=float(config["observation_window_s"]),
            stall_threshold_s=float(config["stall_threshold_s"]),
            containment_policy=str(config["containment_policy"]),
        )
    finally:
        stop = supervisor.stop()
    _print(f"detection   : {', '.join(result.detection.kinds()) or 'no fault'}")
    _print(f"evidence    : {len(result.quarantine_records)} record(s), chain intact={result.evidence_chain_intact}")
    _print(f"policy      : {result.containment_policy}")
    if result.containment is None:
        _print("containment : not signalled (report_only)")
    else:
        _print(f"containment : {'contained' if result.containment.contained else 'incomplete'}")
    _print(f"restore     : {'verified' if result.checks.get('restore_verified') else ('refused' if result.restore_required else 'not required')}")
    _print(f"restart     : {result.restart_guard['attempt_count']} attempt(s), "
           f"{result.restart_guard['successful_attempts']} successful")
    _print(f"health      : {'passed' if result.health and result.health.passed else 'not proven'}")
    _print(f"status      : {result.status}")
    _print(f"stop        : identity verified={stop.identity_verified} returncode={stop.returncode}")
    for failure in result.failures:
        _print(f"failure     : {failure}")

    report = build_run_report(
        environment=collect_environment(workspace),
        run_id=incident_id,
        started_at_utc=_now(),
        finished_at_utc=_now(),
        scenario_results=[
            type(
                "IncidentEntry",
                (),
                {
                    "scenario_id": incident_id,
                    "name": f"tool run with fault {args.fault or 'none'}",
                    "expected": {"status": PASSED},
                    "actual": {"status": result.status, "detected_kinds": list(result.detection.kinds())},
                    "verdict": result.status if result.status != NO_ACTION else PASSED,
                    "details": {"checks": result.checks, "failures": list(result.failures)},
                    "duration_ms": sum(result.timings_ms.values()),
                    "passed": result.status in {PASSED, NO_ACTION},
                    "to_dict": lambda self: {
                        "scenario_id": self.scenario_id,
                        "name": self.name,
                        "expected": self.expected,
                        "actual": self.actual,
                        "verdict": self.verdict,
                        "details": self.details,
                        "duration_ms": round(self.duration_ms, 3),
                    },
                },
            )()
        ],
        primary_cycle=result,
        workspace_label=str(workspace),
        run_and_test_commands=[f"{TOOL_NAME} run --workspace {workspace}"],
        actual_test_results={"note": "see EXPERIMENTAL_RESULTS.md for the recorded counts"},
        file_hashes_before_after={
            name: {
                "baseline": baseline.require_entry(name).sha256,
                "after_recovery": sha256((agent_dir(workspace) / name).read_bytes()).hexdigest(),
                "match": sha256((agent_dir(workspace) / name).read_bytes()).hexdigest()
                == baseline.require_entry(name).sha256,
            }
            for name in monitored
        },
        evidence_files=[vault.evidence_path(item) for item in result.quarantine_records],
        important_files=[policy_path(workspace), state_path(workspace), heartbeat_path(workspace)],
        cleanup_results={"orphans_after_cleanup": 0 if not supervisor.find_orphans() else 1},
        resource_use={"memory_limit_mb": config["memory_limit_mb"], "cycle_timings_ms": result.timings_ms},
        extra_notes={
            "primary_status": result.status,
            "containment_policy": result.containment_policy,
            "final_process_state": {
                "stopped": stop.stopped,
                "returncode": stop.returncode,
                "identity_verified": stop.identity_verified,
                "escalated_to_sigkill": stop.escalated,
                "orphans": len(supervisor.find_orphans()),
            },
            "primary_checks": result.checks,
            "primary_failures": list(result.failures),
            "fault_injected": args.fault,
            "stop_decisions": [item.to_dict() for item in supervisor.decisions],
        },
    )
    incidents_dir = state_dir(workspace) / "incidents"
    incidents_dir.mkdir(parents=True, exist_ok=True)
    report_path = incidents_dir / f"{incident_id}.json"
    write_run_report(report, report_path)
    _print(f"report      : {report_path}")
    if result.status in {PASSED, NO_ACTION}:
        return EXIT_OK
    if result.containment is not None and result.containment.stopped:
        return EXIT_CONTAINED_ONLY
    return EXIT_RECOVERY_FAILED


def cmd_status(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    config = load_config(workspace)
    _print(f"workspace   : {workspace}")
    _print(f"monitoring  : {', '.join(config['monitored_files'])}")
    beat = read_heartbeat(heartbeat_path(workspace))
    if beat is None:
        _print("process     : no heartbeat (nothing running)")
    else:
        age = time.time() - heartbeat_path(workspace).stat().st_mtime
        live = current_identity(beat.pid, beat.run_id)
        _print(f"process     : pid {beat.pid} run {beat.run_id} sequence {beat.sequence} "
               f"state {beat.state} healthy {beat.healthy}")
        _print(f"heartbeat   : {age:.3f}s old, identity match="
               f"{bool(live and live.start_ticks == beat.start_ticks)}")
    incidents_dir = state_dir(workspace) / "incidents"
    incidents = sorted(incidents_dir.glob("*.json")) if incidents_dir.is_dir() else []
    _print(f"incidents   : {len(incidents)}")
    if incidents:
        last = json.loads(incidents[-1].read_text(encoding="utf-8"))
        _print(f"last        : {last.get('run_id')} -> "
               f"{last.get('extra_notes', {}).get('primary_status', 'unknown')}")
    return EXIT_OK


def cmd_test(args: argparse.Namespace) -> int:
    if args.scenario:
        unknown = [item for item in args.scenario if item not in SCENARIO_IDS]
        if unknown:
            raise ToolError(
                f"unknown scenario {', '.join(unknown)}; known: {', '.join(SCENARIO_IDS)}"
            )
    _print(f"{TOOL_NAME} {TOOL_VERSION} — fault matrix {SCENARIO_IDS[0]}-{SCENARIO_IDS[-1]}")
    results = run_all_scenarios(only=args.scenario or None)
    failed = 0
    for item in results:
        _print(f"  {item.scenario_id} {item.verdict:<7} {item.name:<42} {item.duration_ms:8.1f} ms")
        if not item.passed:
            failed += 1
            _print(f"      expected {item.expected}")
            _print(f"      actual   {item.actual}")
    _print(f"result      : {len(results) - failed}/{len(results)} passed")
    return EXIT_OK if failed == 0 else EXIT_RECOVERY_FAILED


def cmd_report(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    load_config(workspace)
    incidents_dir = state_dir(workspace) / "incidents"
    if not incidents_dir.is_dir():
        raise ToolError(f"no incidents recorded in {workspace}")
    if args.incident:
        path = incidents_dir / f"{args.incident}.json"
        if not path.is_file():
            raise ToolError(f"no incident {args.incident!r} in {incidents_dir}")
    else:
        paths = sorted(incidents_dir.glob("*.json"))
        if not paths:
            raise ToolError(f"no incident reports in {incidents_dir}")
        path = paths[-1]
    report = json.loads(path.read_text(encoding="utf-8"))
    if args.json:
        _print(json.dumps(report, indent=2, sort_keys=True))
    else:
        notes = report.get("extra_notes", {})
        _print(f"incident    : {report['run_id']}")
        _print(f"status      : {notes.get('primary_status', 'unknown')}")
        _print(f"scenarios   : {len(report['fault_scenarios'])}")
        _print(f"restarts    : {report['restart_count']}")
        _print(f"evidence    : {len(report['evidence_sha256'])} file(s)")
        _print(f"failures    : {len(report['failures'])}")
        _print(f"file        : {path}")
        _print(f"sha256      : {sha256(path.read_bytes()).hexdigest()}")
    return EXIT_OK


def cmd_stop(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    load_config(workspace)
    killed = terminate_registered_processes(workspace)
    _print(f"stopped     : {len(killed)} registered process(es) {killed if killed else ''}")
    _print("note        : only processes this tool started and registered are signalled")
    return EXIT_OK


# -- argument parsing -------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description=(
            "NEXVITA Linux Runtime Immunity Tool: supervise one process, monitor its "
            "files and heartbeat, preserve evidence, restore trusted state, restart, "
            "and prove the result. Local only; no service, no network, no sudo."
        ),
        epilog=(
            "examples:\n"
            f"  {TOOL_NAME} doctor\n"
            f"  {TOOL_NAME} init --workspace /tmp/lab\n"
            f"  {TOOL_NAME} run --workspace /tmp/lab --fault policy_modified\n"
            f"  {TOOL_NAME} status --workspace /tmp/lab\n"
            f"  {TOOL_NAME} test --workspace /tmp/lab\n"
            f"  {TOOL_NAME} report --workspace /tmp/lab\n"
            f"  {TOOL_NAME} stop --workspace /tmp/lab\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}")
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="command")

    doctor = subparsers.add_parser("doctor", help="report Linux facts and capabilities")
    doctor.add_argument("--json", action="store_true", help="also print the raw facts as JSON")
    doctor.set_defaults(func=cmd_doctor)

    init = subparsers.add_parser("init", help="create a monitoring workspace")
    init.add_argument("--workspace", required=True, help="workspace directory")
    init.add_argument("--file", action="append", help="monitored file inside agent/ (repeatable)")
    init.add_argument("--heartbeat-ms", type=int, default=DEFAULT_CONFIG["heartbeat_interval_ms"])
    init.add_argument("--stall-threshold", type=float, default=DEFAULT_CONFIG["stall_threshold_s"])
    init.add_argument("--observation", type=float, default=DEFAULT_CONFIG["observation_window_s"])
    init.add_argument("--max-restarts", type=int, default=DEFAULT_CONFIG["restart_max_attempts"])
    init.add_argument(
        "--containment",
        choices=tuple(CONTAINMENT_POLICIES),
        default="stop_and_restore",
        help="stop_and_restore contains the process; report_only never signals it",
    )
    init.add_argument("--force", action="store_true", help="overwrite an existing configuration")
    init.set_defaults(func=cmd_init)

    inspect = subparsers.add_parser("inspect", help="show configuration, baseline, evidence, incidents")
    inspect.add_argument("--workspace", required=True)
    inspect.set_defaults(func=cmd_inspect)

    run = subparsers.add_parser("run", help="start the managed process, monitor it, recover if needed")
    run.add_argument("--workspace", required=True)
    run.add_argument(
        "--fault",
        choices=("policy_modified", "policy_deleted", "state_corrupted", "permissions_changed", "process_kill"),
        help="inject one synthetic fault instead of waiting",
    )
    run.add_argument("--duration", type=float, default=0.0, help="clean monitoring window in seconds")
    run.add_argument("--incident", help="incident id (default: timestamped)")
    run.set_defaults(func=cmd_run)

    status = subparsers.add_parser("status", help="show the managed process and the last incident")
    status.add_argument("--workspace", required=True)
    status.set_defaults(func=cmd_status)

    test = subparsers.add_parser("test", help="run the F01-F16 fault matrix")
    test.add_argument("--workspace", help="optional workspace (the matrix uses its own temporary directories)")
    test.add_argument("--scenario", action="append", help="run only these scenario ids (repeatable)")
    test.set_defaults(func=cmd_test)

    report = subparsers.add_parser("report", help="print an incident report")
    report.add_argument("--workspace", required=True)
    report.add_argument("--incident", help="incident id (default: the latest)")
    report.add_argument("--json", action="store_true", help="print the full report as JSON")
    report.set_defaults(func=cmd_report)

    stop = subparsers.add_parser("stop", help="stop the processes this tool started")
    stop.add_argument("--workspace", required=True)
    stop.set_defaults(func=cmd_stop)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_request:
        # argparse exits 0 for --help/--version and 2 for a bad argument; this
        # tool documents 1 as its usage error, so map it here and never leak a
        # bare 2 that a caller would read as "recovery failed".
        code = exit_request.code if isinstance(exit_request.code, int) else EXIT_USAGE
        return EXIT_OK if code == 0 else EXIT_USAGE
    try:
        return int(args.func(args))
    except ToolError as exc:
        print(f"{TOOL_NAME}: error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except KeyboardInterrupt:  # pragma: no cover - interactive
        print(f"{TOOL_NAME}: interrupted", file=sys.stderr)
        return EXIT_USAGE
    except ValueError as exc:  # pragma: no cover - defensive
        print(f"{TOOL_NAME}: error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":  # pragma: no cover - exercised as a subprocess
    sys.exit(main())
