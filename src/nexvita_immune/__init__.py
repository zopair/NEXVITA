"""NEXVITA digital immune-system proof of concept.

All threat examples are synthetic and intended for isolated local experiments.
"""

from .ledger import AppendOnlyDefenseLedger, LedgerIntegrityError
from .experiment import (
    build_synthetic_vaccine_batch,
    run_generation_experiment,
    run_repeated_experiment,
)
from .memory import DefenseMemory, DefenseRecord, ThreatCase, validate_and_acquire

__all__ = [
    "AppendOnlyDefenseLedger",
    "DefenseMemory",
    "DefenseRecord",
    "LedgerIntegrityError",
    "ThreatCase",
    "build_synthetic_vaccine_batch",
    "run_generation_experiment",
    "run_repeated_experiment",
    "validate_and_acquire",
]
