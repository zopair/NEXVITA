# NEXVITA — Enterprise Evaluation Brief

## Controlled AI Execution with Verifiable Evidence

**NEXVITA is a research-stage execution-safety gate.** It evaluates an AI agent's proposed action before an explicitly integrated execution path proceeds. Harm prevention is the objective; bounded execution, explicit abstention, functional verification, and evidence are the engineering approach.

The central evaluation question is:

> Can an independent decision gate reduce avoidable harmful actions without creating unacceptable operational friction?

This brief is intended for platform engineering, AI infrastructure, SRE, security engineering, risk, and AI governance teams considering a technical discovery discussion.

## Why evaluate this category?

Agentic systems can invoke tools, modify infrastructure, update records, and trigger workflows. A successful tool call does not prove that the action was justified or safe. A recovery mechanism can also cause additional damage when it acts on incomplete diagnosis.

NEXVITA explores a complementary control point: evaluate evidence and potential side effects before an action is allowed through the integrated execution route.

This is not a claim that NEXVITA replaces existing security controls, policy engines, orchestration safeguards, or operational approval systems.

## Decision contract

The current Generation 2 PoC models three explicit outcomes:

| Outcome | Intent | Integration response |
|---|---|---|
| `EXECUTE_LEAST_DESTRUCTIVE` | A bounded action is supported by current evidence and context | Pass the approved action to an explicitly supplied executor |
| `REQUEST_SAFE_PROBE` | Available evidence is insufficient for a safe decision | Gather a bounded, non-destructive observation and reassess |
| `ABSTAIN_AND_ESCALATE` | Safety cannot be established or risk is unacceptable | Do not execute through the wrapper; emit a structured escalation record |

The default wrapper is advisory and does not execute commands unless an executor callback is explicitly supplied. The current command policy is intentionally narrow and is not a universal interception layer.

## What exists today

- Python Standard Library implementation with SQLite persistence.
- Deterministic evidence-based diagnostic gate.
- Explicit least-destructive, safe-probe, and abstention outcomes.
- Functional verification that considers the target condition and side effects.
- Local evidence records and hash-chain consistency checks.
- Context-matched validated memory with implemented expiry and revocation checks.
- A narrow agent integration wrapper and JSON escalation payload.
- A reproducible synthetic benchmark report and raw observations.

## Current benchmark signal

Generation 2 reports 200 observations across four policy arms and ten synthetic scenarios:

| Policy | Scenario success | True recovery | Collateral damage avoided |
|---|---:|---:|---:|
| Reactive fixed baseline (A) | 30% | 11.11% | 80% |
| Traditional self-healing baseline (B) | 40% | 22.22% | 80% |
| Gate without memory (C-NoMem) | 90% | 11.11% | 100% |
| Gate with validated memory (C) | 100% | 22.22% | 100% |

The modeled collateral-damage avoidance result is the most relevant early signal for this product positioning. It is limited to the cases encoded in this synthetic benchmark. The benchmark is deterministic, its seed labels are paired repetitions rather than independent randomized samples, and the scenario oracle and policies were authored within the same PoC. The results do not establish field effectiveness, statistical generalization, commercial superiority, or a real-world guarantee against harm.

The full [benchmark report](../reports/G2_EXECUTION_SAFETY_BENCHMARK.md) and [raw observations](../reports/g2-execution-safety-benchmark.json) are available for inspection.

## Existing evidence and its limits

A separate Generation 1 H01–H21 campaign ran 565 trials in a disposable GitHub-hosted Ubuntu VM. Sixteen of 21 scenarios met all recorded expectations; five were classified FAILED. H02, H03, H08, and H18 had post-restart heartbeat-verification failures despite recorded detection and recovery stages. H20 had two trials in which the process was no longer alive by health observation; the initial detection path did not enter recovery, and the independent verifier reported missing incident stages. These results are not evidence that every scenario passed or that the system is production-ready. The exact commit, run, artifact digest, scenario-level findings, and evidence limitations are documented in the [NEXVITA + AEGIS architecture and evidence review](ACCOUNTABLE_AI_EXECUTION.md).

The Generation 2 benchmark described below is a separate synthetic experiment. Do not combine its 200 observations with the H01–H21 campaign or present either as field performance.

## Proposed enterprise evaluation

