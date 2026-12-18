"""NEXVITA Linux Host Operational Immunity Experiment v1.

Runs the H01-H20 scenarios as repeated, measured trials, writes one evidence
bundle per run, and verifies that bundle with the independent verifier.

    python experiments/linux-host/run_experiment.py --out results
    python experiments/linux-host/run_experiment.py --config experiments/linux-host/config.example.json --trials 5
    python experiments/linux-host/verify_results.py results/<run-id>

What it does, in order: classify the environment from raw evidence, create a
run directory that cannot overwrite an earlier run, run every scenario for its
configured number of trials, record raw events in a hash chain, write the bundle
documents, build the SHA-256 manifest, then run the independent verifier over the
finished bundle.

If the environment cannot be proven to be a real Linux host, the host experiment
is recorded as NOT EXECUTED with the missing proof listed, and the same scenarios
are reported as a container replication. They are never relabelled as host
results.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import time
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from nexvita_immune.host_evidence import (  # noqa: E402
    CONTAINER,
    HOST,
    classify_environment,
    unsupported_capabilities,
)
from nexvita_evidence_verify import BundleVerifier, build_manifest, canonical_json, digest_bytes  # noqa: E402

import host_scenarios as scenarios  # noqa: E402

TOOL_VERSION = "0.1.0"
EXPERIMENT_NAME = "NEXVITA Linux Host Operational Immunity Experiment v1"
BUNDLE_SCHEMA_VERSION = "1.0"


# -- configuration -----------------------------------------------------------
DEFAULT_CONFIG: dict[str, Any] = {
    "experiment": EXPERIMENT_NAME,
    "schema_version": BUNDLE_SCHEMA_VERSION,
    "trials_per_scenario": 30,
    "scenario_trials": {},
    "scenarios": list(scenarios.SCENARIO_IDS),
    "observation_seconds": 0.25,
    "stall_threshold_s": 0.5,
    "heartbeat_interval_ms": 40,
    "keep_workspaces": False,
    "verify_after_run": True,
}


def load_config(path: str | Path | None, overrides: dict[str, Any]) -> dict[str, Any]:
    config = dict(DEFAULT_CONFIG)
    if path:
        loaded = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise SystemExit(f"{path} must contain a JSON object")
        config.update(loaded)
    for key, value in overrides.items():
        if value is not None:
            config[key] = value
    unknown = [item for item in config["scenarios"] if item not in scenarios.SCENARIO_IDS]
    if unknown:
        raise SystemExit(f"unknown scenarios in configuration: {unknown}")
    return config


# -- statistics --------------------------------------------------------------
def wilson_interval(successes: int, total: int, z: float = 1.959963985) -> dict[str, float] | None:
    """Wilson score interval for a proportion. Returns None when total is 0."""
    if total <= 0:
        return None
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half = (z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))) / denominator
    return {
        "point": round(p, 6),
        "low": round(max(0.0, centre - half), 6),
        "high": round(min(1.0, centre + half), 6),
        "method": "Wilson score interval, 95%",
    }


def describe(values: Iterable[float | int | None]) -> dict[str, Any] | None:
    data = [float(value) for value in values if value is not None]
    if not data:
        return None
    data_sorted = sorted(data)
    mean = statistics.fmean(data)
    stdev = statistics.stdev(data) if len(data) > 1 else 0.0
    sem = stdev / math.sqrt(len(data)) if len(data) > 1 else 0.0
    return {
        "n": len(data),
        "mean": round(mean, 3),
        "median": round(statistics.median(data_sorted), 3),
        "min": round(min(data), 3),
        "max": round(max(data), 3),
        "stdev": round(stdev, 3),
        "mean_ci95_normal": [round(mean - 1.959963985 * sem, 3), round(mean + 1.959963985 * sem, 3)],
        "note": "mean is reported with its 95% normal-approximation interval; median and range are given because latency is not symmetric",
    }


# -- event chain -------------------------------------------------------------
class EventLog:
    """Append-only event log with a SHA-256 hash chain."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.previous = "0" * 64
        self.count = 0
        self.path.write_text("", encoding="utf-8")
        self.events: list[dict[str, Any]] = []

    def append(self, *, event: str, scenario_id: str, trial_id: str, incident_id: str | None, data: dict[str, Any]) -> None:
        self.count += 1
        payload = {
            "seq": self.count,
            "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            "event": event,
            "scenario_id": scenario_id,
            "trial_id": trial_id,
            "incident_id": incident_id,
            "data": data,
            "prev_hash": self.previous,
        }
        payload["hash"] = digest_bytes(canonical_json(payload).encode("utf-8"))
        self.previous = payload["hash"]
        self.events.append(payload)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, sort_keys=True) + "\n")


