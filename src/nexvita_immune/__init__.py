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
from .runtime_baseline import (
    GoldenBaseline,
    RuntimeIntegrityError,
    ScopePathError,
    build_golden_baseline,
    load_baseline_manifest,
    write_baseline_manifest,
)
from .runtime_healing import RecoveryResult, restore_from_clean_copy
from .runtime_immunity import (
    CycleOutcome,
    ImmunityReportError,
    assert_immunity_report,
    build_immunity_report,
    run_integrity_cycle,
    validate_immunity_report,
)
from .runtime_monitor import Finding, IntegrityScan, scan_integrity
from .runtime_quarantine import QuarantineRecord, QuarantineVault
from .balance import BalanceAssessmentError, evaluate_intelligence_immunity_balance

__all__ = [
    "AppendOnlyDefenseLedger",
    "BalanceAssessmentError",
    "CycleOutcome",
    "DefenseMemory",
    "DefenseRecord",
    "Finding",
    "GoldenBaseline",
    "ImmunityReportError",
    "IntegrityScan",
    "LedgerIntegrityError",
    "QuarantineRecord",
    "QuarantineVault",
    "RecoveryResult",
    "RuntimeIntegrityError",
    "ScopePathError",
    "ThreatCase",
    "assess_capability_readiness",
    "assert_immunity_report",
    "build_golden_baseline",
    "build_immunity_report",
    "build_synthetic_vaccine_batch",
    "evaluate_intelligence_immunity_balance",
    "load_baseline_manifest",
    "restore_from_clean_copy",
    "run_generation_experiment",
    "run_integrity_cycle",
    "run_repeated_experiment",
    "scan_integrity",
    "validate_and_acquire",
    "validate_immunity_report",
    "write_baseline_manifest",
]
