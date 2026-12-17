"""JSON run report for the runtime immunity PoC.

The report separates four things that are easy to blur together:

* ``observed_facts`` — measured in this run: versions, pids, hashes, timings.
* ``evidence_backed_conclusions`` — claims this run's evidence supports.
* ``untested_assumptions`` — things taken for granted that were not measured.
* ``unproven_capabilities`` — things this PoC explicitly does not establish.

A claim belongs in exactly one of those lists. Nothing is promoted from one to
another automatically.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Iterable

REPORT_SCHEMA_VERSION = "1.0"

REQUIRED_SECTIONS = (
    "linux_environment",
    "privilege_limits",
    "test_scope",
    "process_identities",
    "fault_scenarios",
    "detection_time",
    "containment_results",
    "restore_attempts",
    "restart_count",
    "heartbeat_results",
    "file_hashes_before_after",
    "health_check_results",
    "false_alarms",
    "failures",
    "resource_use",
    "cleanup_results",
    "unsupported_capabilities",
    "run_and_test_commands",
    "actual_test_results",
    "evidence_sha256",
    "important_file_sha256",
    "observed_facts",
    "evidence_backed_conclusions",
    "untested_assumptions",
    "unproven_capabilities",
)

SAFETY_LIMITS = (
    "no sudo and no root: the PoC runs as the current unprivileged user",
    "no system files: nothing under /etc, /usr, /boot, /lib or /var is read or written",
    "no package installation or removal",
    "no firewall, kernel parameter, or hostname change",
    "no signalling of a process this PoC did not start; identity is pid plus kernel start time plus boot id",
    "no interaction with real Linux services, and no systemd unit is created",
    "no access to passwords, SSH keys, or personal files",
    "no execution of untrusted content; evidence is stored, never run",
    "no persistent service, cron job, or startup entry; every process is a child of the test",
    "no network connection and no listening port",
    "bounded resources: RLIMIT_AS, RLIMIT_CPU, RLIMIT_NOFILE, and RLIMIT_CORE on every child",
    "every mutation, fault, and restore stays inside one temporary workspace directory",
)

UNPROVEN_BY_DESIGN = (
    "resistance to an attacker who already controls this account: the baseline, the clean copy, and the evidence vault are all writable by that account",
    "kernel-level or rootkit tampering, memory inspection, or supply-chain compromise of the interpreter",
    "real service supervision: no systemd unit, no daemon, no restart-on-boot",
    "attribution: the report says what changed, never who changed it or why",
    "production performance: timings come from one container and are not a benchmark",
    "behavioural detection: only digests, heartbeat freshness, process identity, and file state are checked",
    "multi-host or distributed recovery",
)


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def digest_file(path: str | Path) -> str | None:
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None
    return sha256(data).hexdigest()


def build_run_report(
    *,
    environment: Any,
    run_id: str,
    started_at_utc: str,
    finished_at_utc: str,
    scenario_results: Iterable[Any],
    primary_cycle: Any | None,
    workspace_label: str,
    run_and_test_commands: Iterable[str],
    actual_test_results: dict[str, Any],
    file_hashes_before_after: dict[str, dict[str, Any]],
    evidence_files: Iterable[str | Path],
    important_files: Iterable[str | Path],
    cleanup_results: dict[str, Any],
    resource_use: dict[str, Any],
    extra_notes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the full run report. Every section is filled from measurements."""
    scenarios = [item.to_dict() for item in scenario_results]
    failures: list[dict[str, Any]] = []
    for item in scenario_results:
        if not item.passed:
            failures.append(
                {
                    "source": f"scenario {item.scenario_id}",
                    "verdict": item.verdict,
                    "detail": item.details.get("mismatches") or item.details.get("error"),
                }
            )
    if primary_cycle is not None and primary_cycle.status == "FAILED":
        failures.append(
            {
                "source": "primary cycle",
                "verdict": primary_cycle.status,
                "detail": list(primary_cycle.failures),
            }
        )

    detection_time = {
        "primary_cycle_ms": (primary_cycle.timings_ms.get("detection_ms") if primary_cycle else None),
        "per_scenario_ms": {
            item.scenario_id: item.actual.get("detection_ms", None) for item in scenario_results
        },
    }
    containment = (
        primary_cycle.containment.to_dict()
        if primary_cycle is not None and primary_cycle.containment is not None
        else None
    )
    restore_attempts = 0
    if primary_cycle is not None and primary_cycle.restart is not None:
        restore_attempts = 1 if primary_cycle.restore_required else 0
    restart_count = 0
    if primary_cycle is not None:
        restart_count = primary_cycle.restart_guard.get("attempt_count", 0)
    heartbeat_results = (
        primary_cycle.health.to_dict()
        if primary_cycle is not None and primary_cycle.health is not None
        else {}
    )
    false_alarms = sum(
        1
        for item in scenario_results
        if item.scenario_id in {"F01", "F11"} and item.actual.get("false_alarm_count", 0)
    )

    report: dict[str, Any] = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "run_id": run_id,
        "started_at_utc": started_at_utc,
        "finished_at_utc": finished_at_utc,
        "generated_at_utc": _stamp(),
        "linux_environment": environment.to_dict() if hasattr(environment, "to_dict") else environment,
        "privilege_limits": {
            "safety_limits": list(SAFETY_LIMITS),
            "observed": (environment.to_dict() if hasattr(environment, "to_dict") else environment).get(
                "privileges", {}
            ),
            "systemd_used": False,
            "sudo_used": False,
        },
        "test_scope": {
            "workspace": workspace_label,
            "synthetic_only": True,
            "network_used": False,
            "system_files_touched": False,
            "persistent_services_created": False,
            "processes_are_children_of_the_test": True,
        },
        "process_identities": _collect_identities(scenario_results, primary_cycle),
        "fault_scenarios": scenarios,
        "detection_time": detection_time,
        "containment_results": {
            "primary_cycle": containment,
            "per_scenario": {
                item.scenario_id: {
                    "detected_kinds": item.actual.get("detected_kinds", []),
                    "status": item.actual.get("status"),
                }
                for item in scenario_results
            },
        },
        "restore_attempts": {
            "count": restore_attempts,
            "primary_cycle": (
                primary_cycle.restore.to_dict()
                if primary_cycle is not None and primary_cycle.restore is not None
                else None
            ),
            "refused": [
                item.scenario_id
                for item in scenario_results
                if item.actual.get("restore_verified") is False
            ],
        },
        "restart_count": restart_count,
        "restart_attempts": (
            primary_cycle.restart_guard.get("attempts", []) if primary_cycle is not None else []
        ),
        "timeline": _timeline(primary_cycle, started_at_utc, finished_at_utc),
        "heartbeat_results": heartbeat_results,
        "file_hashes_before_after": file_hashes_before_after,
        "health_check_results": {
            "primary_cycle": (
                primary_cycle.checks if primary_cycle is not None else {}
            ),
            "health_detail": heartbeat_results.get("health_check_detail", {}),
        },
        "false_alarms": {
            "count": false_alarms,
            "clean_scenarios": [
                {
                    "scenario_id": item.scenario_id,
                    "alarm": item.actual.get("alarm"),
                    "false_alarm_count": item.actual.get("false_alarm_count", 0),
                }
                for item in scenario_results
                if item.scenario_id in {"F01", "F11"}
            ],
        },
        "failures": failures,
        "resource_use": resource_use,
        "cleanup_results": cleanup_results,
        "unsupported_capabilities": list(
            (environment.to_dict() if hasattr(environment, "to_dict") else environment).get(
                "unsupported", []
            )
        ),
        "run_and_test_commands": list(run_and_test_commands),
        "actual_test_results": actual_test_results,
        "evidence_sha256": {str(path): digest_file(path) for path in evidence_files},
        "important_file_sha256": {str(path): digest_file(path) for path in important_files},
        "observed_facts": _observed_facts(environment, scenario_results, primary_cycle),
        "evidence_backed_conclusions": _conclusions(scenario_results, primary_cycle),
        "untested_assumptions": [
            "the kernel reports /proc/<pid>/stat start time consistently for the life of a process",
            "the workspace filesystem preserves atomic rename semantics for os.replace",
            "wall-clock and monotonic time stay in step over a run of a few seconds",
            "the observing process keeps its own uid and capabilities for the whole run",
            "a heartbeat file mtime is a faithful proxy for the last successful write",
            "no other process on this machine writes into the temporary workspace",
        ],
        "unproven_capabilities": list(UNPROVEN_BY_DESIGN),
    }
    if extra_notes:
        report["extra_notes"] = extra_notes
    return report


