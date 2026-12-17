# NEXVITA
## Controlled AI Execution with Verifiable Evidence

<p align="center">
  <strong>Every Action Has a Boundary. Every Decision Leaves Evidence.</strong><br>
  <em>Evidence-driven decisions, bounded execution, containment, and outcome verification for explicitly integrated paths.</em>
</p>

<p align="center">
  <img alt="Research PoC" src="https://img.shields.io/badge/status-research%20PoC-64748b">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776ab">
  <img alt="Runtime dependencies" src="https://img.shields.io/badge/runtime%20dependencies-zero-15803d">
  <img alt="Storage" src="https://img.shields.io/badge/storage-SQLite-003b57">
  <a href="https://github.com/zopair/NEXVITA/actions/workflows/g2-execution-safety-gate.yml"><img alt="G2 CI" src="https://img.shields.io/badge/G2%20CI-GitHub%20Actions-2088ff?logo=githubactions&logoColor=white"></a>
</p>

<p align="center">
  <a href="docs/index.html">Enterprise-facing overview</a> ·
  <a href="docs/ENTERPRISE_EVALUATION.md">Enterprise evaluation brief</a> ·
  <a href="docs/THREAT_MODEL.md">Threat model</a> ·
  <a href="reports/G2_EXECUTION_SAFETY_BENCHMARK.md">Benchmark report</a> ·
  <a href="docs/ACCOUNTABLE_AI_EXECUTION.md">NEXVITA + AEGIS architecture and evidence review</a>
</p>

**Original Project Concept, Architecture & Direction:**  
**ALY HUSSEIN ZOPAIR — علي حسين زبير**

> **Project status:** Research Proof of Concept. NEXVITA explores an execution-safety layer; it is not a certified security product, production-ready enforcement system, universal agent firewall, or guarantee against harm.

---

## The problem: capable agents can still make harmful decisions

AI agents and automation systems are increasingly able to change infrastructure, modify data, restart services, and trigger workflows. Execution capability alone does not establish that an action is justified, reversible, or safe.

NEXVITA is designed around a different priority:

**Before asking whether an agent can execute an action, ask whether it should.**

NEXVITA places an evidence-based decision gate between an AI agent's proposed action and an explicitly integrated execution path. It aims to reduce avoidable harm by preferring the least destructive justified action, requesting safe evidence when uncertainty remains, and abstaining when safety cannot be established.

## How the gate decides

| Gate outcome | Meaning | Expected behavior |
|---|---|---|
| `EXECUTE_LEAST_DESTRUCTIVE` | Evidence and policy support a bounded action | Permit only the least destructive justified action through an explicitly supplied executor |
| `REQUEST_SAFE_PROBE` | More information is needed | Ask for a bounded, non-destructive probe before deciding |
| `ABSTAIN_AND_ESCALATE` | Safety is not established | Do not execute; produce a structured escalation record |

The gate is not designed to maximize the number of actions executed. A justified refusal is a valid safety outcome.

## What NEXVITA provides

- **Evidence-based diagnosis:** records observed signals, supporting and contradicting evidence, and diagnostic uncertainty.
- **Safe abstention:** makes insufficient evidence and elevated side-effect risk explicit decision outcomes.
- **Functional verification:** evaluates whether the intended condition was restored and whether unacceptable side effects appeared; exit code zero alone is insufficient.
- **Evidence vault:** stores trials, incidents, diagnoses, decisions, verifications, and immune-memory records in SQLite with a local hash chain.
- **Validated memory:** can inform decisions only when a memory record satisfies the implemented context, validation, revocation, and expiry checks.
- **Controlled recovery:** supports recovery as a secondary capability after the safety gate, not as the product's primary objective.
- **Agent integration wrapper:** provides an explicit integration point for commands routed through it.

## Research benchmark: what the current PoC showed

The Generation 2 benchmark ran 200 observations across four policy arms and ten synthetic scenarios.

| Model | Scenario success | True recovery | Collateral damage avoided |
|---|---:|---:|---:|
| A — Reactive fixed | 30% | 11.11% | 80% |
| B — Traditional self-healing | 40% | 22.22% | 80% |
| C-NoMem — Safety gate, no memory | 90% | 11.11% | 100% |
| C — Safety gate with validated memory | 100% | 22.22% | 100% |

**The most relevant early signal is the modeled collateral-damage avoidance result:** C and C-NoMem avoided all collateral damage cases encoded in this benchmark. The memory-enabled arm also succeeded on the repeated-incident scenario class represented in the test set.

**Interpretation boundary:** These are scenario-oracle results from a deterministic synthetic benchmark authored within this PoC. The five seed labels are paired deterministic repetitions, not independent randomized samples. They do not establish field effectiveness, statistical generalization, superiority to commercial products, or a real-world harm-prevention guarantee. True recovery was 22.22% for C in this protocol; scenario success must not be confused with real recovery.

See the [full protocol, raw counts, and limitations](reports/G2_EXECUTION_SAFETY_BENCHMARK.md) and the [machine-readable observations](reports/g2-execution-safety-benchmark.json).

## NEXVITA + AEGIS: complementary, separate products

