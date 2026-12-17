from nexvita import ExecutionGuard
guard = ExecutionGuard(":memory:")  # no executor injected: this run is advisory only
ctx = {"service": "api", "symptoms": {"component": "api", "signal": "latency_ms", "observed": 180, "baseline": 100, "sample_count": 3}, "authorized": True, "reversible": True, "side_effect_risk": 0.1}
result = guard.execute("systemctl restart api", ctx)
print(result.decision, result.reason, result.executed)
