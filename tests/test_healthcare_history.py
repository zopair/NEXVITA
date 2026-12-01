import pytest

from nexvita_healthcare.history import (
    HealthcareHistoryError,
    append_history_event,
    build_history_snapshot,
    verify_history_snapshot,
)


TIMESTAMP = "2026-11-30T17:00:00Z"


def _event(
    *,
    event_id="HIST-001",
    event_type="observation",
    component_id="worker-A",
    occurred_at_utc=TIMESTAMP,
    source_record_sha256="a" * 64,
    outcome="signal_recorded",
):
    return {
        "event_id": event_id,
        "event_type": event_type,
        "component_id": component_id,
        "occurred_at_utc": occurred_at_utc,
        "source_record_sha256": source_record_sha256,
        "outcome": outcome,
    }


def test_history_snapshot_builds_a_verifiable_hash_chained_timeline():
    snapshot = build_history_snapshot([
        _event(),
        _event(
            event_id="HIST-002",
            event_type="diagnosis",
            occurred_at_utc="2026-11-30T17:05:00Z",
            outcome="anomaly_detected",
            source_record_sha256="b" * 64,
        ),
    ])

    assert verify_history_snapshot(snapshot) is True
    assert snapshot["entry_count"] == 2
    assert snapshot["events"][1]["previous_event_sha256"] == snapshot["events"][0]["event_sha256"]


def test_appending_creates_a_new_snapshot_and_preserves_the_previous_one():
    first = build_history_snapshot([_event()])
    previous = dict(first)
    second = append_history_event(
        first,
        _event(
            event_id="HIST-002",
            event_type="recovery",
            occurred_at_utc="2026-11-30T17:10:00Z",
            outcome="simulated_recovery_completed",
            source_record_sha256="c" * 64,
        ),
    )

    assert verify_history_snapshot(first) is True
    assert first == previous
    assert verify_history_snapshot(second) is True
    assert second["previous_snapshot_sha256"] == first["history_sha256"]
    assert second["entry_count"] == 2


def test_history_verification_rejects_tampered_event_content():
    snapshot = build_history_snapshot([_event()])
    snapshot["events"][0]["outcome"] = "rewritten"

    assert verify_history_snapshot(snapshot) is False


def test_history_rejects_duplicate_event_ids():
    with pytest.raises(HealthcareHistoryError, match="duplicate"):
        build_history_snapshot([_event(), _event(event_type="diagnosis")])


def test_history_rejects_out_of_order_events():
    with pytest.raises(HealthcareHistoryError, match="chronological"):
        build_history_snapshot([
            _event(occurred_at_utc="2026-11-30T17:05:00Z"),
            _event(
                event_id="HIST-002",
                occurred_at_utc="2026-11-30T17:04:00Z",
                event_type="diagnosis",
            ),
        ])


def test_history_rejects_invalid_source_digest():
    with pytest.raises(HealthcareHistoryError, match="SHA-256"):
        build_history_snapshot([_event(source_record_sha256="invalid")])


def test_history_rejects_unknown_event_type():
    with pytest.raises(HealthcareHistoryError, match="event_type"):
        build_history_snapshot([_event(event_type="execute_arbitrary_code")])


def test_append_rejects_a_tampered_prior_snapshot():
    first = build_history_snapshot([_event()])
    first["events"][0]["outcome"] = "tampered"

    with pytest.raises(HealthcareHistoryError, match="valid history snapshot"):
        append_history_event(
            first,
            _event(
                event_id="HIST-002",
                occurred_at_utc="2026-11-30T17:05:00Z",
                event_type="follow_up",
            ),
        )


def test_append_rejects_duplicate_event_identity():
    first = build_history_snapshot([_event()])

    with pytest.raises(HealthcareHistoryError, match="duplicate"):
        append_history_event(
            first,
            _event(
                event_id="HIST-001",
                occurred_at_utc="2026-11-30T17:05:00Z",
                event_type="follow_up",
            ),
        )


def test_history_verification_rejects_entry_count_mismatch():
    snapshot = build_history_snapshot([_event()])
    snapshot["entry_count"] = 2

    assert verify_history_snapshot(snapshot) is False


def test_history_verification_rejects_snapshot_digest_tampering():
    snapshot = build_history_snapshot([_event()])
    snapshot["history_sha256"] = "0" * 64

    assert verify_history_snapshot(snapshot) is False



def test_history_schema_is_a_closed_json_object():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    schema = json.loads(
        (root / "contracts" / "medical-history-snapshot.schema.json").read_text()
    )

    assert schema["additionalProperties"] is False
    assert schema["properties"]["events"]["items"]["additionalProperties"] is False


def test_history_rejects_non_string_event_types():
    with pytest.raises(HealthcareHistoryError, match="event_type"):
        build_history_snapshot([_event(event_type=["diagnosis"])])


def test_append_rejects_events_older_than_the_current_timeline():
    first = build_history_snapshot([_event()])

    with pytest.raises(HealthcareHistoryError, match="chronological"):
        append_history_event(
            first,
            _event(
                event_id="HIST-002",
                event_type="follow_up",
                occurred_at_utc="2026-11-30T16:59:00Z",
            ),
        )
