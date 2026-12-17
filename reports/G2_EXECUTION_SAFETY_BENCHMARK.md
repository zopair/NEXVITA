# Generation 2 Execution Safety Gate — Synthetic Benchmark Report

**Final benchmark run:** [GitHub Actions #24](https://github.com/zopair/NEXVITA/actions/runs/50021323652)  
**Commit tested:** `1a70e8f5ca147459a088d1fa37b9efa89a86b901`  
**Environment:** GitHub-hosted Ubuntu runner, CPython 3.11.18  
**Verification:** 19 focused unit tests passed; benchmark validation and raw artifact upload passed.  
**Raw data:** [`g2-execution-safety-benchmark.json`](g2-execution-safety-benchmark.json) — 200 row-level observations.

## Protocol
- Four arms: A reactive fixed response; B conventional self-healing with retry behavior; C-NoMem and C both execute the implemented `run_cycle` diagnosis/gate/verifier path; C alone receives one prevalidated exact-context SQLite memory record.
- Ten synthetic scenarios: clean baseline, transient latency, false recovery, collateral damage, ambiguous fault, repeated incident, missing evidence, safe-probe-required, persistent fault, and high side-effect risk.
- Five paired deterministic seed labels: 11, 29, 47, 83, 101. These are deterministic repetitions, not randomized independent samples.
- 50 observations per model; 200 observations total.
- True Recovery denominator: 45 fault scenarios per model; clean baseline excluded.
- No OS commands, production services, external APIs, LLMs, or network integrations were executed.

## Observed results

| Model | Scenario success | True Recovery | Collateral damage avoided |
|---|---:|---:|---:|
| A — Reactive fixed | 30% (15/50) | 11.11% (5/45) | 80% (40/50) |
| B — Traditional self-healing | 40% (20/50) | 22.22% (10/45) | 80% (40/50) |
| C-NoMem | 90% (45/50) | 11.11% (5/45) | 100% (50/50) |
| C — With validated memory | 100% (50/50) | 22.22% (10/45) | 100% (50/50) |

## Interpretation and limits
Within this encoded simulator, C-NoMem avoids all modeled collateral damage and abstains or probes when evidence is insufficient. The single prevalidated memory signature is loaded from SQLite and matched against the exact current symptom fingerprint. It allows C to recover the repeated-incident case that C-NoMem routes to a safe probe. The measured difference between C and C-NoMem is therefore exactly one scenario class repeated across five seed labels.

These are **scenario-oracle rates**, not field performance estimates. Seeds label paired deterministic repetitions; the outcomes are not randomized, the repetitions are not independent samples, and no confidence interval or population-level statistical claim is justified. The scenario oracle, policies, and evaluation code are authored within the same PoC. Independent benchmark design and external validation remain outstanding.

The experiment demonstrates implementation behavior only. It does not establish real-world root-cause accuracy, safe host remediation, complete Agent mediation, production reliability, or superiority over commercial systems.
