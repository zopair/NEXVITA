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
from .maturity import assess_capability_readiness
from .balance import BalanceAssessmentError, evaluate_intelligence_immunity_balance

__all__ = [
    "AppendOnlyDefenseLedger",
    "BalanceAssessmentError",
    "DefenseMemory",
    "DefenseRecord",
    "LedgerIntegrityError",
    "ThreatCase",
    "assess_capability_readiness",
    "evaluate_intelligence_immunity_balance",
    "build_synthetic_vaccine_batch",
    "run_generation_experiment",
    "run_repeated_experiment",
    "validate_and_acquire",
]
