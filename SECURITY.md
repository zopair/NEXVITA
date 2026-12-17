# Security policy

NEXVITA is a research proof of concept. The security model it actually implements, and the limits of that model, are in [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md). Read that file before reporting or relying on anything here.

## Reporting a vulnerability

Report privately through GitHub: open the repository's **Security** tab and use **Report a vulnerability** to start a private advisory. Please do not open a public issue for a suspected vulnerability.

Include what you did, what you expected, what happened, the commit SHA you tested, and a minimal reproduction if you have one. If your report concerns the evidence vault, say whether `verify_chain()` still returned `True` after the behaviour you observed.

This is an unfunded research project. There is no bug bounty, no paid programme and no response-time guarantee. Reports are handled on a best-effort basis by the maintainer.

## In scope

- The Generation 2 gate code in `src/nexvita/` (diagnosis, decision, verifier, evidence vault, agent wrapper, abstention event).
- A way to make the gate return `EXECUTE_LEAST_DESTRUCTIVE` for a request that does not satisfy its own stated conditions.
- A way to record a `RECOVERED` verification that lacks symptom absence, side-effect absence or a passing functional check.
- A way to make `verify_chain()` accept a chain whose payload, predecessor hash or digest was altered.
- Command parsing in `ExecutionGuard.execute` that lets a routed command run something other than the exact `systemctl restart <service>` shape.
- Committed credentials or personal data.

## Out of scope

These are documented limitations, not vulnerabilities. They are explained in [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md):

- An agent that executes through any path not routed through `ExecutionGuard`: another shell, an SDK, a browser, an MCP connector or a process API. The wrapper cannot intercept those and does not claim to.
- Host-level compromise, root or same-account attackers, kernel compromise and malicious integrator callbacks.
- Treating the local SQLite hash chain as a signature, a trusted timestamp, an immutable log or an external trust anchor.
- The synthetic benchmark rates in `reports/` being unrepresentative of production. They are described as synthetic in every place they appear.
- Security of the separate AEGIS project, which is out of scope for this repository.
