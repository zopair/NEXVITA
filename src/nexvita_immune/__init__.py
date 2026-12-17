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
from .linux_env import EnvironmentFacts, collect_environment
from .runtime_agent import SyntheticAgent, health_check as agent_health_check
from .runtime_health import Heartbeat, HealthResult, observe_health, run_external_health_check
from .runtime_process_immunity import (
    ImmunityCycleResult,
    detect_runtime_faults,
    run_runtime_immunity_cycle,
)
from .runtime_report import build_run_report, validate_run_report, write_run_report
from .runtime_scenarios import inject_fault, run_all_scenarios, run_scenario
from .runtime_supervisor import (
    AgentSpec,
    ProcessIdentity,
    ProcessSupervisor,
    RestartGuard,
    RestartPolicy,
)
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
    "AgentSpec",
    "EnvironmentFacts",
    "HealthResult",
    "Heartbeat",
    "ImmunityCycleResult",
    "ProcessIdentity",
    "ProcessSupervisor",
    "RestartGuard",
    "RestartPolicy",
    "SyntheticAgent",
    "agent_health_check",
    "assess_capability_readiness",
    "build_run_report",
    "collect_environment",
    "detect_runtime_faults",
    "inject_fault",
    "observe_health",
    "run_all_scenarios",
    "run_external_health_check",
    "run_runtime_immunity_cycle",
    "run_scenario",
    "validate_run_report",
    "write_run_report",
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
