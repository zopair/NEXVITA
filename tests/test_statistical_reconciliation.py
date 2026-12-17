"""Tests for the statistical reconciliation.

They recompute counts and detection statistics from the committed evidence archive,
so a document that drifts from the raw data fails a test instead of passing silently.

If the archive is absent the module skips: these tests verify published numbers, they do
not produce them.
"""
from __future__ import annotations

import json
import math
import statistics
import tarfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
ARCHIVE = REPO / "research" / "evidence" / "portable-runtime-validation-2026-12-17.tar.gz"
RECONCILIATION = REPO / "research" / "evidence" / "statistical-reconciliation-2026-12-17.json"
CLEAN = {"H01", "H17"}
NO_DETECTION = {"H16", "H19"}


def _load(root: Path):
    trials: dict[str, str] = {}
    incidents: dict[str, list[str]] = {}
    detection: dict[str, float] = {}
    alarms: dict[str, bool] = {}
    for run in sorted(path for path in root.iterdir() if path.is_dir()):
        for line in (run / "raw-events.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("event") == "trial_start" and event.get("trial_id"):
                trials[event["trial_id"]] = event.get("scenario_id")
            incident_id = event.get("incident_id")
            if not incident_id:
                continue
            if event.get("event") == "detect":
                alarms[incident_id] = bool(event.get("data", {}).get("alarm"))
                if alarms[incident_id]:
                    duration = event.get("data", {}).get("duration_ms")
                    if duration is not None:
                        detection[incident_id] = float(duration)
            if event.get("event") == "verdict":
                bucket = incidents.setdefault(event["trial_id"], [])
                if incident_id not in bucket:
                    bucket.append(incident_id)
    return trials, incidents, detection, alarms


@pytest.fixture(scope="module")
def evidence(tmp_path_factory):
    if not ARCHIVE.is_file():
        pytest.skip("evidence archive not present in this checkout")
    root = tmp_path_factory.mktemp("evidence")
    with tarfile.open(ARCHIVE) as archive:
        archive.extractall(root)
    return _load(root)


@pytest.fixture(scope="module")
def published():
    if not RECONCILIATION.is_file():
        pytest.skip("reconciliation document not present")
    return json.loads(RECONCILIATION.read_text(encoding="utf-8"))


def test_archive_digest_is_unchanged() -> None:
    import hashlib

    if not RECONCILIATION.is_file():
        pytest.skip("reconciliation document not present")
    recorded = json.loads(RECONCILIATION.read_text(encoding="utf-8"))
    actual = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    assert recorded["bundle_sha256_before"] == recorded["bundle_sha256_after"] == actual


def test_fault_trials_are_not_fault_incidents(evidence, published) -> None:
    trials, incidents, _, _ = evidence
    fault_trials = [t for t, s in trials.items() if s not in CLEAN | NO_DETECTION]
    fault_incidents = [i for t in fault_trials for i in incidents.get(t, [])]
    assert len(fault_trials) == 395
    assert len(fault_incidents) == 475
    assert len(fault_trials) != len(fault_incidents)
    assert published["counts"]["fault_trials"] == len(fault_trials)
    assert published["counts"]["fault_incidents"] == len(fault_incidents)


def test_h18_holds_three_incidents_per_trial(evidence) -> None:
    trials, incidents, _, _ = evidence
    h18 = [t for t, s in trials.items() if s == "H18"]
    assert len(h18) == 15
    assert all(len(incidents[t]) == 3 for t in h18)


def test_h12_also_holds_three_incidents_per_trial(evidence, published) -> None:
    """The 425 hypothesis missed this, so it is asserted explicitly."""
    trials, incidents, _, _ = evidence
    h12 = [t for t, s in trials.items() if s == "H12"]
    assert len(h12) == 25
    assert all(len(incidents[t]) == 3 for t in h12)
    assert published["hypothesis"]["fault_incidents_held"] is False
    assert published["hypothesis"]["actual_fault_incidents"] == 475


def test_clean_scenarios_have_no_alarms_and_no_fault_counting(evidence, published) -> None:
    trials, incidents, _, alarms = evidence
    clean_trials = [t for t, s in trials.items() if s in CLEAN]
    assert len(clean_trials) == 40
    assert all(not alarms.get(i, False) for t in clean_trials for i in incidents[t])
    assert published["counts"]["clean_trials"] == 40
    assert published["counts"]["false_alarms_on_clean"] == 0


def test_cleanup_and_capability_trials_are_excluded_from_latency(evidence, published) -> None:
    trials, incidents, detection, _ = evidence
    for scenario in ("H16", "H19"):
        for trial_id in [t for t, s in trials.items() if s == scenario]:
            assert incidents.get(trial_id, []) == []
            assert all(i not in detection for i in incidents.get(trial_id, []))
    assert published["latency"]["trial_level"]["eligible"] == 395


def test_missing_values_are_never_counted_as_zero(evidence, published) -> None:
    _, _, detection, _ = evidence
    assert all(value > 0 for value in detection.values())
    assert published["latency"]["trial_level"]["missing"] == 0
    assert published["latency"]["incident_level"]["missing"] == 0


def test_incident_ids_are_unique_across_trials(evidence, published) -> None:
    _, incidents, _, _ = evidence
    ids = [i for bucket in incidents.values() for i in bucket]
    assert len(ids) == len(set(ids)) == 515
    assert published["counts"]["duplicate_incident_ids"] == 0


def test_trial_level_statistics_recompute(evidence, published) -> None:
    trials, incidents, detection, _ = evidence
    values = []
    for trial_id, scenario in trials.items():
        if scenario in CLEAN | NO_DETECTION:
            continue
        bucket = incidents[trial_id]
        values.append(detection[bucket[0]])
    mean = statistics.fmean(values)
    sd = statistics.stdev(values)
    sem = sd / math.sqrt(len(values))
    stats = published["latency"]["trial_level"]["statistics"]
    assert stats["n"] == len(values) == 395
    assert abs(stats["mean"] - mean) < 1e-4
    assert abs(stats["median"] - statistics.median(values)) < 1e-4
    assert abs(stats["stdev"] - sd) < 1e-4
    assert abs(stats["ci95_normal"][0] - (mean - 1.959963985 * sem)) < 1e-3


def test_incident_level_statistics_recompute(evidence, published) -> None:
    trials, incidents, detection, _ = evidence
    values = []
    for trial_id, scenario in trials.items():
        if scenario in CLEAN | NO_DETECTION:
            continue
        values.extend(detection[i] for i in incidents[trial_id])
    stats = published["latency"]["incident_level"]["statistics"]
    assert stats["n"] == len(values) == 475
    assert abs(stats["mean"] - statistics.fmean(values)) < 1e-4
    assert abs(stats["max"] - max(values)) < 1e-4


def test_published_mean_does_not_reproduce(published) -> None:
    """The old 0.813 ms figure must stay marked as not reproduced."""
    assert published["latency"]["published"]["mean"] == 0.813
    assert published["latency"]["published_reproduced"]["mean_matches_incident_level"] is False
    assert published["latency"]["published_reproduced"]["n_matches_any_set"] is False


def test_markdown_quotes_the_recomputed_numbers() -> None:
    document = (REPO / "reports" / "STATISTICAL_RECONCILIATION.md").read_text(encoding="utf-8")
    for expected in ("395", "475", "0.648", "0.676", "0.633 – 0.662", "0.660 – 0.692", "37930d5f"):
        assert expected in document, expected
    assert "0.813" in document  # it is quoted as the figure that did not reproduce


def test_no_host_result_is_claimed_anywhere_in_the_reconciliation() -> None:
    document = (REPO / "reports" / "STATISTICAL_RECONCILIATION.md").read_text(encoding="utf-8")
    assert "NOT EXECUTED" in document
    lowered = document.lower()
    for banned in ("complete immunity", "absolute protection", "guaranteed self-healing", "prevents all attacks"):
        assert banned not in lowered
