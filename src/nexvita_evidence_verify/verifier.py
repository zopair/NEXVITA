"""Independent verification of NEXVITA evidence bundles.

This package is deliberately separate from the code that produces evidence. It
shares no hashing, chain, schema or verification helper with
``nexvita_immune``; it re-implements them from the published bundle format, so a
bug in the producer's verification cannot hide behind the same bug here.

What it can prove
-----------------
* the files listed in the manifest are the files present, and their SHA-256
  digests match the manifest;
* the event log is internally consistent: every event hash recomputes, every
  ``prev_hash`` links to its predecessor, sequence numbers are contiguous, and
  timestamps never go backwards;
* the required stages of every incident are present, in order, once each;
* process identities, heartbeat records and recovery records agree with each
  other and with the incidents that reference them;
* a report does not contradict its own evidence (a PASSED verdict with a failed
  check, a recovery claimed without health proof, and so on).

What it cannot prove
--------------------
A hash chain detects edits made against a trusted reference. It does not prove
who produced a report, and it does not stop the account owner from rewriting the
log and the hashes together. Nothing here is a signature. Verification means
"this bundle is internally consistent and matches its manifest", not "this bundle
is authentic".
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Iterable

VERIFIER_NAME = "nexvita-evidence-verify"
VERIFIER_VERSION = "1.0.0"

REQUIRED_FILES = (
    "environment.json",
    "experiment-config.json",
    "raw-events.jsonl",
    "process-identities.json",
    "incident-records.json",
    "heartbeat-records.json",
    "recovery-records.json",
    "metrics.json",
    "evidence-manifest.json",
)

# Stages every incident must record, in this order, when it detects a fault.
REQUIRED_STAGE_ORDER = (
    "detect",
    "evidence",
    "contain",
    "restore",
    "verify_state",
    "restart",
    "health",
    "verdict",
)
# A clean run records these instead.
CLEAN_STAGE_ORDER = ("detect", "health", "verdict")

MANIFEST_NAME = "evidence-manifest.json"
VERIFICATION_REPORT_NAME = "verification-report.json"


def canonical_json(value: Any) -> str:
    """Canonical serialisation used for hashing: sorted keys, no spaces."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def digest_file(path: str | Path) -> str:
    return digest_bytes(Path(path).read_bytes())


def event_hash(event: dict[str, Any]) -> str:
    """Recompute one event hash from its own fields."""
    payload = {
        "seq": event.get("seq"),
        "ts_utc": event.get("ts_utc"),
        "event": event.get("event"),
        "incident_id": event.get("incident_id"),
        "trial_id": event.get("trial_id"),
        "scenario_id": event.get("scenario_id"),
        "data": event.get("data"),
        "prev_hash": event.get("prev_hash"),
    }
    return digest_bytes(canonical_json(payload).encode("utf-8"))


def manifest_hash(files: Iterable[dict[str, Any]]) -> str:
    payload = [
        {"path": item["path"], "sha256": item["sha256"], "bytes": item["bytes"]}
        for item in sorted(files, key=lambda entry: entry["path"])
    ]
    return digest_bytes(canonical_json(payload).encode("utf-8"))


def build_manifest(
    run_dir: str | Path, *, exclude: Iterable[str] = (MANIFEST_NAME, VERIFICATION_REPORT_NAME)
) -> dict[str, Any]:
    """Build a manifest for a run directory. Used by the producer and by tests."""
    root = Path(run_dir)
    skip = set(exclude)
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name in skip:
            continue
        relative = str(path.relative_to(root))
        files.append(
            {"path": relative, "sha256": digest_file(path), "bytes": path.stat().st_size}
        )
    return {
        "schema_version": "1.0",
        "algorithm": "sha256",
        "files": files,
        "manifest_sha256": manifest_hash(files),
        "note": (
            "a hash manifest detects edits made against a trusted reference; it does not "
            "authenticate the producer and does not stop the account owner from rewriting "
            "the files and the manifest together"
        ),
    }


class Check:
    def __init__(self, name: str, passed: bool, detail: str = "", **extra: Any) -> None:
        self.name = name
        self.passed = passed
        self.detail = detail
        self.extra = extra

    def to_dict(self) -> dict[str, Any]:
        payload = {"check": self.name, "passed": self.passed, "detail": self.detail}
        payload.update(self.extra)
        return payload