# -- run ---------------------------------------------------------------------
def git_commit() -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return completed.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):  # pragma: no cover
        return None


def _incidents_from_events(
    event_log: list[dict[str, Any]], trial_records: list[dict[str, Any]], environment: str
) -> list[dict[str, Any]]:
    """One incident record per incident id seen in the event chain."""
    by_trial = {item["trial_id"]: item for item in trial_records}
    grouped: dict[str, list[dict[str, Any]]] = {}
    for event in event_log:
        incident_id = event.get("incident_id")
        if incident_id:
            grouped.setdefault(incident_id, []).append(event)
    incidents: list[dict[str, Any]] = []
    for incident_id, events in grouped.items():
        stages = {event["event"]: event for event in events}
        verdict_event = stages.get("verdict", {})
        detect_event = stages.get("detect", {})
        health_event = stages.get("health", {})
        restart_event = stages.get("restart", {})
        trial = by_trial.get(events[0].get("trial_id"), {})
        incidents.append(
            {
                "incident_id": incident_id,
                "trial_id": events[0].get("trial_id"),
                "scenario_id": events[0].get("scenario_id"),
                "incident_status": verdict_event.get("data", {}).get("status"),
                "checks": verdict_event.get("data", {}).get("checks", trial.get("checks", {})),
                "failures": verdict_event.get("data", {}).get("failures", []),
                "detection": {
                    "alarm": detect_event.get("data", {}).get("alarm"),
                    "kinds": detect_event.get("data", {}).get("kinds", []),
                },
                "containment": stages.get("contain", {}).get("data"),
                "restore": stages.get("restore", {}).get("data"),
                "restart": {"started": (restart_event.get("data") or {}).get("started")},
                "health": {"checks": health_event.get("data", {}).get("checks", {}), "passed": health_event.get("data", {}).get("passed")},
                "timings_ms": verdict_event.get("data", {}).get("timings_ms", {"detection_ms": detect_event.get("data", {}).get("duration_ms")}),
                "trial_final_result": trial.get("final_result"),
                "environment": environment,
            }
        )
    return incidents


