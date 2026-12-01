"""Coordinate validated GDM inheritance with synthetic organ replacement.

This adapter composes the canonical immune memory verifier, healthcare transplant
simulation, and immutable healthcare history. It performs no live side effects.
"""
from __future__ import annotations

from hashlib import sha256
import json
from typing import Any

from nexvita_healthcare.history import (
    HealthcareHistoryError,
    append_history_event,
    verify_history_snapshot,
)
from nexvita_healthcare.simulation import simulate_organ_transplant
from nexvita_immune.ledger import AppendOnlyDefenseLedger, LedgerIntegrityError
from nexvita_immune.memory import DefenseMemory


class ImmuneRecoveryError(ValueError):
    """Raised when immune readiness or recovery evidence is insufficient."""


_DEFENSE_FIELDS = {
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


def _canonical_digest(payload: Any) -> str:
    try:
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ImmuneRecoveryError("Immune recovery payload must be JSON-compatible") from exc
    return sha256(encoded).hexdigest()


def _validated_defense_snapshot(
    defense_records: list[dict[str, Any]],
    required_threat_families: list[str],
) -> tuple[list[dict[str, Any]], list[str], str]:
    if not isinstance(required_threat_families, list) or not required_threat_families:
        raise ImmuneRecoveryError("At least one required threat family must be declared")
    if any(
        not isinstance(item, str) or not item.strip() or item != item.strip()
        for item in required_threat_families
    ):
        raise ImmuneRecoveryError("Required threat families must be non-empty trimmed strings")
    if len(set(required_threat_families)) != len(required_threat_families):
        raise ImmuneRecoveryError("Required threat families must be unique")

    if not isinstance(defense_records, list) or not defense_records:
        raise ImmuneRecoveryError("A non-empty active GDM defense snapshot is required")

    records = []
    defense_ids = set()
    covered_families = set()
    for record in defense_records:
        if not isinstance(record, dict) or set(record) != _DEFENSE_FIELDS:
            raise ImmuneRecoveryError("Defense record does not match the canonical GDM record shape")
        defense_id = record.get("defense_id")
        family = record.get("threat_family")
        if (
            not isinstance(defense_id, str)
            or not defense_id.strip()
            or not isinstance(family, str)
            or not family.strip()
        ):
            raise ImmuneRecoveryError("Defense identity and threat family are required")
        if defense_id in defense_ids:
            raise ImmuneRecoveryError("Duplicate defense IDs are not allowed")
        defense_ids.add(defense_id)
        if record.get("validated") is not True:
            raise ImmuneRecoveryError("Only validated GDM defenses may be inherited")
        if not DefenseMemory.verify_record(record):
            raise ImmuneRecoveryError("GDM defense record integrity verification failed")
        records.append(dict(record))
        covered_families.add(family)

    missing = sorted(set(required_threat_families) - covered_families)
    if missing:
        raise ImmuneRecoveryError(
            "GDM is not ready; missing required threat families: " + ", ".join(missing)
        )

    records.sort(key=lambda item: item["defense_id"])
    required = sorted(required_threat_families)
    snapshot_digest = _canonical_digest(records)
    return records, required, snapshot_digest


def simulate_immune_governed_transplant(
    failed_component: dict[str, Any],
    replacement: dict[str, Any],
    defense_records: list[dict[str, Any]],
    required_threat_families: list[str],
    history_snapshot: dict[str, Any],
    *,
    event_id: str,
    occurred_at_utc: str,
    isolated: bool,
    evidence_preserved: bool,
    state_migration_compatible: bool,
    cutover_passes: bool,
    gdm_generation: str | None = None,
    gdm_ledger_head_sha256: str | None = None,
) -> dict[str, Any]:
    """Simulate transplant only after GDM readiness, then append its history event.

    defense_records must be the active records supplied by the canonical GDM
    owner (for example, AppendOnlyDefenseLedger.active_defenses()). This adapter
    verifies shape, validated flag, digest, uniqueness, and family coverage. It
    cannot independently establish revocation status or authenticate the caller.
    """
    if (gdm_generation is None) != (gdm_ledger_head_sha256 is None):
        raise ImmuneRecoveryError("GDM generation and ledger head digest must be supplied together")
    if gdm_generation is not None and (
        not gdm_generation.strip()
        or not isinstance(gdm_ledger_head_sha256, str)
        or len(gdm_ledger_head_sha256) != 64
        or any(char not in "0123456789abcdef" for char in gdm_ledger_head_sha256)
    ):
        raise ImmuneRecoveryError("GDM ledger provenance metadata is invalid")

    if not verify_history_snapshot(history_snapshot):
        raise ImmuneRecoveryError("A valid prior medical history snapshot is required")

    records, required_families, memory_digest = _validated_defense_snapshot(
        defense_records, required_threat_families
    )

    transplant = simulate_organ_transplant(
        failed_component,
        replacement,
        isolated=isolated,
        evidence_preserved=evidence_preserved,
        state_migration_compatible=state_migration_compatible,
        cutover_passes=cutover_passes,
    )

    receipt_payload = {
        "schema_version": "1.0",
        "failed_component_id": transplant["failed_component_id"],
        "replacement_component_id": transplant["replacement_component_id"],
        "status": transplant["status"],
        "immune_gate_status": "passed",
        "required_threat_families": required_families,
        "inherited_defense_ids": [item["defense_id"] for item in records],
        "defense_memory_sha256": memory_digest,
        "defense_memory_snapshot": records,
        "transplant_receipt_sha256": transplant["receipt_sha256"],
        "old_component_trust": transplant["old_component_trust"],
        "replacement_active": transplant["replacement_active"],
        "state_migrated": transplant["state_migrated"],
        "service_state": transplant["service_state"],
        "evidence_preserved": transplant["evidence_preserved"],
        "rollback_performed": transplant["rollback_performed"],
        "side_effects_performed": False,
    }
    if gdm_generation is not None:
        receipt_payload["gdm_generation"] = gdm_generation
        receipt_payload["gdm_ledger_head_sha256"] = gdm_ledger_head_sha256

    receipt = dict(receipt_payload)
    receipt["receipt_sha256"] = _canonical_digest(receipt_payload)

    outcome = (
        f"{transplant['status']};immune_gate=passed;"
        f"gdm_sha256={memory_digest};receipt_sha256={receipt['receipt_sha256']}"
    )
    try:
        next_history = append_history_event(
            history_snapshot,
            {
                "event_id": event_id,
                "event_type": "transplant",
                "component_id": transplant["failed_component_id"],
                "occurred_at_utc": occurred_at_utc,
                "source_record_sha256": receipt["receipt_sha256"],
                "outcome": outcome,
            },
        )
    except HealthcareHistoryError as exc:
        raise ImmuneRecoveryError(f"Unable to append transplant history: {exc}") from exc

    return {
        "transplant_receipt": receipt,
        "history_snapshot": next_history,
    }


def simulate_immune_governed_transplant_from_ledger(
    ledger: AppendOnlyDefenseLedger,
    generation: str,
    failed_component: dict[str, Any],
    replacement: dict[str, Any],
    required_threat_families: list[str],
    history_snapshot: dict[str, Any],
    *,
    event_id: str,
    occurred_at_utc: str,
    isolated: bool,
    evidence_preserved: bool,
    state_migration_compatible: bool,
    cutover_passes: bool,
) -> dict[str, Any]:
    """Run the transplant gate from a verified, generation-scoped GDM ledger view.

    Unlike the record-list adapter, this entry point derives its defense set
    from the canonical append-only ledger. Ledger integrity failures and
    unknown generations fail closed before any transplant simulation begins.
    Revoked defenses are excluded by the ledger's replay logic.
    """
    if not isinstance(ledger, AppendOnlyDefenseLedger):
        raise ImmuneRecoveryError("A canonical AppendOnlyDefenseLedger is required")
    try:
        snapshot = ledger.active_defense_snapshot_for_generation(generation)
        active_records = list(snapshot["active_defenses"])
        ledger_head_sha256 = snapshot["ledger_head_sha256"]
    except (LedgerIntegrityError, ValueError) as exc:
        raise ImmuneRecoveryError(
            f"Unable to obtain verified active GDM generation snapshot: {exc}"
        ) from exc

    return simulate_immune_governed_transplant(
        failed_component,
        replacement,
        active_records,
        required_threat_families,
        history_snapshot,
        event_id=event_id,
        occurred_at_utc=occurred_at_utc,
        isolated=isolated,
        evidence_preserved=evidence_preserved,
        state_migration_compatible=state_migration_compatible,
        cutover_passes=cutover_passes,
        gdm_generation=generation,
        gdm_ledger_head_sha256=ledger_head_sha256,
    )
