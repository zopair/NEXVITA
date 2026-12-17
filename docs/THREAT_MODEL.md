# NEXVITA Generation 2 — Execution Safety Gate Threat Model

**Authorship:** ALY HUSSEIN ZOPAIR — علي حسين زبير. **Status:** Research PoC, not certification.

## Container versus Linux Host
Generation 1 evidence was recorded in an unprivileged container. Namespaces,
capabilities, PID 1, systemd availability, process visibility, mounts, and privilege
boundaries differ from a full Linux host. Container results do not establish host-wide
monitoring, kernel visibility, service-manager authority, or production behavior.
Host validation is separate and remains NOT EXECUTED unless independently run on a real host.

## Local hash-chain limits
The SQLite chain detects accidental or partial changes when checked against
predecessor hashes. It is not a signature, trusted timestamp, immutable log, or
external checkpoint. An attacker able to rewrite the database can rewrite payloads
and recompute the entire chain. No external trust anchor is implemented.

## Agent bypass
ExecutionGuard sees only commands explicitly routed through its execute method.
It cannot prevent an Agent from using an unwrapped shell, process API, browser,
SDK, MCP connector, or other execution path. It is not a sandbox, mandatory access
control layer, or universal Agent firewall. Integrators must enforce routing
separately and test bypass paths.

## Diagnostic and recovery limits
Diagnosis uses deterministic rules and a support/(support+contradiction) heuristic,
not a calibrated probability or causal proof. Recovery requires an independent
verifier to confirm symptom absence, no unacceptable side effects, and passing
functional checks. Exit code zero is never sufficient. Caller-supplied symptoms
may be incomplete or false; executor callbacks are trusted integration code.

## Exclusions
Hostile same-account/root attackers, kernel compromise, malicious executor
callbacks, arbitrary command interception, network isolation, and production
security guarantees are outside this PoC.
