# nexvita_governance Package

**Status:** Partial synthetic governance PoC; not a production authorization system.

## Ownership
- `promotion.py`: verifies a capability maturity report, content-addressed evidence provenance, and an allowlisted GitHub pull-request approval before issuing a promotion-only authorization record.

## Boundaries
- Uses the canonical evidence provenance and GitHub review verifier from `nexvita_immune.provenance`; it does not duplicate review verification.
- A reviewer must be allowlisted and distinct from the evidence collector.
- The approval is bound to the exact maturity report digest, repository, pull request, and reviewed commit.
- The result approves promotion review only. It never permits execution or deployment.
- GitHub account attribution and allowlists do not prove legal identity, organizational independence, or key ownership.
- No network calls occur in this package; the caller supplies the genuine GitHub API review response.

## Canonical references
- `docs/INTELLIGENCE_AND_EVOLUTION.md`
- `docs/DECISIONS_AND_GLOSSARY.md`
- `docs/IMPLEMENTATION_STATUS.md`
- `contracts/capability-promotion-authorization.schema.json`

Original Project Concept, Architecture & Direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.


- `module_contract.py`: static validation for the shared NMC manifest, including version/contract compatibility, safe schema references, dependency integrity, evidence status, lineage, and permission-ceiling checks. It never loads or executes a module.
- `contracts/module-contract.schema.json` is the canonical structural schema; the Python validator adds contextual compatibility and policy checks without external runtime dependencies.

- `authorize_module_promotion(...)` composes static module-contract validation, a ready maturity report, the actual artifact digest, accepted provenance for the combined promotion bundle, and an allowlisted GitHub approval. It binds all three content digests and still never enables execution.