class BundleVerifier:
    """Reads a run directory and verifies it. Reads only; writes one report."""

    def __init__(self, run_dir: str | Path) -> None:
        self.run_dir = Path(run_dir)
        self.checks: list[Check] = []
        self.documents: dict[str, Any] = {}
        self.events: list[dict[str, Any]] = []
        self.problems: list[str] = []

    # -- helpers ---------------------------------------------------------
    def _add(self, name: str, passed: bool, detail: str = "", **extra: Any) -> bool:
        self.checks.append(Check(name, passed, detail, **extra))
        if not passed:
            self.problems.append(f"{name}: {detail}")
        return passed

    def _load_json(self, name: str) -> Any:
        path = self.run_dir / name
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            self._add(f"parse_{name}", False, f"invalid JSON: {exc}")
            return None

    # -- checks ----------------------------------------------------------
    def check_files_present(self) -> None:
        missing = [name for name in REQUIRED_FILES if not (self.run_dir / name).is_file()]
        self._add(
            "required_files_present",
            not missing,
            "all required files present" if not missing else f"missing: {missing}",
            missing=missing,
        )

    def check_manifest(self) -> None:
        manifest = self._load_json(MANIFEST_NAME)
        if manifest is None:
            self._add("manifest_readable", False, "evidence-manifest.json missing or unreadable")
            return
        files = manifest.get("files") or []
        self._add("manifest_readable", True, f"{len(files)} entries")
        listed = {item.get("path") for item in files}
        on_disk = {
            str(path.relative_to(self.run_dir))
            for path in self.run_dir.rglob("*")
            if path.is_file() and path.name not in {MANIFEST_NAME, VERIFICATION_REPORT_NAME}
        }
        self._add(
            "manifest_covers_every_file",
            listed == on_disk,
            "every file on disk is listed and nothing extra is listed"
            if listed == on_disk
            else f"unlisted={sorted(on_disk - listed)} listed_but_absent={sorted(listed - on_disk)}",
        )
        bad = []
        for item in files:
            path = self.run_dir / str(item.get("path"))
            if not path.is_file():
                bad.append((item.get("path"), "missing"))
                continue
            actual = digest_file(path)
            if actual != item.get("sha256"):
                bad.append((item.get("path"), f"sha256 {actual[:12]} != {item.get('sha256')[:12]}"))
            if path.stat().st_size != item.get("bytes"):
                bad.append((item.get("path"), "size mismatch"))
        self._add(
            "manifest_hashes_match",
            not bad,
            "every file matches its recorded SHA-256 and size" if not bad else f"mismatches: {bad}",
            mismatches=bad,
        )
        recomputed = manifest_hash(files) if files else ""
        self._add(
            "manifest_digest_recomputes",
            bool(files) and recomputed == manifest.get("manifest_sha256"),
            f"recomputed {recomputed[:16]}",
            recomputed_manifest_sha256=recomputed,
        )

    def check_schema(self) -> None:
        problems = []
        environment = self._load_json("environment.json")
        if not isinstance(environment, dict):
            problems.append("environment.json is not an object")
        else:
            for key in ("run_id", "classification", "confidence", "raw_evidence"):
                if key not in environment:
                    problems.append(f"environment.json missing {key}")
            if environment.get("classification") not in {"LINUX_HOST", "LINUX_CONTAINER", "UNSUPPORTED"}:
                problems.append("environment.json classification is not a known value")
        config = self._load_json("experiment-config.json")
        if not isinstance(config, dict) or "trials_per_scenario" not in config:
            problems.append("experiment-config.json missing trials_per_scenario")
        incidents = self._load_json("incident-records.json")
        if not isinstance(incidents, dict) or not isinstance(incidents.get("incidents"), list):
            problems.append("incident-records.json has no incidents list")
        for name in ("process-identities.json", "heartbeat-records.json", "recovery-records.json", "metrics.json"):
            if not isinstance(self._load_json(name), dict):
                problems.append(f"{name} is not an object")
        self._add(
            "schema_valid",
            not problems,
            "all documents have the required shape" if not problems else "; ".join(problems),
        )

    def check_event_chain(self) -> None:
        path = self.run_dir / "raw-events.jsonl"
        if not path.is_file():
            self._add("event_chain_valid", False, "raw-events.jsonl missing")
            return
        events: list[dict[str, Any]] = []
        bad_json = 0
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                events.append(json.loads(line))
            except ValueError:
                bad_json += 1
        self.events = events
        self._add("events_parse", bad_json == 0, f"{len(events)} events, {bad_json} unparsable lines")
        hash_errors = []
        link_errors = []
        seq_errors = []
        previous = "0" * 64
        for index, event in enumerate(events):
            if event.get("seq") != index + 1:
                seq_errors.append((index, event.get("seq")))
            recomputed = event_hash(event)
            if recomputed != event.get("hash"):
                hash_errors.append({"seq": event.get("seq"), "recomputed": recomputed[:12], "recorded": str(event.get("hash"))[:12]})
            if event.get("prev_hash") != previous:
                link_errors.append({"seq": event.get("seq"), "expected_prev": previous[:12], "recorded_prev": str(event.get("prev_hash"))[:12]})
            previous = event.get("hash")
        self._add("event_hashes_recompute", not hash_errors, f"{len(hash_errors)} bad hashes", errors=hash_errors[:5])
        self._add("event_chain_links", not link_errors, f"{len(link_errors)} broken links", errors=link_errors[:5])
        self._add("event_sequence_contiguous", not seq_errors, f"{len(seq_errors)} gaps", errors=seq_errors[:5])

        times = [event.get("ts_utc") for event in events if event.get("ts_utc")]
        ordered = all(a <= b for a, b in zip(times, times[1:]))
        self._add("event_timestamps_ordered", ordered, "timestamps never go backwards" if ordered else "a timestamp went backwards")

    def check_incidents(self) -> None:
        incidents_doc = self._load_json("incident-records.json") or {}
        incidents = incidents_doc.get("incidents") or []
        ids = [item.get("incident_id") for item in incidents]
        duplicates = sorted({item for item in ids if ids.count(item) > 1})
        self._add("incident_ids_unique", not duplicates, f"{len(ids)} incidents, duplicates={duplicates}")

        events_by_incident: dict[str, list[dict[str, Any]]] = {}
        trial_verdicts: dict[str, list[str | None]] = {}
        for event in self.events:
            incident_id = event.get("incident_id")
            if incident_id:
                events_by_incident.setdefault(incident_id, []).append(event)
            if event.get("event") == "trial_verdict":
                trial_verdicts.setdefault(str(event.get("trial_id")), []).append(
                    (event.get("data") or {}).get("trial_final_result")
                )

        unknown = sorted(set(events_by_incident) - set(ids))
        self._add(
            "events_reference_known_incidents",
            not unknown,
            "every event belongs to a recorded incident" if not unknown else f"unknown incident ids in events: {unknown}",
        )

        missing = []
        out_of_order = []
        duplicated = []
        attribution_problems = []
        trial_results_by_trial: dict[str, set[str]] = {}
        for incident in incidents:
            incident_id = incident.get("incident_id")
            incident_status = incident.get("incident_status", incident.get("status"))
            trial_id = str(incident.get("trial_id"))
            trial_final_result = incident.get("trial_final_result", incident.get("final_result"))
            stages = events_by_incident.get(incident_id, [])
            stage_names = [event.get("event") for event in stages]
            expected = CLEAN_STAGE_ORDER if incident_status == "NO_ACTION" else REQUIRED_STAGE_ORDER
            absent = [stage for stage in expected if stage not in stage_names]
            if absent:
                missing.append({incident_id: absent})
            indexes = [stage_names.index(stage) for stage in expected if stage in stage_names]
            if indexes != sorted(indexes):
                out_of_order.append({incident_id: stage_names})
            for stage in expected:
                if stage_names.count(stage) > 1:
                    duplicated.append({incident_id: stage, "count": stage_names.count(stage)})

            verdict_events = [event for event in stages if event.get("event") == "verdict"]
            if verdict_events:
                event_status = (verdict_events[-1].get("data") or {}).get("status")
                if incident_status != event_status:
                    attribution_problems.append({
                        "incident_id": incident_id,
                        "issue": f"incident_status {incident_status!r} disagrees with verdict event {event_status!r}",
                    })

            if trial_final_result is not None:
                trial_results_by_trial.setdefault(trial_id, set()).add(str(trial_final_result))
                recorded_trial_verdicts = trial_verdicts.get(trial_id, [])
                if recorded_trial_verdicts and (
                    len(recorded_trial_verdicts) != 1
                    or recorded_trial_verdicts[0] != trial_final_result
                ):
                    attribution_problems.append({
                        "incident_id": incident_id,
                        "issue": (
                            f"trial_final_result {trial_final_result!r} disagrees with "
                            f"trial_verdict events {recorded_trial_verdicts!r}"
                        ),
                    })

        for trial_id, results in trial_results_by_trial.items():
            if len(results) > 1:
                attribution_problems.append({
                    "trial_id": trial_id,
                    "issue": f"incidents disagree on trial_final_result: {sorted(results)}",
                })

        self._add("incident_stages_present", not missing, f"missing stage events: {missing[:5]}")
        self._add("incident_stage_order", not out_of_order, f"stages out of order: {out_of_order[:5]}")
        self._add("no_duplicate_stage_events", not duplicated, f"duplicated stages: {duplicated[:5]}")
        self._add(
            "incident_trial_attribution_consistent",
            not attribution_problems,
            "incident verdicts and parent trial verdicts are separately recorded and consistent"
            if not attribution_problems
            else f"semantic attribution mismatches: {attribution_problems[:5]}",
        )

    def check_identities(self) -> None:
        identities_doc = self._load_json("process-identities.json") or {}
        identities = identities_doc.get("identities") or []
        recovery = (self._load_json("recovery-records.json") or {}).get("records") or []
        by_trial: dict[str, list[dict[str, Any]]] = {}
        for item in identities:
            if not all(key in item for key in ("pid", "start_ticks", "boot_id", "run_id")):
                self._add("identity_fields_complete", False, f"incomplete identity record: {item}")
                return
            by_trial.setdefault(str(item.get("trial_id")), []).append(item)
        self._add("identity_fields_complete", True, f"{len(identities)} identity records")
        problems = []
        for record in recovery:
            trial_id = str(record.get("trial_id"))
            new_identity = record.get("new_identity") or {}
            if not new_identity:
                continue
            known = {
                (item["pid"], item["start_ticks"], item["boot_id"], item["run_id"])
                for item in by_trial.get(trial_id, [])
            }
            candidate = (
                new_identity.get("pid"),
                new_identity.get("start_ticks"),
                new_identity.get("boot_id"),
                new_identity.get("run_id"),
            )
            if candidate not in known:
                problems.append({"trial_id": trial_id, "identity": candidate})
        self._add(
            "recovery_identities_recorded",
            not problems,
            "every post-recovery identity appears in process-identities.json"
            if not problems
            else f"unrecorded identities: {problems[:5]}",
        )

    def check_heartbeats(self) -> None:
        heartbeats = (self._load_json("heartbeat-records.json") or {}).get("records") or []
        incidents = {item.get("incident_id"): item for item in (self._load_json("incident-records.json") or {}).get("incidents") or []}
        problems = []
        for record in heartbeats:
            samples = record.get("samples") or []
            sequences = [sample.get("sequence") for sample in samples if sample.get("sequence") is not None]
            # A stalled heartbeat repeats its last sequence, so the requirement is
            # monotonic non-decreasing; a decrease is the inconsistency.
            if any(b < a for a, b in zip(sequences, sequences[1:])):
                problems.append({"trial_id": record.get("trial_id"), "issue": "sequence went backwards"})
            expected = record.get("expected_identity") or {}
            observed = record.get("heartbeat_identity") or {}
            if expected and observed:
                if (
                    observed.get("pid") != expected.get("pid")
                    or observed.get("start_ticks") != expected.get("start_ticks")
                    or observed.get("boot_id") != expected.get("boot_id")
                ):
                    problems.append({"trial_id": record.get("trial_id"), "issue": "heartbeat came from a different process"})
            incident = incidents.get(record.get("incident_id"))
            if incident is not None:
                recorded = (incident.get("health") or {}).get("checks") or {}
                claimed = record.get("checks") or {}
                for key, value in claimed.items():
                    if key in recorded and recorded[key] != value:
                        problems.append(
                            {
                                "trial_id": record.get("trial_id"),
                                "issue": f"heartbeat check {key} disagrees with the incident record",
                            }
                        )
                        break
        self._add(
            "heartbeat_records_consistent",
            not problems,
            f"{len(heartbeats)} records agree with identities and incidents" if not problems else f"problems: {problems[:5]}",
        )

    def check_contradictions(self) -> None:
        incidents = (self._load_json("incident-records.json") or {}).get("incidents") or []
        recovery = {record.get("incident_id"): record for record in (self._load_json("recovery-records.json") or {}).get("records") or []}
        problems = []
        for incident in incidents:
            status = incident.get("incident_status", incident.get("status"))
            checks = incident.get("checks") or {}
            failures = incident.get("failures") or []
            if status == "PASSED":
                false_checks = [key for key, value in checks.items() if value is False]
                if false_checks:
                    problems.append({"incident_id": incident.get("incident_id"), "issue": f"PASSED with false checks {false_checks}"})
                if failures:
                    problems.append({"incident_id": incident.get("incident_id"), "issue": "PASSED with recorded failures"})
                if incident.get("detection", {}).get("alarm") is False:
                    problems.append({"incident_id": incident.get("incident_id"), "issue": "PASSED without a detected fault"})
                restart_started = (incident.get("restart") or {}).get("started")
                if restart_started:
                    health_passed = (incident.get("health") or {}).get("passed")
                    record = recovery.get(incident.get("incident_id"))
                    if health_passed is not True and (record is None or record.get("health_verified") is not True):
                        problems.append(
                            {"incident_id": incident.get("incident_id"), "issue": "restart counted without verified health"}
                        )
            if status == "NO_ACTION" and (incident.get("detection") or {}).get("alarm"):
                problems.append({"incident_id": incident.get("incident_id"), "issue": "NO_ACTION with a detected fault"})
        self._add(
            "no_report_evidence_contradictions",
            not problems,
            "reports agree with their evidence" if not problems else f"contradictions: {problems[:5]}",
        )

        metrics = self._load_json("metrics.json") or {}
        totals = metrics.get("totals") or {}
        if totals:
            recorded_incidents = totals.get("incidents")
            if recorded_incidents is not None and recorded_incidents != len(incidents):
                self._add(
                    "metrics_match_records",
                    False,
                    f"metrics report {recorded_incidents} incidents but {len(incidents)} incident records exist",
                )
                return
            trials = {event.get("trial_id") for event in self.events if event.get("trial_id")}
            attempts = totals.get("attempts")
            if attempts is not None and attempts != len(trials):
                self._add(
                    "metrics_match_records",
                    False,
                    f"metrics report {attempts} attempts but the event log holds {len(trials)} trials",
                )
                return
        self._add("metrics_match_records", True, "metrics totals match the incident records and the event log")

    # -- entry point -----------------------------------------------------
    def run(self) -> dict[str, Any]:
        if not self.run_dir.is_dir():
            return {
                "verifier": VERIFIER_NAME,
                "verifier_version": VERIFIER_VERSION,
                "verified": False,
                "checks": [],
                "problems": [f"{self.run_dir} is not a directory"],
                "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        self.check_files_present()
        self.check_manifest()
        self.check_schema()
        self.check_event_chain()
        self.check_incidents()
        self.check_identities()
        self.check_heartbeats()
        self.check_contradictions()
        report = {
            "verifier": VERIFIER_NAME,
            "verifier_version": VERIFIER_VERSION,
            "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "run_dir": str(self.run_dir),
            "run_id": (self._load_json("environment.json") or {}).get("run_id"),
            "verified": all(check.passed for check in self.checks),
            "checks_total": len(self.checks),
            "checks_passed": sum(1 for check in self.checks if check.passed),
            "checks": [check.to_dict() for check in self.checks],
            "problems": self.problems,
            "limits": [
                "internal consistency and manifest match only; this is not a signature",
                "does not prove who produced the bundle",
                "does not resist an account owner who rewrites the log and the manifest together",
                "cannot detect a fault that both the producer and its evidence agree to omit",
            ],
        }
        return report

    def write_report(self) -> Path:
        report = self.run()
        path = self.run_dir / VERIFICATION_REPORT_NAME
        if self.run_dir.is_dir():
            path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return path


__all__ = [
    "BundleVerifier",
    "REQUIRED_FILES",
    "VERIFIER_NAME",
    "VERIFIER_VERSION",
    "build_manifest",
    "canonical_json",
    "digest_bytes",
    "digest_file",
    "event_hash",
    "manifest_hash",
]
