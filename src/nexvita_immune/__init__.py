"""NEXVITA digital immune-system proof of concept.

All threat examples are synthetic and intended for isolated local experiments.
"""

from .ledger import AppendOnlyDefenseLedger, LedgerIntegrityError
from .memory import DefenseMemory, DefenseRecord, ThreatCase, validate_and_acquire

__all__ = [
    "AppendOnlyDefenseLedger",
    "DefenseMemory",
    "DefenseRecord",
    "LedgerIntegrityError",
    "ThreatCase",
    "validate_and_acquire",
]
