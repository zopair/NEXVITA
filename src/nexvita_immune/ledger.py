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
        generations: dict[str, dict[str, Any]] = {}
        inherited_by_generation: dict[str, set[str]] = {}
        owned_by_generation: dict[str, set[str]] = {}
        acquired_records: dict[str, dict[str, Any]] = {}
        revoked_ids: set[str] = set()
        defense_fields = {
            "defense_id",
            "threat_family",
            "indicator",
            "evidence_case_ids",
            "threat_cases",
            "benign_cases",
            "false_positive_rate",
            "validated",
            "source_generation",
            "schema_version",
            "sha256",
        }

        for expected_sequence, event in enumerate(events, start=1):
            if not isinstance(event, dict) or set(event) != {
                "sequence",
                "event_type",
                "payload",
                "previous_event_sha256",
                "event_sha256",
            }:
                raise LedgerIntegrityError("Ledger event shape is invalid")
            sequence = event.get("sequence")
            if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence != expected_sequence:
                raise LedgerIntegrityError("Ledger sequence is invalid")
            if event.get("previous_event_sha256") != previous_hash:
                raise LedgerIntegrityError("Ledger hash-chain link is invalid")
            supplied_hash = event.get("event_sha256")
            if not isinstance(supplied_hash, str) or cls._event_digest(event) != supplied_hash:
                raise LedgerIntegrityError("Ledger event integrity check failed")

            event_type = event.get("event_type")
            payload = event.get("payload")
            if not isinstance(payload, dict):
                raise LedgerIntegrityError("Ledger event payload is invalid")

            if event_type == "generation_created":
                if set(payload) != {
                    "generation",
                    "parent_generation",
                    "parent_generation_event_sha256",
                    "inherited_defense_ids",
                    "parent_state_sha256",
                }:
                    raise LedgerIntegrityError("Generation event payload is invalid")
                generation = payload.get("generation")
                parent = payload.get("parent_generation")
                inherited_ids = payload.get("inherited_defense_ids")
                if (
                    not isinstance(generation, str)
                    or not generation.strip()
                    or generation in generations
                    or (parent is not None and (not isinstance(parent, str) or parent not in generations))
                    or not isinstance(inherited_ids, list)
                    or any(not isinstance(item, str) or not item.strip() for item in inherited_ids)
                    or len(inherited_ids) != len(set(inherited_ids))
                ):
                    raise LedgerIntegrityError("Generation identity or inheritance is invalid")

                if parent is None:
                    expected_ids: list[str] = []
                    expected_parent_hash = None
                    expected_records: list[dict[str, Any]] = []
                else:
                    expected_parent_hash = generations[parent]["event_sha256"]
                    parent_ids = (
                        inherited_by_generation[parent]
                        | owned_by_generation[parent]
                    ) - revoked_ids
                    expected_ids = sorted(parent_ids)
                    expected_records = [
                        acquired_records[item] for item in expected_ids
                    ]

                if payload.get("parent_generation_event_sha256") != expected_parent_hash:
                    raise LedgerIntegrityError("Generation parent reference is invalid")
                if inherited_ids != expected_ids:
                    raise LedgerIntegrityError("Generation inheritance does not match parent state")
                expected_state_hash = sha256(_canonical_bytes({
                    "active_defenses": expected_records
                })).hexdigest()
                if payload.get("parent_state_sha256") != expected_state_hash:
                    raise LedgerIntegrityError("Generation parent state digest is invalid")

                generations[generation] = event
                inherited_by_generation[generation] = set(inherited_ids)
                owned_by_generation[generation] = set()

            elif event_type == "defense_acquired":
                if set(payload) != {"record"}:
                    raise LedgerIntegrityError("Defense acquisition payload is invalid")
                record = payload.get("record")
                if not isinstance(record, dict) or set(record) != defense_fields:
                    raise LedgerIntegrityError("Acquired defense record shape is invalid")
                defense_id = record.get("defense_id")
                source_generation = record.get("source_generation")
                if (
                    not isinstance(defense_id, str)
                    or not defense_id.strip()
                    or defense_id in acquired_records
                    or not isinstance(source_generation, str)
                    or source_generation not in generations
                    or record.get("validated") is not True
                    or not DefenseMemory.verify_record(record)
                ):
                    raise LedgerIntegrityError("Acquired defense record is invalid")
                acquired_records[defense_id] = record
                owned_by_generation[source_generation].add(defense_id)

            elif event_type == "defense_revoked":
                if set(payload) != {"defense_id", "reason"}:
                    raise LedgerIntegrityError("Defense revocation payload is invalid")
                defense_id = payload.get("defense_id")
                reason = payload.get("reason")
                if (
                    not isinstance(defense_id, str)
                    or defense_id not in acquired_records
                    or defense_id in revoked_ids
                    or not isinstance(reason, str)
                    or not reason.strip()
                ):
                    raise LedgerIntegrityError("Defense revocation reference is invalid")
                revoked_ids.add(defense_id)

            else:
                raise LedgerIntegrityError("Ledger event type is not recognized")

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