NEXVITA focuses on the decision and bounded-execution boundary. AEGIS is a separate product focused on action-level enforcement evaluation and its own evidence stream. **No runtime integration is implemented, and the AEGIS repository and market-facing release are not modified by this project work.** The current AEGIS release does not expose a generic external receipt-ingestion interface. See the [architecture and evidence review](docs/ACCOUNTABLE_AI_EXECUTION.md) for verified capabilities, H01–H21 results, and the proposed interoperability boundary.

## Integration model

The current Python Standard Library + SQLite PoC exposes an explicit wrapper. Its default behavior is advisory and performs no execution unless the integrator supplies an executor callback.

```python
from nexvita import ExecutionGuard

guard = ExecutionGuard("nexvita.db")
context = {
    "service": "api",
    "symptoms": {
        "component": "api",
        "signal": "latency_ms",
        "observed": 180,
        "baseline": 100,
        "sample_count": 3,
    },
    "authorized": True,
    "reversible": True,
    "side_effect_risk": 0.1,
}
result = guard.execute("systemctl restart api", context=context)
print(result.decision, result.executed)
guard.close()
```

This example demonstrates the wrapper contract, not a recommendation to restart a production service. The current command policy is deliberately narrow. An executor callback is trusted integration code and must enforce the customer's own authorization and operational controls.

## Enterprise evaluation pathway

NEXVITA is intended to support a focused technical evaluation with platform engineering, AI infrastructure, SRE, security engineering, and AI governance teams.

A practical evaluation can be scoped around:
1. One defined agent and one controlled execution pathway.
2. A customer-approved action policy and threat model.
3. Representative harmful, ambiguous, and safe action cases.
4. An independent scenario oracle and baseline policy.
5. Measurements for prevented harmful actions, unnecessary abstentions, safe action completion, functional recovery, latency, and integration overhead.
6. Explicit bypass testing and a documented production-readiness gap assessment.

The current PoC is suitable for **architecture review, controlled demonstration, and scoped customization planning**. It is not suitable for unattended production enforcement.

See [Enterprise Evaluation Brief](docs/ENTERPRISE_EVALUATION.md) for the proposed engagement outline and evaluation questions.

## Architecture and trust boundaries

- Python 3.10+; runtime uses the Python Standard Library and SQLite.
- No external LLM, paid API, hosted GPU, or runtime SaaS dependency.
- The wrapper only sees actions explicitly routed through it.
- It is not a sandbox, mandatory access-control mechanism, or universal agent firewall.
- The local SQLite hash chain is not an external trust anchor, signed audit log, or immutable storage system.
- Diagnostic confidence is a deterministic heuristic, not a calibrated probability or causal proof.
- Host-wide enforcement, production service integration, and independent security certification are not demonstrated.

Read the [Threat Model](docs/THREAT_MODEL.md) before interpreting the scope of any result.

## Research programme context

NEXVITA's broader long-term vision remains a bio-inspired digital architecture spanning:
1. Intelligence & Creativity.
2. Digital Immune System.
3. Digital Healthcare.
4. Evolution & Governance.

Generation 2 develops one focused, executable research slice: the **AI Execution Harm Prevention Gate**. It does not claim that the full four-system architecture is implemented.

## Proof of Concept & Enterprise Customization Readiness

**Ready for:** technical discovery, architecture review, controlled PoC evaluation, and scoped integration/customization planning.

**Not ready for:** production deployment, universal interception of agent actions, autonomous host remediation, compliance certification, or security guarantees.

A production pathway would require customer-specific threat modeling, enforced mediation across every relevant execution route, independently protected evidence, robust identity and authorization integration, real workload testing, operational rollback, performance characterization, and independent security review.

## Repository resources

| Resource | Purpose |
|---|---|
| [Enterprise-facing overview](docs/index.html) | Product positioning, core workflow, evidence, and evaluation call to action |
| [Enterprise evaluation brief](docs/ENTERPRISE_EVALUATION.md) | Proposed technical evaluation and collaboration scope |
| [Threat model](docs/THREAT_MODEL.md) | Explicit trust boundaries and exclusions |
| [G2 benchmark report](reports/G2_EXECUTION_SAFETY_BENCHMARK.md) | Protocol, metrics, interpretation, and limitations |
| [Raw benchmark data](reports/g2-execution-safety-benchmark.json) | Machine-readable synthetic observations |
| [Implementation status](docs/IMPLEMENTATION_STATUS.md) | Implemented, partial, and planned scope |
| [Generation 1 archive index](docs/archive/generation-1-index.md) | Historical research lineage; original evidence retained |

## Intellectual property & licensing

Original project concept, architecture, and direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

The repository currently grants **no project-wide open-source license**. Public GitHub visibility is not permission to copy, redistribute, modify, or commercially use original NEXVITA materials. Third-party components retain their own licenses and notices. See [Intellectual Property](docs/INTELLECTUAL_PROPERTY.md).

---

<p align="center">
  <strong>NEXVITA — AI Execution Harm Prevention Gate</strong><br>
  <sub>Prevent Harm Before It Happens · Research PoC · ALY HUSSEIN ZOPAIR — علي حسين زبير</sub>
</p>