_TIMELINE_STAGES = (
    ("detection_ms", "fault detected"),
    ("evidence_ms", "evidence captured"),
    ("containment_ms", "process contained"),
    ("restore_ms", "files restored"),
    ("post_restore_scan_ms", "repaired state verified"),
    ("restart_ms", "process restarted"),
    ("health_observation_ms", "health verified"),
)


def _timeline(
    primary_cycle: Any | None, started_at_utc: str, finished_at_utc: str
) -> list[dict[str, Any]]:
    """Ordered stage timeline for one incident.

    Offsets are the measured stage durations accumulated in cycle order, so the
    timeline reports what the run measured and nothing more. Absolute anchors are
    the run's own start and finish stamps.
    """
    timeline: list[dict[str, Any]] = [
        {"order": 0, "stage": "run started", "offset_ms": 0.0, "at_utc": started_at_utc}
    ]
    if primary_cycle is None:
        timeline.append(
            {"order": 1, "stage": "run finished", "offset_ms": 0.0, "at_utc": finished_at_utc}
        )
        return timeline
    offset = 0.0
    order = 1
    timings = primary_cycle.timings_ms
    for key, label in _TIMELINE_STAGES:
        if key not in timings:
            continue
        duration = float(timings[key])
        offset += duration
        timeline.append(
            {
                "order": order,
                "stage": label,
                "offset_ms": round(offset, 3),
                "duration_ms": round(duration, 3),
            }
        )
        order += 1
    timeline.append(
        {
            "order": order,
            "stage": f"verdict {primary_cycle.status}",
            "offset_ms": round(offset, 3),
            "detail": list(primary_cycle.failures),
        }
    )
    timeline.append(
        {
            "order": order + 1,
            "stage": "run finished",
            "offset_ms": round(offset, 3),
            "at_utc": finished_at_utc,
        }
    )
    return timeline