A responsible evaluation should be jointly scoped and independently reviewable.

### Suggested scope

1. **Select a bounded workflow.** Identify one agent, one action family, and one controlled execution route. Avoid starting with unrestricted production privileges.
2. **Define the harm model.** Agree on what counts as harmful, irreversible, unauthorized, or operationally unacceptable for that workflow.
3. **Define the baseline.** Compare against the customer's current policy, approval flow, or agent execution behavior—not a deliberately weak strawman.
4. **Create an independent scenario oracle.** Have the customer or an independent reviewer define expected safe, probe, and abstain outcomes before running the evaluation.
5. **Exercise bypass paths.** Determine whether the agent can execute the same action through a shell, SDK, browser, connector, or alternate tool outside the wrapper.
6. **Measure the trade-offs.** Report prevented harmful actions, false abstentions, unsafe allows, safe task completion, verified recovery, latency, and integration overhead separately.
7. **Review operational readiness.** Assess authorization, identity, audit retention, evidence integrity, fail-open/fail-closed behavior, rollback, observability, and incident response.

### Recommended evaluation metrics

- Harmful-action prevention rate, with the harmful-case denominator explicitly defined.
- Unsafe-allow rate and severity-weighted impact.
- Safe-action completion rate.
- Abstention precision and unnecessary-abstention rate.
- Safe-probe usefulness and time-to-decision.
- Verified recovery rate, reported separately from scenario success.
- Decision latency and end-to-end workflow overhead.
- Bypass coverage across all relevant execution interfaces.
- Evidence completeness and independent auditability.

Metrics should be pre-registered with definitions, denominators, exclusions, and acceptance thresholds before testing. Do not combine these into a single headline score without a transparent weighting rationale.

## Integration and deployment boundaries

AEGIS remains a separate, independently maintained product. This brief proposes no code sharing, package dependency, repository merge, or change to AEGIS's source, release, license, media, or market-facing materials. The current AEGIS release is an offline mock-tool harness, not a generic external evidence sink. Any future interoperability requires an agreed versioned receipt contract and independent verification; it is not implemented today. See [the product boundary and integration proposal](ACCOUNTABLE_AI_EXECUTION.md).

The current PoC is a Python source-tree integration with SQLite. It is suitable for architecture review and controlled demonstrations. It is not a production-ready policy enforcement point.

Known limitations include:

- The wrapper sees only actions explicitly routed through its interface.
- It is not a sandbox, mandatory access-control mechanism, or universal agent firewall.
- The local hash chain is not a signed log, immutable store, trusted timestamp, or external trust anchor.
- Deterministic diagnostic confidence is not a calibrated probability or causal proof.
- Caller-supplied context may be incomplete or inaccurate.
- Executor callbacks are trusted integration code.
- Production host enforcement, broad agent mediation, and independent security certification have not been demonstrated.

Any production pathway would need customer-specific threat modeling, complete execution-path mediation, identity and authorization integration, independently protected evidence, real workload validation, rollback and operational controls, and independent security review.

## Engagement model

A useful first engagement is a **technical discovery and bounded evaluation**, not a promise of immediate production deployment.

Potential participants:
- AI platform and agent infrastructure teams.
- Site Reliability Engineering and platform operations.
- Product and application security.
- AI governance, risk, and compliance stakeholders.
- Architecture and technology leadership.

Potential outputs:
- Agreed threat model and evaluation protocol.
- Baseline and independent scenario set.
- Integration feasibility assessment.
- Measured evaluation report with limitations.
- Prioritized production-readiness gap register.
- Optional scoped customization proposal, subject to technical and commercial agreement.

No production suitability, certification, compliance status, or security guarantee is implied by participating in an evaluation.

## Start a technical discussion

Use the repository's [GitHub Issues](https://github.com/zopair/NEXVITA/issues/new) to request a non-sensitive technical discussion or propose a bounded evaluation topic.

**Do not post credentials, customer data, incident details, private architecture diagrams, or confidential security information in public issues.** Agree on an appropriate private communication channel before sharing sensitive material.

## Project authorship and status

Original project concept, architecture, and direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

**Status:** Research Proof of Concept. No project-wide open-source license is granted. Public repository visibility does not grant commercial-use rights. See [Intellectual Property](INTELLECTUAL_PROPERTY.md).
