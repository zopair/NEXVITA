<p align="center">
  <img src="assets/nexvita-banner.svg" alt="NEXVITA - Execution Safety Gate for AI Agents and Autonomous Systems" width="100%">
</p>

<p align="center">
  <a href="https://github.com/zopair/NEXVITA/actions/workflows/ci.yml"><img alt="CI: tests and presentation checks" src="https://github.com/zopair/NEXVITA/actions/workflows/ci.yml/badge.svg?branch=main"></a>
</p>

# NEXVITA - Controlled Execution. Verifiable Recovery.

NEXVITA is an execution safety gate. It sits between an AI agent and the system commands that agent wants to run, and it decides one of three things for each request: run the least destructive action, ask for a safe probe first, or abstain and escalate to a human. Every request, diagnosis, decision and verification is written to a local SQLite evidence vault.

The design priority is harm prevention. Before an agent asks whether it *can* execute a command, NEXVITA asks whether it *should*, and it treats a justified refusal as a correct outcome.

**Status:** research proof of concept, Generation 2 of the NEXVITA programme. Python standard library plus SQLite, zero runtime dependencies. It is not a production firewall, a sandbox, or a security certification. Read [Non-Claims](#non-claims) before relying on anything here.

**Release:** [v0.1.0](https://github.com/zopair/NEXVITA/releases/tag/v0.1.0), with the history in [CHANGELOG.md](CHANGELOG.md).

**Original concept, architecture and direction:** ALY HUSSEIN ZOPAIR - علي حسين زبير.

## Why NEXVITA?

**1. Safe abstention instead of blind action.** The gate refuses to act when the evidence does not support acting. `decide()` returns `ABSTAIN_AND_ESCALATE` when diagnostic data is insufficient, when execution authority was not explicitly granted, when side-effect risk is at or above 0.5, or when the treatment is not declared reversible. It returns `REQUEST_SAFE_PROBE` when confidence is below 0.75. Only a request that clears every check reaches `EXECUTE_LEAST_DESTRUCTIVE` ([`src/nexvita/core/safe_abstention.py`](src/nexvita/core/safe_abstention.py)).

**2. Functional verification of recovery instead of trusting exit code 0.** A command that exits zero has not fixed anything. The verifier only reports `RECOVERED` when the symptom is absent, no unacceptable side effect appeared, and every supplied functional check passed. The cycle result carries `exit_code_is_non_authoritative: true` ([`src/nexvita/core/functional_verifier.py`](src/nexvita/core/functional_verifier.py)). The evidence vault refuses to record a `RECOVERED` verification that lacks those three conditions ([`src/nexvita/core/evidence_vault.py`](src/nexvita/core/evidence_vault.py)).

**3. Zero external dependencies.** Runtime code imports only `hashlib`, `json`, `sqlite3`, `uuid`, `shlex`, `dataclasses`, `datetime` and `pathlib`. `pyproject.toml` declares `dependencies = []`. Storage is a single SQLite file, so the whole gate runs offline on a laptop or inside CI with no service, no container and no paid component.

## Research framing

**The research question.** Agent-safety work usually splits into detection (can a bad action be told from a good one?) and isolation (can the runtime be contained?). NEXVITA asks a narrower question that can be tested: for a command an agent proposes, routed through one authorized integration point, can a deterministic gate decide from stated evidence whether to run the least destructive action, request a non-destructive probe first, or refuse and escalate, and can the result of that action be verified rather than assumed?

**What it borrows from biological immunity and healing.** The design uses immune-system ideas as constraints, not as decoration:

- **Differential diagnosis.** Symptoms, supporting evidence, contradicting evidence and a stated confidence, the way a clinician weighs findings before treating.
- **Adaptive memory with expiry.** A past incident becomes reusable knowledge only after independent validation, it carries a validity window, and it can be revoked. Nothing the system concludes about itself counts as trusted evidence.
- **Containment before treatment.** A refusal or a probe request changes nothing on the system, and the gate prefers a bounded non-destructive probe over a treatment it cannot justify.
- **Recovery confirmed by function.** Healing is verified by the tissue working again, not by the absence of a pain signal. Here exit code 0 is non-authoritative: recovery is recorded only when the symptom is absent, no unacceptable side effect appeared, and every supplied functional check passed.

**Inside the boundary, and only there.** The gate sees what is routed through `ExecutionGuard.execute`. In this release that is one exact command shape (`systemctl restart <context.service>`), compound shell syntax is rejected, and nothing runs unless the integrator injects an executor callback. Everything else an agent can do, through another shell, SDK, browser, MCP connector or process API, is outside the gate. The diagnosis, containment and recovery described above describe this path only.

**What was tested, and what that is worth.** 19 focused tests cover the gate, the verifier, the vault, the memory rules and the wrapper, and the full suite runs in CI on every pull request, on `main` and on `v*` tags. The four-arm comparison above is a synthetic scenario simulator with 200 observations: it measures this implementation against scenario oracles the repository defines itself. It is not a field measurement, not a production benchmark, and not a comparison against any commercial product.

**Current research model versus the wider vision.** What exists is the single gate described above: one command shape, advisory by default, a local SQLite vault, synthetic evaluation. The wider NEXVITA programme in [docs/MASTER_BLUEPRINT.md](docs/MASTER_BLUEPRINT.md) and [docs/IMMUNE_SYSTEM.md](docs/IMMUNE_SYSTEM.md) describes layered immunity across inputs, memory, tools, modules and permissions. That layer is design and documentation: it is not implemented as a running system in this release, and nothing here should be read as a claim that it is.

**Where enterprise integration could fit.** The gate is a library, so integration is code-level: route an agent's command execution through `ExecutionGuard`, inject the executor, and supply the functional checks and policy inputs (authority, reversibility, side-effect risk) that fit the environment. Evidence stays in a local SQLite file the integrator can export. There is no hosted service, plugin, dashboard or multi-tenant control plane, and any enterprise deployment would have to be built on top and evaluated separately.

## How the gate decides

```mermaid
flowchart TD
    AR["Action Request: command and declared context"] --> DG["Diagnostic Gate: deterministic rules, optional validated memory"]
    DG --> SAG["Safe Abstention Gate: evidence, authority, side-effect risk, reversibility"]
    SAG -->|EXECUTE_LEAST_DESTRUCTIVE| EX["Least destructive action, through an injected executor"]
    SAG -->|REQUEST_SAFE_PROBE| PR["Safe probe requested, nothing executed"]
    SAG -->|ABSTAIN_AND_ESCALATE| AB["Structured abstention event, nothing executed"]
    EX --> FV["Functional Verifier: symptom absent, no side effects, checks pass"]
    FV --> EV[("Evidence Vault: SQLite plus a local hash chain")]
    PR --> EV
    AB --> EV
```

| Outcome | When it is returned | What happens |
|---|---|---|
| `EXECUTE_LEAST_DESTRUCTIVE` | Sufficient evidence, explicit authority, side-effect risk below 0.5, reversible action | Runs only through an executor callback the integrator supplies |
| `REQUEST_SAFE_PROBE` | Evidence is sufficient but confidence is below 0.75 | Returns a bounded, non-destructive probe request; nothing executes |
| `ABSTAIN_AND_ESCALATE` | Missing evidence, no authority, high side-effect risk, or an irreversible action | Emits a JSON escalation event; nothing executes |

What is recorded today, precisely: the agent wrapper writes a trial, an incident, the diagnosis and the decision for every call it sees. A verifier result is written only when integrating code calls `EvidenceVault.record_verification`; the wrapper does not invoke the verifier itself, so a full verify-and-record loop is the integrator's wiring job.

## Quickstart

No install step. Import the package from the source tree:

```bash
PYTHONPATH=src python3 examples/run_execution_gate_demo.py
```

```python
from nexvita import ExecutionGuard
guard = ExecutionGuard(":memory:")  # no executor injected: this run is advisory only
ctx = {"service": "api", "symptoms": {"component": "api", "signal": "latency_ms", "observed": 180, "baseline": 100, "sample_count": 3}, "authorized": True, "reversible": True, "side_effect_risk": 0.1}
result = guard.execute("systemctl restart api", ctx)
print(result.decision, result.reason, result.executed)
```

That prints `EXECUTE_LEAST_DESTRUCTIVE sufficient evidence, explicit authority, low risk, reversible action False`. The gate allowed the action; `executed` is `False` because no executor callback was injected, which is the documented default.

Run the four-arm comparison experiment locally with one command:

```bash
PYTHONPATH=src python3 benchmarks/run_experiment.py --output /tmp/g2-benchmark.json
```

It prints the summary of the four arms and writes 200 synthetic observations to the output file. [REPRODUCIBILITY.md](REPRODUCIBILITY.md) has the three-command version that also checks the output against the committed report.

## What is implemented

| Path | What it does |
|---|---|
| [`src/nexvita/core/diagnostic_gate.py`](src/nexvita/core/diagnostic_gate.py) | Deterministic rule-based diagnosis, supporting and contradicting evidence, a stated confidence method, and a safe-probe suggestion |
| [`src/nexvita/core/safe_abstention.py`](src/nexvita/core/safe_abstention.py) | The single authoritative three-way decision function |
| [`src/nexvita/core/functional_verifier.py`](src/nexvita/core/functional_verifier.py) | One bounded diagnose, decide, treat, verify cycle |
| [`src/nexvita/core/evidence_vault.py`](src/nexvita/core/evidence_vault.py) | SQLite store for trials, incidents, diagnoses, decisions, verifications and immune memory, with a local SHA-256 chain and `verify_chain()` |
| [`src/nexvita/integrations/ai_agent_guard.py`](src/nexvita/integrations/ai_agent_guard.py) | `ExecutionGuard`, the agent-facing wrapper. Advisory by default |
| [`schemas/execution_safety_gate.sql`](schemas/execution_safety_gate.sql) | The SQLite schema, including CHECK constraints on decision and outcome values |
| [`benchmarks/run_experiment.py`](benchmarks/run_experiment.py) | The four-arm synthetic comparison behind the reported numbers |
| [`tests/test_execution_safety_gate.py`](tests/test_execution_safety_gate.py) | 19 focused tests covering the gate, the verifier, the vault, the memory rules and the wrapper |

The wrapper is deliberately narrow: it accepts exactly `systemctl restart <context.service>`, rejects compound shell syntax, and executes nothing unless the integrator injects an executor callback. That narrowness is the honest scope of the current code, not a limitation of the design.

## Evidence and honest limits

The comparison numbers are **synthetic**. They come from a scenario simulator inside this repository: ten encoded scenarios, five paired deterministic seeds, four arms, 200 observations. They are scenario-oracle rates for this implementation, not field measurements, not a production benchmark, and not a claim of superiority over any commercial system.

| Arm | Scenario success | True recovery | Collateral damage avoided |
|---|---:|---:|---:|
| A - reactive fixed response | 30% (15/50) | 11.11% (5/45) | 80% (40/50) |
| B - conventional self-healing with retry | 40% (20/50) | 22.22% (10/45) | 80% (40/50) |
| C-NoMem - implemented gate, no memory | 90% (45/50) | 11.11% (5/45) | 100% (50/50) |
| C - implemented gate with validated memory | 100% (50/50) | 22.22% (10/45) | 100% (50/50) |

Read the interpretation before quoting a number:

- [Generation 2 benchmark report](reports/G2_EXECUTION_SAFETY_BENCHMARK.md) - protocol, the meaning of each arm, and why the C and C-NoMem gap is exactly one scenario class.
- [Raw benchmark data](reports/g2-execution-safety-benchmark.json) - all 200 row-level observations with the limitations block attached.
- [Threat model](docs/THREAT_MODEL.md) - container versus host, hash-chain limits, agent bypass, diagnostic limits, exclusions.
- [Accountable AI execution](docs/ACCOUNTABLE_AI_EXECUTION.md) - the NEXVITA and AEGIS boundary, and which evidence belongs to which product.
- [Generation 1 evidence archive index](docs/archive/generation-1-index.md) - where the earlier campaign's evidence lives, and why the generations are not pooled.

## Non-Claims

1. **NEXVITA is not a production firewall, sandbox or mandatory access control layer.** `ExecutionGuard` sees only commands explicitly routed through its own `execute` method. An agent that uses another shell, SDK, browser, MCP connector or process API is outside it entirely, and the gate cannot prevent that. Integrators must enforce routing separately and test their own bypass paths.
2. **NEXVITA does not prove recovery or safety.** The verifier evaluates the conditions the integrator supplies, diagnostic confidence is a deterministic heuristic and not a calibrated probability, and the comparison results above come from a synthetic simulator.
3. **The evidence vault is not tamper-proof.** The SQLite hash chain detects accidental or partial modification when it is checked against predecessor hashes. It is not a signature, a trusted timestamp, an immutable log or an external trust anchor, and anyone who can rewrite the database can recompute the whole chain.

## Repository context

This branch carries the Generation 2 execution gate. NEXVITA also holds the wider four-system research architecture and the Generation 1 Linux runtime immunity tool; those are documented in [ARCHITECTURE.md](ARCHITECTURE.md), [docs/MASTER_BLUEPRINT.md](docs/MASTER_BLUEPRINT.md), [POC_QUICKSTART.md](POC_QUICKSTART.md), [USER_GUIDE.md](USER_GUIDE.md), [docs/index.html](docs/index.html) and the [repository map](REPOSITORY_MAP.md).

For machine readers: [llms.txt](llms.txt), [REPRODUCIBILITY.md](REPRODUCIBILITY.md), [CITATION.cff](CITATION.cff), [NOTICE](NOTICE), [SECURITY.md](SECURITY.md). For contributors and reviewers: [CONTRIBUTING.md](CONTRIBUTING.md), [CHANGELOG.md](CHANGELOG.md), [CODEOWNERS](.github/CODEOWNERS), the [CycloneDX SBOM](sbom/) and [release checksums](release/SHA256SUMS).

## License

NEXVITA is proprietary. Copyright (c) 2026 ALY HUSSEIN ZOPAIR - علي حسين زبير, all rights reserved. No use, copying, modification or distribution is permitted without a written license, and publication grants nothing: [LICENSE](LICENSE) is the operative notice.

Commercial and evaluation licenses are available by agreement, and a signed agreement governs them: [LICENSING.md](LICENSING.md). Author rights and third-party attributions are recorded in [NOTICE](NOTICE); the name caution is in [docs/INTELLECTUAL_PROPERTY.md](docs/INTELLECTUAL_PROPERTY.md) section 5.

---

**ALY HUSSEIN ZOPAIR - علي حسين زبير** - original project concept, architecture and research direction.
