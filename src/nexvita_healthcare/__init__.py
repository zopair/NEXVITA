"""Synthetic digital healthcare and recovery PoC."""

from .history import (
    HealthcareHistoryError,
    append_history_event,
    build_history_snapshot,
    verify_history_snapshot,
)
from .simulation import (
    HealthcareSimulationError,
    diagnose_component,
    plan_recovery,
    simulate_organ_transplant,
    simulate_recovery,
)

__all__ = [
    "HealthcareHistoryError",
    "HealthcareSimulationError",
    "append_history_event",
    "build_history_snapshot",
    "diagnose_component",
    "plan_recovery",
    "simulate_organ_transplant",
    "simulate_recovery",
    "verify_history_snapshot",
]
