"""Evidence-gated defensive memory for synthetic PoC experiments.

This is a deterministic rule-based simulator, not an ML detector or production
security control. It never inspects external systems or executes remediation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from typing import Iterable


@dataclass(frozen=True)
class ThreatCase:
    case_id: str
    family: str
    label: str  # "malicious" or "benign"
    signal: str


@dataclass(frozen=True)
class DefenseRecord:
    defense_id: str
    threat_family: str
    indicator: str
    evidence_case_ids: tuple[str, ...]
    threat_cases: int
    benign_cases: int
    false_positive_rate: float
    validated: bool
    source_generation: str
    schema_version: str
    sha256: str


class DefenseMemory:
    """Append-only in-memory ledger with hash verification and inheritance."""

    def __init__(self, generation: str = "A", defenses: Iterable[DefenseRecord] = ()):
        self.generation = generation
        self._defenses = tuple(defenses)

    @property
    def defenses(self) -> tuple[DefenseRecord, ...]:
        return self._defenses

    def acquire(self, record: DefenseRecord) -> None:
        if not record.validated:
            raise ValueError("Only independently validated defenses may be acquired")
        if not self.verify_record(asdict(record)):
            raise ValueError("Defense record integrity check failed")
        if any(item.defense_id == record.defense_id for item in self._defenses):
            raise ValueError("Duplicate defense_id")
        self._defenses = self._defenses + (record,)

    def inherit(self, generation: str) -> "DefenseMemory":
        inherited = tuple(
            item for item in self._defenses
            if item.validated and self.verify_record(asdict(item))
        )
        return DefenseMemory(generation=generation, defenses=inherited)

    def detect(self, case: ThreatCase) -> bool:
        return any(
            defense.validated
            and defense.threat_family == case.family
            and defense.indicator in case.signal
            and self.verify_record(asdict(defense))
            for defense in self._defenses
        )

    def export_records(self) -> list[dict]:
        return [asdict(item) for item in self._defenses]

    @staticmethod
    def _payload(record: dict) -> dict:
        return {key: value for key, value in record.items() if key != "sha256"}

    @classmethod
    def verify_record(cls, record: dict) -> bool:
        supplied = record.get("sha256")
        if not isinstance(supplied, str):
            return False
        canonical = json.dumps(
            cls._payload(record), sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return sha256(canonical).hexdigest() == supplied


def validate_and_acquire(
    memory: DefenseMemory,
    defense_id: str,
    threat_family: str,
    indicator: str,
    evidence_cases: Iterable[ThreatCase],
    minimum_threat_cases: int = 2,
    maximum_false_positive_rate: float = 0.0,
    minimum_benign_cases: int = 2,
) -> DefenseRecord:
    """Validate a candidate against supplied synthetic cases before admission.

    The validator requires enough matching malicious examples and measures
    false positives among benign cases. It is deliberately conservative.
    """
    cases = tuple(evidence_cases)
    if isinstance(minimum_threat_cases, bool) or not isinstance(minimum_threat_cases, int) or minimum_threat_cases < 1:
        raise ValueError("minimum_threat_cases must be a positive integer")
    if isinstance(minimum_benign_cases, bool) or not isinstance(minimum_benign_cases, int) or minimum_benign_cases < 1:
        raise ValueError("minimum_benign_cases must be a positive integer")
    if not 0.0 <= maximum_false_positive_rate <= 1.0:
        raise ValueError("maximum_false_positive_rate must be between 0 and 1")
    if not defense_id.strip() or not threat_family.strip() or not indicator:
        raise ValueError("defense_id, threat_family, and indicator are required")
    if len({case.case_id for case in cases}) != len(cases):
        raise ValueError("Evidence case IDs must be unique")

    malicious = [
        case for case in cases
        if case.label == "malicious" and case.family == threat_family
    ]
    benign = [case for case in cases if case.label == "benign" and case.family == threat_family]
    if any(case.label not in {"malicious", "benign"} for case in cases):
        raise ValueError("Case labels must be malicious or benign")

    true_matches = sum(indicator in case.signal for case in malicious)
    false_matches = sum(indicator in case.signal for case in benign)
    false_positive_rate = false_matches / len(benign) if benign else 1.0
    validated = (
        len(malicious) >= minimum_threat_cases
        and len(benign) >= minimum_benign_cases
        and true_matches == len(malicious)
        and false_positive_rate <= maximum_false_positive_rate
    )

    payload = {
        "defense_id": defense_id,
        "threat_family": threat_family,
        "indicator": indicator,
        "evidence_case_ids": tuple(case.case_id for case in cases),
        "threat_cases": len(malicious),
        "benign_cases": len(benign),
        "false_positive_rate": false_positive_rate,
        "validated": validated,
        "source_generation": memory.generation,
        "schema_version": "1.1",
    }
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    record = DefenseRecord(**payload, sha256=sha256(canonical).hexdigest())

    if validated:
        memory.acquire(record)
    return record
