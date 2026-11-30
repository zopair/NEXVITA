# Instructions for AI Agents Working on NEXVITA

Before proposing, changing, or implementing anything in this repository, read these files in order:
1. `README.md` — public project overview and current status.
2. `docs/PROJECT_CONTEXT.md` — durable continuity brief and non-negotiable project direction.
3. `docs/MASTER_BLUEPRINT.md` — complete conceptual model.
4. The relevant system document(s) under `docs/`.
5. `docs/DECISIONS_AND_GLOSSARY.md` — confirmed decisions and terminology.
6. `docs/POC_AND_EXPERIMENTS.md` — current research and validation sequence.

## Mandatory no-duplication and repository-review protocol

Before every task that changes code, documentation, tests, workflows, or repository structure:

1. Read `README.md`, `REPOSITORY_MAP.md`, this file, `docs/PROJECT_CONTEXT.md`, `docs/MASTER_BLUEPRINT.md`, and the relevant canonical subsystem specification.
2. Inspect the current branch and working tree/tree. Search filenames, headings, symbols, functions, schemas, tests, and references for existing work that may already satisfy the request.
3. Build a short internal inventory: **implemented and verified**, **implemented but unverified**, **partial**, **specified only**, **planned**, and **missing**.
4. Reuse and extend the existing canonical implementation. Do not create a second file, module, workflow, schema, experiment, or document that duplicates an existing responsibility.
5. If similar functionality exists, determine whether it should be extended, corrected, or deliberately replaced. Never copy it into a new location as a parallel implementation.
6. Before adding a new section, identify its owner, purpose, boundaries, dependencies, inputs/outputs, canonical specification, tests, and relationship to the four-system architecture.
7. After changes, search again for duplicate definitions, stale references, conflicting instructions, broken links/imports, and inconsistent status claims.
8. Update `REPOSITORY_MAP.md` only when ownership or structure changes; update the canonical specification and implementation status when behavior or maturity changes.
9. Do not mark a section implemented merely because its directory, charter, interface, or placeholder exists.

## Operating rules
- Preserve the full cross-disciplinary vision: biology, medicine, immunology, engineering, computer science, scientific method, imagination, and innovation.
- Do not reduce NEXVITA to a chatbot, ordinary agent, or security scanner.
- Treat the four systems as one coordinated architecture: Intelligence & Creativity, Digital Immune System, Digital Healthcare, and Evolution & Governance.
- The Unified Intelligence Orchestrator cannot bypass the Immune Core or governance boundaries.
- Apply **Immunity Before Evolution**, **Evidence Before Trust**, **Minimum Necessary Intervention**, **Creative Freedom / Controlled Execution**, and **Survive Component Loss**.
- Treat Genetic Defense Memory as an engineering analogy for inherited validated defensive experience, not biological DNA modification.
- Do not claim consciousness, biological life, invulnerability, medical certification, global novelty, patentability, or successful validation without evidence.
- Separate established facts, analogies, hypotheses, simulations, implemented features, and measured results.
- Preserve existing work. Inspect repository state before editing. Prefer small, reviewable changes and isolated branches for substantial implementation. Do not reorganize by mass-moving files; structural changes require dependency, import, link, history, and test review.
- Respect the zero-budget rule: free/open-source tools, free GitHub-native capabilities, no paid APIs, subscriptions, paid hosting, or cloud GPUs. Keep Actions bounded and avoid unnecessary workflows.
- Do not add a repository-wide open-source license or disclose potentially patent-sensitive implementation detail without an explicit IP decision.
- Preserve authorship notice: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.
- When a decision changes, update the decision log and all affected documents. Never silently contradict or discard prior approved decisions.
- For every proposed capability, define purpose, interface, permissions, dependencies, risks, tests, evidence, rollback, and compatibility using the NEXVITA Module Contract.
- Do not create unbounded autonomous self-modification. New capabilities must pass isolation, testing, immune-readiness, compatibility, evidence, and approval gates.

## Repository-wide architecture and organization

- NEXVITA must retain the complete four-system vision: Intelligence & Creativity, Digital Immune System, Digital Healthcare, and Evolution & Governance, coordinated by the Unified Intelligence Orchestrator.
- Use `REPOSITORY_MAP.md` as the authoritative directory/ownership map. Every major section directory must contain a `README.md` section charter describing purpose, scope, boundaries, canonical docs, implementation status, and what belongs there.
- Section README files are navigation/ownership definitions only. They must not become duplicate master specifications.
- Existing code remains in its current canonical path until a reviewed migration is justified. In particular, do not duplicate `src/nexvita_immune/` under `systems/digital-immune/`.
- Keep domain logic independent from future UI/API interfaces. The orchestrator coordinates; it does not own or bypass subsystem policies.
- Keep the distinction explicit between the complete target architecture and the small currently implemented PoC.

## Required completion report
For every implementation task, report:
- exact files changed;
- branch and commit/PR links;
- tests actually run and their real outcomes;
- limitations and unverified assumptions;
- any decision or documentation updates needed.

Never claim work was completed unless the repository confirms it.