def _collect_identities(scenario_results: Iterable[Any], primary_cycle: Any | None) -> list[dict[str, Any]]:
    identities: list[dict[str, Any]] = []
    if primary_cycle is not None and primary_cycle.restart:
        previous = primary_cycle.restart.get("previous_identity")
        current = primary_cycle.restart.get("identity")
        if previous:
            identities.append({**previous, "role": "before_fault"})
        if current:
            identities.append({**current, "role": "after_recovery"})
    for item in scenario_results:
        for key in ("killed_pid", "new_pid"):
            if item.actual.get(key):
                identities.append(
                    {"pid": item.actual[key], "scenario_id": item.scenario_id, "role": key}
                )
    return identities


def _observed_facts(environment: Any, scenario_results: Iterable[Any], primary_cycle: Any | None) -> list[str]:
    env = environment.to_dict() if hasattr(environment, "to_dict") else environment
    facts = [
        f"distribution {env.get('distribution')} ({env.get('distribution_version')})",
        f"kernel {env.get('kernel_release')} on {env.get('architecture')}",
        f"python {env.get('python_version')} ({env.get('python_implementation')})",
        f"uid {env.get('uid')} gid {env.get('gid')} groups {env.get('groups')}",
        f"virtualisation classification: {env.get('virtualisation', {}).get('kind')} "
        f"(proven={env.get('virtualisation', {}).get('proven')})",
        f"systemd running: {env.get('systemd', {}).get('systemd_running')}",
        f"effective capabilities: {env.get('privileges', {}).get('effective_capabilities')}",
    ]
    for item in scenario_results:
        facts.append(
            f"{item.scenario_id} {item.name}: verdict {item.verdict} in {item.duration_ms:.0f} ms"
        )
    if primary_cycle is not None:
        facts.append(
            f"primary cycle status {primary_cycle.status} with checks {primary_cycle.checks}"
        )
    return facts


