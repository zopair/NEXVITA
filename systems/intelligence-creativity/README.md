# Intelligence & Creativity System

**Status:** Partial; a provenance-preserving Knowledge Fusion Engine explicit-inventory Self-Discovery Lab, and synthetic Experiment Lab protocol builder are implemented; remaining organs are planned.

## Purpose
Provide the entity's ability to explore permitted information, understand itself and its limits, combine knowledge across disciplines, generate hypotheses, innovate, and discover missing capabilities.

## Scope
- World Explorer
- Self-Discovery Lab
- Knowledge Fusion Engine
- Imagination & Innovation Lab
- Capability Discovery
- Controlled Experiment Lab

## Boundaries
This system proposes knowledge, hypotheses, and capabilities. It does not grant itself execution permissions, promote its own code, or bypass the Immune Core and Evidence & Governance Center.

## Canonical references
- `docs/INTELLIGENCE_AND_EVOLUTION.md`
- `docs/MASTER_BLUEPRINT.md`
- `docs/ARCHITECTURE.md`

## Placement
Future implementation belongs in a dedicated package only after interfaces and boundaries are specified. Do not create speculative placeholder modules or duplicate existing research tools.


## Current PoC implementation — Knowledge Fusion

`src/nexvita_intelligence/fusion.py` groups caller-supplied evidence by stable claim ID, preserves supporting/contradicting evidence, and distinguishes independent source groups from multiple sources within one group. It rejects duplicate source IDs per claim and malformed provenance fields. It does not browse, authenticate source identities, verify licenses, or establish truth. Confidence remains a caller-assessed weight, not a probability.


## Current PoC implementation — Self-Discovery Lab

`src/nexvita_intelligence/self_discovery.py` classifies caller-supplied component inventory, aggregates declared capability coverage, identifies desired capabilities missing from that inventory, and preserves known limitations. A verified classification requires a valid artifact digest, passed tests, an integrity-verified flag, and an eligible lifecycle state. It does not scan code or runtime state and cannot independently prove inventory completeness.


## Current PoC implementation — Experiment Lab

`src/nexvita_intelligence/experiment_lab.py` builds reproducible synthetic-only experiment protocols with bounded sample sizes, fixed random seeds, primary metrics, and guardrails. It does not execute experiments, fetch external data, or claim statistical significance.
