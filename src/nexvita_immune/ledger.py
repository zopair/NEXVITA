"""Append-only, hash-chained local ledger for the NEXVITA GDM PoC.

This provides tamper evidence for a single-writer local experiment ledger.
It is not a signed audit log, trusted timestamp, or production-grade database.
"""
from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Any

from .memory import DefenseMemory, DefenseRecord


class LedgerIntegrityError(ValueError):
    """Raised when a ledger event or its hash chain cannot be verified."""


def _canonical_bytes(value: dict[str, Any]) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


class AppendOnlyDefenseLedger:
    """A small JSONL event ledger with a verifiable SHA-256 hash chain.

    The file is append-only by API convention: acquire, revoke, and generation
    events are appended; existing lines are never edited by this class.
    Concurrent writers are not supported in this PoC.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)
        self.verify()

    def _read_events(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        if not self.path.exists():
            return events
        with self.path.open("r", encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, start=1):
                if not line.strip():
                    raise LedgerIntegrityError(
                        f"Blank ledger line at {line_number}"
                    )
                try:
                    event = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise LedgerIntegrityError(
                        f"Invalid JSON at ledger line {line_number}"
                    ) from exc
                if not isinstance(event, dict):
                    raise LedgerIntegrityError(
                        f"Invalid event shape at ledger line {line_number}"
                    )
                events.append(event)
        return events

    @staticmethod
    def _event_digest(event: dict[str, Any]) -> str:
        payload = {key: value for key, value in event.items() if key != "event_sha256"}
        return sha256(_canonical_bytes(payload)).hexdigest()

    @classmethod
    def _verify_events(cls, events: list[dict[str, Any]]) -> bool:
        previous_hash = "0" * 64
        for expected_sequence, event in enumerate(events, start=1):
            if event.get("sequence") != expected_sequence:
                raise LedgerIntegrityError("Ledger sequence is invalid")
            if event.get("previous_event_sha256") != previous_hash:
                raise LedgerIntegrityError("Ledger hash-chain link is invalid")
            supplied_hash = event.get("event_sha256")
            if not isinstance(supplied_hash, str) or cls._event_digest(event) != supplied_hash:
                raise LedgerIntegrityError("Ledger event integrity check failed")
            if not isinstance(event.get("payload"), dict):
                raise LedgerIntegrityError("Ledger event payload is invalid")
            previous_hash = supplied_hash
        return True

    def verify(self) -> bool:
        return self._verify_events(self._read_events())

    def _append(self, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.verify()
        events = self._read_events()
        previous_hash = events[-1]["event_sha256"] if events else "0" * 64
        event = {
            "sequence": len(events) + 1,
            "event_type": event_type,
            "payload": payload,
            "previous_event_sha256": previous_hash,
        }
        event["event_sha256"] = self._event_digest(event)
        with self.path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(event, sort_keys=True, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        return event

    @property
    def head_event_sha256(self) -> str:
        """Return the verified current ledger head, or the empty-chain digest."""
        self.verify()
        events = self._read_events()
        return events[-1]["event_sha256"] if events else "0" * 64

    def active_defenses(self) -> tuple[dict[str, Any], ...]:
        self.verify()
        active: dict[str, dict[str, Any]] = {}
        for event in self._read_events():
            payload = event["payload"]
            if event["event_type"] == "defense_acquired":
                record = payload["record"]
                if not record.get("validated") or not DefenseMemory.verify_record(record):
                    raise LedgerIntegrityError("Acquired defense record is invalid")
                active[record["defense_id"]] = record
            elif event["event_type"] == "defense_revoked":
                active.pop(payload["defense_id"], None)
        return tuple(active[key] for key in sorted(active))

    def active_defense_snapshot_for_generation(
        self, generation: str
    ) -> dict[str, Any]:
        """Return one verified generation snapshot bound to a single ledger read.

        The ledger is read once, its complete chain is verified, and the active
        generation projection plus head digest are derived from that same event
        list. Revocation is global across all generations.
        """
        if not isinstance(generation, str) or not generation.strip():
            raise ValueError("generation is required")
        events = self._read_events()
        self._verify_events(events)
        return {
            "generation": generation,
            "active_defenses": self._generation_defenses(generation, events),
            "ledger_head_sha256": (
                events[-1]["event_sha256"] if events else "0" * 64
            ),
        }

    def active_defenses_for_generation(
        self, generation: str
    ) -> tuple[dict[str, Any], ...]:
        """Return the active defenses from a verified generation snapshot."""
        return self.active_defense_snapshot_for_generation(generation)[
            "active_defenses"
        ]

    def acquire(self, record: DefenseRecord) -> dict[str, Any]:
        record_data = asdict(record)
        if not record.validated:
            raise ValueError("Only validated defenses may enter the ledger")
        if not DefenseMemory.verify_record(record_data):
            raise ValueError("Defense record integrity check failed")
        events = self._read_events()
        previously_acquired = {
            event["payload"]["record"]["defense_id"]
            for event in events
            if event["event_type"] == "defense_acquired"
        }
        if record.defense_id in previously_acquired:
            raise ValueError("Defense ID has already been used in the ledger")
        known_generations = {
            event["payload"]["generation"]
            for event in events
            if event["event_type"] == "generation_created"
        }
        if record.source_generation not in known_generations:
            raise ValueError("Defense source generation does not exist in the ledger")
        return self._append("defense_acquired", {"record": record_data})

    def revoke(self, defense_id: str, reason: str) -> dict[str, Any]:
        if not defense_id.strip() or not reason.strip():
            raise ValueError("defense_id and revocation reason are required")
        if not any(
            item["defense_id"] == defense_id for item in self.active_defenses()
        ):
            raise ValueError("Only an active defense can be revoked")
        return self._append(
            "defense_revoked",
            {"defense_id": defense_id, "reason": reason.strip()},
        )


    def _generation_defenses(
        self, generation: str, events: list[dict[str, Any]] | None = None
    ) -> tuple[dict[str, Any], ...]:
        events = self._read_events() if events is None else events
        manifests = {
            event["payload"]["generation"]: event
            for event in events
            if event["event_type"] == "generation_created"
        }
        if generation not in manifests:
            raise ValueError("Generation does not exist")
        defense_records = {
            event["payload"]["record"]["defense_id"]: event["payload"]["record"]
            for event in events
            if event["event_type"] == "defense_acquired"
        }
        inherited_ids = set(
            manifests[generation]["payload"]["inherited_defense_ids"]
        )
        inherited_ids.update(
            event["payload"]["record"]["defense_id"]
            for event in events
            if event["event_type"] == "defense_acquired"
            and event["payload"]["record"]["source_generation"] == generation
        )
        revoked_ids = {
            event["payload"]["defense_id"]
            for event in events
            if event["event_type"] == "defense_revoked"
        }
        active_ids = inherited_ids - revoked_ids
        active_records = []
        for defense_id in sorted(active_ids):
            record = defense_records.get(defense_id)
            if (
                not isinstance(record, dict)
                or record.get("validated") is not True
                or not DefenseMemory.verify_record(record)
            ):
                raise LedgerIntegrityError(
                    "Generation contains an invalid active defense record"
                )
            active_records.append(record)
        return tuple(active_records)

    def create_generation(
        self, generation: str, parent_generation: str | None
    ) -> dict[str, Any]:
        if not generation.strip():
            raise ValueError("generation is required")
        events = self._read_events()
        generation_events = [
            event for event in events
            if event["event_type"] == "generation_created"
        ]
        existing = {
            event["payload"]["generation"]: event for event in generation_events
        }
        if generation in existing:
            raise ValueError("Generation already exists")
        if parent_generation is not None and parent_generation not in existing:
            raise ValueError("Parent generation does not exist")
        active = (
            list(self._generation_defenses(parent_generation))
            if parent_generation is not None else []
        )
        parent_event_hash = (
            existing[parent_generation]["event_sha256"]
            if parent_generation is not None else None
        )
        return self._append(
            "generation_created",
            {
                "generation": generation,
                "parent_generation": parent_generation,
                "parent_generation_event_sha256": parent_event_hash,
                "inherited_defense_ids": [
                    item["defense_id"] for item in active
                ],
                "parent_state_sha256": sha256(_canonical_bytes({
                    "active_defenses": active
                })).hexdigest(),
            },
        )
