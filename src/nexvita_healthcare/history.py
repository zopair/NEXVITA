"""Immutable, hash-chained synthetic healthcare history snapshots."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from typing import Any

_HEX_64 = re.compile(r"^[0-9a-f]{64}$")
_ZERO_HASH = "0" * 64
_EVENT_FIELDS = {
    "event_id",
    "event_type",
    "component_id",
    "occurred_at_utc",
    "source_record_sha256",
    "outcome",
}
_CHAIN_FIELDS = {"previous_event_sha256", "event_sha256"}
_EVENT_TYPES = {
    "observation",
    "diagnosis",
    "recovery",
    "rollback",
    "transplant",
    "follow_up",
}
_SNAPSHOT_FIELDS = {
    "schema_version",
    "entry_count",
    "events",
    "previous_snapshot_sha256",
    "history_sha256",
}


class HealthcareHistoryError(ValueError):
    """Raised when a healthcare history snapshot violates its contract."""


def _canonical_digest(payload: dict[str, Any]) -> str:
    try:
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise HealthcareHistoryError("History payload must be JSON-compatible") from exc
    return sha256(encoded).hexdigest()


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise HealthcareHistoryError(f"{field} must be a non-empty trimmed string")
    return value


def _parse_utc(value: Any, field: str) -> datetime:
    text = _require_text(value, field)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HealthcareHistoryError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise HealthcareHistoryError(f"{field} must use UTC")
    return parsed


def _validate_digest(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _HEX_64.fullmatch(value):
        raise HealthcareHistoryError(f"{field} must be a lowercase SHA-256 digest")
    return value


def _validate_event(event: Any) -> dict[str, Any]:
    if not isinstance(event, dict) or set(event) != _EVENT_FIELDS:
        raise HealthcareHistoryError("History event does not match the event contract")
    _require_text(event["event_id"], "event_id")
    event_type = _require_text(event["event_type"], "event_type")
    if event_type not in _EVENT_TYPES:
        raise HealthcareHistoryError("event_type is unsupported")
    _require_text(event["component_id"], "component_id")
    _parse_utc(event["occurred_at_utc"], "occurred_at_utc")
    _validate_digest(event["source_record_sha256"], "source_record_sha256")
    _require_text(event["outcome"], "outcome")
    return dict(event)


def _snapshot_payload(snapshot: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in snapshot.items() if key != "history_sha256"}


def build_history_snapshot(
    events: list[dict[str, Any]],
    *,
    previous_snapshot_sha256: str | None = None,
) -> dict[str, Any]:
    """Build a new immutable history snapshot from chronological event records."""
    if not isinstance(events, list) or not events:
        raise HealthcareHistoryError("At least one history event is required")
    if previous_snapshot_sha256 is not None:
        _validate_digest(previous_snapshot_sha256, "previous_snapshot_sha256")

    seen_ids: set[str] = set()
    previous_time: datetime | None = None
    previous_event_hash = _ZERO_HASH
    chained_events = []
    for raw_event in events:
        event = _validate_event(raw_event)
        if event["event_id"] in seen_ids:
            raise HealthcareHistoryError("duplicate history event IDs are not allowed")
        seen_ids.add(event["event_id"])
        event_time = _parse_utc(event["occurred_at_utc"], "occurred_at_utc")
        if previous_time is not None and event_time < previous_time:
            raise HealthcareHistoryError("History events must be chronological")
        previous_time = event_time
        chained = {
            **event,
            "previous_event_sha256": previous_event_hash,
        }
        event_hash = _canonical_digest(chained)
        chained["event_sha256"] = event_hash
        chained_events.append(chained)
        previous_event_hash = event_hash

    snapshot = {
        "schema_version": "1.0",
        "entry_count": len(chained_events),
        "events": chained_events,
        "previous_snapshot_sha256": previous_snapshot_sha256,
    }
    snapshot["history_sha256"] = _canonical_digest(snapshot)
    return snapshot


def verify_history_snapshot(snapshot: Any) -> bool:
    """Return false for malformed, reordered, truncated, or tampered snapshots."""
    try:
        if not isinstance(snapshot, dict) or set(snapshot) != _SNAPSHOT_FIELDS:
            return False
        if snapshot.get("schema_version") != "1.0":
            return False
        events = snapshot.get("events")
        count = snapshot.get("entry_count")
        if (
            not isinstance(events, list)
            or not events
            or not isinstance(count, int)
            or isinstance(count, bool)
            or count != len(events)
        ):
            return False
        previous_snapshot = snapshot.get("previous_snapshot_sha256")
        if previous_snapshot is not None and not _HEX_64.fullmatch(previous_snapshot):
            return False

        previous_event_hash = _ZERO_HASH
        previous_time: datetime | None = None
        seen_ids: set[str] = set()
        for event in events:
            if not isinstance(event, dict) or set(event) != _EVENT_FIELDS | _CHAIN_FIELDS:
                return False
            base = {key: value for key, value in event.items() if key in _EVENT_FIELDS}
            validated = _validate_event(base)
            if validated["event_id"] in seen_ids:
                return False
            seen_ids.add(validated["event_id"])
            event_time = _parse_utc(validated["occurred_at_utc"], "occurred_at_utc")
            if previous_time is not None and event_time < previous_time:
                return False
            previous_time = event_time
            if event.get("previous_event_sha256") != previous_event_hash:
                return False
            event_payload = {
                **validated,
                "previous_event_sha256": previous_event_hash,
            }
            event_hash = _canonical_digest(event_payload)
            if event.get("event_sha256") != event_hash:
                return False
            previous_event_hash = event_hash

        history_hash = snapshot.get("history_sha256")
        return (
            isinstance(history_hash, str)
            and _HEX_64.fullmatch(history_hash) is not None
            and _canonical_digest(_snapshot_payload(snapshot)) == history_hash
        )
    except (HealthcareHistoryError, TypeError, ValueError):
        return False


def append_history_event(
    snapshot: dict[str, Any],
    event: dict[str, Any],
) -> dict[str, Any]:
    """Return a new snapshot linked to the previous one; never mutate prior history."""
    if not verify_history_snapshot(snapshot):
        raise HealthcareHistoryError("A valid history snapshot is required before append")
    clean_events = [
        {key: value for key, value in item.items() if key in _EVENT_FIELDS}
        for item in snapshot["events"]
    ]
    clean_events.append(event)
    return build_history_snapshot(
        clean_events,
        previous_snapshot_sha256=snapshot["history_sha256"],
    )