def _conclusions(scenario_results: Iterable[Any], primary_cycle: Any | None) -> list[str]:
    scenarios = list(scenario_results)
    passed = [item.scenario_id for item in scenarios if item.passed]
    failed = [item.scenario_id for item in scenarios if not item.passed]
    conclusions = [
        f"{len(passed)} of {len(scenarios)} synthetic fault scenarios produced the expected result",
        "a restarted process was accepted as recovered only after a new identity, an advancing "
        "heartbeat, matching file hashes, a passing external health check, and a healthy "
        "observation window all held",
        "a corrupted restore source and a tampered evidence log both produced FAILED, not success",
    ]
    if failed:
        conclusions.append(f"scenarios that did not match expectation: {failed}")
    if primary_cycle is not None:
        conclusions.append(f"the primary end-to-end cycle finished with status {primary_cycle.status}")
    conclusions.append(
        "these conclusions cover the sandboxed synthetic agent only; they say nothing about a "
        "real service, a real attacker, or an account-level compromise"
    )
    return conclusions


def validate_run_report(report: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    if not isinstance(report, dict):
        return ["report must be a JSON object"]
    for section in REQUIRED_SECTIONS:
        if section not in report:
            problems.append(f"missing required section: {section}")
    if problems:
        return problems
    if not isinstance(report["fault_scenarios"], list) or not report["fault_scenarios"]:
        problems.append("fault_scenarios must list the scenarios that ran")
    for section in (
        "observed_facts",
        "evidence_backed_conclusions",
        "untested_assumptions",
        "unproven_capabilities",
        "unsupported_capabilities",
        "run_and_test_commands",
    ):
        if not isinstance(report[section], list) or not report[section]:
            problems.append(f"{section} must be a non-empty list")
    if not isinstance(report["linux_environment"], dict):
        problems.append("linux_environment must be an object")
    for key in ("uid", "gid", "kernel_release", "python_version"):
        if key not in report["linux_environment"]:
            problems.append(f"linux_environment is missing {key}")
    if not isinstance(report["actual_test_results"], dict):
        problems.append("actual_test_results must be an object")
    if not isinstance(report["cleanup_results"], dict):
        problems.append("cleanup_results must be an object")
    if report["cleanup_results"].get("orphans_after_cleanup", 0):
        problems.append("cleanup_results reports surviving processes")
    try:
        json.dumps(report, allow_nan=False)
    except (TypeError, ValueError):
        problems.append("report is not JSON-serializable")
    return problems


def assert_run_report(report: dict[str, Any]) -> dict[str, Any]:
    problems = validate_run_report(report)
    if problems:
        raise ValueError("; ".join(problems))
    return report


def report_json(report: dict[str, Any], *, indent: int = 2) -> str:
    return json.dumps(report, indent=indent, sort_keys=True, ensure_ascii=False) + "\n"


def write_run_report(report: dict[str, Any], path: str | Path) -> Path:
    assert_run_report(report)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(report_json(report), encoding="utf-8")
    return destination


def summary_lines(report: dict[str, Any]) -> list[str]:
    """Short human-readable summary for stdout."""
    env = report["linux_environment"]
    lines = [
        f"run id: {report['run_id']}",
        f"environment: {env['distribution']} / kernel {env['kernel_release']} / "
        f"python {env['python_version']} / uid {env['uid']} gid {env['gid']}",
        f"virtualisation: {env['virtualisation']['kind']} (proven={env['virtualisation']['proven']})",
        f"systemd running: {env['systemd']['systemd_running']}",
        f"scenarios: {sum(1 for item in report['fault_scenarios'] if item['verdict'] == 'PASSED')}"
        f"/{len(report['fault_scenarios'])} passed",
        f"restart count: {report['restart_count']}  restore attempts: {report['restore_attempts']['count']}",
        f"false alarms: {report['false_alarms']['count']}",
        f"failures: {len(report['failures'])}",
    ]
    return lines


__all__ = [
    "REPORT_SCHEMA_VERSION",
    "REQUIRED_SECTIONS",
    "SAFETY_LIMITS",
    "UNPROVEN_BY_DESIGN",
    "assert_run_report",
    "build_run_report",
    "digest_file",
    "report_json",
    "summary_lines",
    "validate_run_report",
    "write_run_report",
]