def _heartbeats_from_events(
    event_log: list[dict[str, Any]], trial_records: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    by_trial = {item["trial_id"]: item for item in trial_records}
    records: list[dict[str, Any]] = []
    for event in event_log:
        if event.get("event") != "health" or not event.get("incident_id"):
            continue
        trial = by_trial.get(event.get("trial_id"), {})
        evidence = trial.get("evidence") or {}
        records.append(
            {
                "trial_id": event.get("trial_id"),
                "scenario_id": event.get("scenario_id"),
                "incident_id": event.get("incident_id"),
                "samples": event.get("data", {}).get("samples", trial.get("heartbeat_samples", [])),
                "checks": event.get("data", {}).get("checks", {}),
                "heartbeat_identity": evidence.get("heartbeat_identity"),
                "expected_identity": evidence.get("identity") or evidence.get("before"),
            }
        )
    return records


def _recoveries_from_events(
    event_log: list[dict[str, Any]], trial_records: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    by_trial = {item["trial_id"]: item for item in trial_records}
    verdict_by_incident = {
        event.get("incident_id"): event.get("data", {})
        for event in event_log
        if event.get("event") == "verdict" and event.get("incident_id")
    }
    restart_by_incident = {
        event.get("incident_id"): event.get("data", {})
        for event in event_log
        if event.get("event") == "restart" and event.get("incident_id")
    }
    records: list[dict[str, Any]] = []
    for event in event_log:
        if event.get("event") != "health" or not event.get("incident_id"):
            continue
        trial = by_trial.get(event.get("trial_id"), {})
        data = event.get("data", {})
        incident_verdict = verdict_by_incident.get(event.get("incident_id"), {})
        incident_status = incident_verdict.get("status")
        health_verified = data.get("passed")
        records.append(
            {
                "trial_id": event.get("trial_id"),
                "incident_id": event.get("incident_id"),
                "scenario_id": event.get("scenario_id"),
                "restart_attempts": restart_by_incident.get(event.get("incident_id"), {}).get("attempts", []),
                "incident_status": incident_status,
                "trial_final_result": trial.get("final_result"),
                "health_verified": health_verified,
                "new_identity": data.get("new_identity"),
                "recovery_ms": incident_verdict.get("timings_ms", {}).get("restart_ms"),
                "verified": incident_status == scenarios.PASS and health_verified is True,
            }
        )
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", help="JSON configuration file (see config.example.json)")
    parser.add_argument("--out", default="results", help="directory that will receive the run bundle")
    parser.add_argument("--trials", type=int, help="override trials per scenario")
    parser.add_argument("--scenario", action="append", help="run only these scenario ids (repeatable)")
    parser.add_argument("--run-id", help="explicit run id (default: timestamp + short digest)")
    parser.add_argument("--keep-workspaces", action="store_true", help="keep per-trial workspaces (large)")
    parser.add_argument("--no-verify", action="store_true", help="skip the independent verifier")
    args = parser.parse_args(argv)

    config = load_config(
        args.config,
        {
            "trials_per_scenario": args.trials,
            "scenarios": args.scenario or None,
            "keep_workspaces": True if args.keep_workspaces else None,
        },
    )

    verdict, raw_environment = classify_environment(REPO_ROOT)
    capabilities = unsupported_capabilities(verdict, raw_environment)
    started_at = datetime.now(timezone.utc)
    run_id = args.run_id or f"{started_at.strftime('%Y%m%dT%H%M%SZ')}-{digest_bytes(str(started_at.timestamp()).encode())[:8]}"
    run_dir = Path(args.out) / run_id
    if run_dir.exists():
        raise SystemExit(f"{run_dir} already exists; a run never overwrites an earlier run")

    workspaces = run_dir / "workspaces"
    workspaces.mkdir(parents=True)
    events = EventLog(run_dir / "raw-events.jsonl")

    identities: list[dict[str, Any]] = []
    incidents: list[dict[str, Any]] = []
    heartbeats: list[dict[str, Any]] = []
    recoveries: list[dict[str, Any]] = []
    trial_records: list[dict[str, Any]] = []

    environment_doc = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "run_id": run_id,
        "experiment": EXPERIMENT_NAME,
        "started_at_utc": started_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "classification": verdict.kind,
        "confidence": verdict.confidence,
        "host_indicators": verdict.host_indicators,
        "container_indicators": verdict.container_indicators,
        "reasons": verdict.reasons,
        "missing_proof_for_host": verdict.missing_proof,
        "unsupported_capabilities": capabilities,
        "raw_evidence": raw_environment,
        "code_version": {
            "tool_version": TOOL_VERSION,
            "git_commit": git_commit(),
            "python": platform.python_version(),
            "platform": platform.platform(),
        },
        "classification_rule": (
            "LINUX_HOST requires at least two positive host indicators and zero container "
            "indicators; LINUX_CONTAINER requires at least two container indicators; anything "
            "else is UNSUPPORTED"
        ),
    }
    (run_dir / "environment.json").write_text(json.dumps(environment_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    effective_config = {
        **config,
        "run_id": run_id,
        "environment_classification": verdict.kind,
        "host_experiment_status": "EXECUTED" if verdict.kind == HOST else "NOT EXECUTED",
        "container_replication": verdict.kind == CONTAINER,
    }
    (run_dir / "experiment-config.json").write_text(json.dumps(effective_config, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"{EXPERIMENT_NAME}")
    print(f"run id       : {run_id}")
    print(f"environment  : {verdict.kind} (confidence {verdict.confidence}, host indicators {verdict.host_indicators}, container indicators {verdict.container_indicators})")
    if verdict.kind != HOST:
        print("host tests   : NOT EXECUTED — this environment is not a proven Linux host")
        for item in verdict.missing_proof:
            print(f"  missing    : {item}")
    print(f"bundle       : {run_dir}")

    selected = [scenarios.scenario(spec_id) for spec_id in config["scenarios"]]
    total_started = time.perf_counter()

    for spec in selected:
        trials = int(config.get("scenario_trials", {}).get(spec.scenario_id, config["trials_per_scenario"]))
        print(f"\n[{spec.scenario_id}] {spec.name} — {trials} trial(s)")
        scenario_records = []
        for index in range(1, trials + 1):
            trial_id = f"{spec.scenario_id}-T{index:03d}"
            workspace = workspaces / trial_id
            workspace.mkdir(parents=True, exist_ok=True)
            ctx = scenarios.TrialContext(
                scenario_id=spec.scenario_id,
                trial_id=trial_id,
                workspace=workspace,
                run_id=f"{run_id}-{trial_id}",
                observation_seconds=float(config["observation_seconds"]),
                stall_threshold_s=float(config["stall_threshold_s"]),
                heartbeat_interval_ms=int(config["heartbeat_interval_ms"]),
                emit=lambda stage, data, sid=spec.scenario_id, tid=trial_id: events.append(
                    event=stage, scenario_id=sid, trial_id=tid, incident_id=data.get("incident_id"), data=data
                ),
                record_identity=lambda tid, role, identity, sid=spec.scenario_id: identities.append(
                    {"trial_id": tid, "scenario_id": sid, "role": role, **identity.to_dict()}
                ),
            )
            events.append(
                event="trial_start",
                scenario_id=spec.scenario_id,
                trial_id=trial_id,
                incident_id=None,
                data={"scenario_id": spec.scenario_id, "trial": index, "goal": spec.goal},
            )
            trial_started = time.perf_counter()
            try:
                record = spec.runner(ctx)
            except Exception as exc:  # noqa: BLE001 - recorded, never hidden
                record = {
                    "scenario_id": spec.scenario_id,
                    "trial_id": trial_id,
                    "goal": spec.goal,
                    "method": "see the scenario implementation",
                    "expected": {"no_exception": True},
                    "actual": {"exception": f"{type(exc).__name__}: {exc}"},
                    "mismatches": ["exception"],
                    "final_result": scenarios.FAIL,
                    "failure_cause": f"{type(exc).__name__}: {exc}",
                    "detection_ms": None,
                    "recovery_ms": None,
                    "restart_attempts": 0,
                    "heartbeat_samples": [],
                    "health_checks": {},
                    "status": None,
                    "incident_id": None,
                    "checks": {},
                    "failures": [str(exc)],
                    "evidence": {},
                    "cleanup": {},
                    "containment_policy": "stop_and_restore",
                }
            record["trial_wall_ms"] = round((time.perf_counter() - trial_started) * 1000.0, 3)
            record["environment"] = verdict.kind
            record["host_claim"] = False
            record["timestamp_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            scenario_records.append(record)
            trial_records.append(record)
            events.append(
                event="trial_verdict",
                scenario_id=spec.scenario_id,
                trial_id=trial_id,
                incident_id=None,
                data={"trial_final_result": record["final_result"]},
            )

            status = record["final_result"]
            print(f"  {trial_id} {status:<12} {record.get('failure_cause') or ''}".rstrip())
            if not config.get("keep_workspaces"):
                shutil.rmtree(workspace, ignore_errors=True)

        passed = sum(1 for item in scenario_records if item["final_result"] == scenarios.PASS)
        print(f"  -> {passed}/{len(scenario_records)} trials met their expectation")

    # Incident, heartbeat and recovery records are derived from the event log, so a
    # report cannot claim a stage its own events do not contain.
    incidents = _incidents_from_events(events.events, trial_records, verdict.kind)
    heartbeats = _heartbeats_from_events(events.events, trial_records)
    recoveries = _recoveries_from_events(events.events, trial_records)
    known = {(item["pid"], item["start_ticks"], item["boot_id"], item["run_id"]) for item in identities}
    for record in recoveries:
        new_identity = record.get("new_identity") or {}
        key = (new_identity.get("pid"), new_identity.get("start_ticks"), new_identity.get("boot_id"), new_identity.get("run_id"))
        if new_identity and key not in known:
            known.add(key)
            identities.append(
                {
                    "trial_id": record.get("trial_id"),
                    "scenario_id": record.get("scenario_id"),
                    "role": "after_recovery",
                    **{k: new_identity.get(k) for k in ("pid", "start_ticks", "boot_id", "run_id")},
                }
            )

    wall_s = time.perf_counter() - total_started

    # -- aggregate metrics ------------------------------------------------
    per_scenario: dict[str, Any] = {}
    for spec in selected:
        records = [item for item in trial_records if item["scenario_id"] == spec.scenario_id]
        successes = sum(1 for item in records if item["final_result"] == scenarios.PASS)
        failures = len(records) - successes
        per_scenario[spec.scenario_id] = {
            "name": spec.name,
            "goal": spec.goal,
            "trials": len(records),
            "successes": successes,
            "failures": failures,
            "success_rate": round(successes / len(records), 6) if records else None,
            "success_rate_ci95": wilson_interval(successes, len(records)),
            "detection_ms": describe(item.get("detection_ms") for item in records),
            "recovery_ms": describe(item.get("recovery_ms") for item in records),
            "restart_attempts": describe(item.get("restart_attempts") for item in records),
            "heartbeat_samples": describe(len(item.get("heartbeat_samples") or []) for item in records),
            "statuses": sorted({str(item.get("status")) for item in records}),
            "failure_causes": sorted({item.get("failure_cause") for item in records if item.get("failure_cause")}),
        }

    total_trials = len(trial_records)
    total_successes = sum(1 for item in trial_records if item["final_result"] == scenarios.PASS)
    fault_trials = [item for item in trial_records if item.get("status") not in {None, "NO_ACTION"}]
    clean_trials = [item for item in trial_records if item.get("status") == "NO_ACTION"]
    false_alarms = [item for item in clean_trials if item.get("health_passed") is False or item.get("final_result") != scenarios.PASS]
    cleanup_failures = [
        item
        for item in trial_records
        if (item.get("cleanup") or {}).get("marked_processes_after", 0) not in {0, None}
        or (item.get("cleanup") or {}).get("orphans", 0) not in {0, None}
    ]

    metrics = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "run_id": run_id,
        "environment_classification": verdict.kind,
        "host_experiment": {
            "status": "EXECUTED" if verdict.kind == HOST else "NOT EXECUTED",
            "reason": None
            if verdict.kind == HOST
            else "the environment could not be proven to be a real Linux host; the evidence is in environment.json",
            "missing_proof": verdict.missing_proof,
        },
        "totals": {
            "attempts": total_trials,
            "incidents": len(incidents),
            "successes": total_successes,
            "failures": total_trials - total_successes,
            "success_rate": round(total_successes / total_trials, 6) if total_trials else None,
            "success_rate_ci95": wilson_interval(total_successes, total_trials),
            "scenarios": len(selected),
            "fault_trials": len(fault_trials),
            "clean_trials": len(clean_trials),
            "false_alarms": len(false_alarms),
            "false_alarm_rate": round(len(false_alarms) / len(clean_trials), 6) if clean_trials else None,
            "cleanup_failures": len(cleanup_failures),
            "wall_seconds": round(wall_s, 3),
        },
        "detection_ms": describe(item.get("detection_ms") for item in fault_trials),
        "recovery_ms": describe(item.get("recovery_ms") for item in fault_trials),
        "restart_attempts": describe(item.get("restart_attempts") for item in trial_records),
        "per_scenario": per_scenario,
        "statistics_method": {
            "rate": "Wilson score interval, 95%",
            "latency": "mean with a 95% normal-approximation interval, plus median, min, max and sample standard deviation",
            "why_not_mean_alone": "latency distributions are skewed; the median and the range are reported beside the mean",
        },
    }
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (run_dir / "process-identities.json").write_text(
        json.dumps({"schema_version": BUNDLE_SCHEMA_VERSION, "run_id": run_id, "identities": identities}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (run_dir / "incident-records.json").write_text(
        json.dumps({"schema_version": BUNDLE_SCHEMA_VERSION, "run_id": run_id, "incidents": incidents}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (run_dir / "heartbeat-records.json").write_text(
        json.dumps({"schema_version": BUNDLE_SCHEMA_VERSION, "run_id": run_id, "records": heartbeats}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (run_dir / "recovery-records.json").write_text(
        json.dumps({"schema_version": BUNDLE_SCHEMA_VERSION, "run_id": run_id, "records": recoveries}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    manifest = build_manifest(run_dir)
    (run_dir / "evidence-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"\ntrials       : {total_trials} ({total_successes} met their expectation)")
    print(f"wall time    : {wall_s:.1f} s")
    print(f"events       : {events.count} chained")
    print(f"manifest     : {manifest['manifest_sha256']}")

    exit_code = 0
    if not config.get("verify_after_run", True) or args.no_verify:
        print("verification : skipped (--no-verify)")
    else:
        report = BundleVerifier(run_dir).run()
        (run_dir / "verification-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"verification : {'VERIFIED' if report['verified'] else 'NOT VERIFIED'} "
              f"({report['checks_passed']}/{report['checks_total']} checks)")
        for problem in report["problems"]:
            print(f"  problem    : {problem}")
        if not report["verified"]:
            exit_code = 1
    if total_successes != total_trials:
        exit_code = 1
    if cleanup_failures:
        exit_code = 1
        print(f"cleanup      : {len(cleanup_failures)} trial(s) left a process behind")
    print(f"result       : {'PASSED' if exit_code == 0 else 'FAILED'} (exit {exit_code})")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
