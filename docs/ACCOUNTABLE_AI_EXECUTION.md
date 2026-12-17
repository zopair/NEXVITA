# NEXVITA + AEGIS — Accountable AI Execution Architecture

**Status:** Architecture and evidence review only. No runtime integration is implemented by this document.  
**Authorship:** Original NEXVITA project concept, architecture, and direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

## 1. Product boundary

The defensible combined proposition is:

> **Controlled AI Execution. Verifiable by Design.**  
> Every action has a boundary. Every decision leaves evidence — for actions routed through an explicitly integrated path.

The two products have complementary responsibilities and must remain separate:

| Product | Primary responsibility | What it does not establish today |
|---|---|---|
| **NEXVITA** | Decide whether a proposed action should proceed; prefer the least destructive action, request a safe probe, or abstain; support bounded containment and functional outcome verification. | Universal interception of every agent action, production host enforcement, or independently protected evidence storage. |
| **AEGIS** | Evaluate action-level enforcement in a deterministic offline harness; compare baseline, detection-only, and enforcement; record and verify the harness's event stream. | A general-purpose agent firewall, a live external-tool integration, a generic external receipt-ingestion API, or immutable/non-repudiable evidence storage. |

**AEGIS is an existing, independently maintained product.** This work treats its repository, release branches, source, media, documentation, and market-facing materials as read-only. No AEGIS code is copied, changed, renamed, relicensed, merged, or made a runtime dependency of NEXVITA.

## 2. Verified NEXVITA implementation boundaries

### Generation 2 — Execution Safety Gate

The isolated `g2/execution-safety-gate-v1` branch contains a Python Standard Library + SQLite PoC with:

- deterministic evidence-based diagnosis and explicit uncertainty;
- three decisions: `EXECUTE_LEAST_DESTRUCTIVE`, `REQUEST_SAFE_PROBE`, and `ABSTAIN_AND_ESCALATE`;
- a functional verifier that does not treat exit code zero as proof of recovery;
- SQLite records for trials, incidents, diagnoses, decisions, verifications, and immune memory;
- an explicitly routed agent wrapper and structured abstention notification.

Important limits from the implementation and threat model:

- the wrapper currently accepts only the exact `systemctl restart <context.service>` command shape;
- the default is advisory; execution requires an explicitly injected executor callback;
- the wrapper sees only calls routed through it and cannot prevent use of an alternate shell, SDK, browser, connector, or process API;
- diagnostic confidence is a deterministic heuristic, not a calibrated probability or causal proof;
- the local SQLite hash chain is not a signature, trusted timestamp, immutable log, or external trust anchor.

### Generation 1 — H01–H21 Linux-host campaign

The independent campaign evidence was inspected from GitHub Actions run [50019741717](https://github.com/zopair/nexvita-runner-qualification/actions/runs/50019741717).

- Tested NEXVITA commit: `2551d852d3f74c9b78d2c71ce88242f5b5fdf9a5`.
- Environment classification: `LINUX_HOST`, medium confidence, 3 host indicators and 0 container indicators.
- Unsupported capability: privileged observation; `CapEff` was zero, so ptrace and observation of other users' processes were unavailable.
- 565 trials across 21 scenarios; 16 scenarios classified SUCCESS and 5 classified FAILED. There were no REFUSED or NOT EXECUTED scenarios.
- The campaign used a disposable GitHub-hosted VM, an unprivileged lab user, no write token in the scenario job, a pinned NEXVITA checkout, bounded execution, and a separate evidence-publishing job.
- The campaign recorded no leftover processes and an unchanged NEXVITA checkout.

This is bounded process-level validation in a disposable VM. It is not persistent-host validation, production-service validation, host-wide protection, or proof of protection against privileged attackers.

### Failed scenarios — raw-evidence interpretation

The five failed scenario classifications are not five failures to record a decision:

| Scenario | Result | What the raw bundle shows |
|---|---:|---|
| H02 — unexpected exit | 29/30 | The failed trial detected the dead process, contained it, started a new process, and passed the external health check; the post-restart heartbeat did not advance enough to satisfy the functional health gate. Its independent bundle verification passed. |
| H03 — heartbeat stall | 29/30 | The stall was detected and the process was restarted; the failed trial did not satisfy post-restart heartbeat advancement. Its independent bundle verification passed. |
| H08 — restart after repair | 29/30 | The policy fault was detected, the repair was verified, and restart started; the failed trial did not satisfy post-restart heartbeat advancement. Its independent bundle verification passed. |
| H18 — repeated incidents | 9/10 | One trial failed on its third incident because the heartbeat did not advance sufficiently after restart. The bundle also contains a reporting-attribution defect: incident-level `status` is PASSED for the first two incidents while `final_result` is copied as FAILED from the enclosing scenario trial. The independent verifier did not flag this semantic mismatch. |
| H20 — resource limits | 13/15 | In two trials the process was no longer alive by the health-observation phase. The initial detection event recorded `alarm=false`; health observation then recorded `process_identity_alive=false` and `healthy_flag_set=false`. The recovery stages were skipped, and independent verification failed because evidence, containment, restore, state-verification, and restart stage events were absent for both incidents. The exact cause of process exit is not established by these records alone. |

The H02/H03/H08/H18 failures are functional-verification failures, not missing decision records. H20 exposes a separate detection-to-health-observation gap: a process can fail after the initial no-fault sample, and the current no-fault path does not re-enter the recovery path when the subsequent health observation fails.

Campaign artifact: ID `17100775898`; SHA-256 `b54feb42b13cd0f803eb6581e6a1509712a39c5a224354e9591f6f82c5ff2a66`. The artifact is retained by the Actions run, not copied into this NEXVITA branch.

**Evidence applicability:** the campaign tested the exact pinned commit above. It does not automatically validate later commits or the separate Generation 2 branch. At review time, NEXVITA `main` had one additional commit beyond the campaign pin, while the G2 branch and `main` had diverged by one commit on each side.

## 3. Verified AEGIS implementation boundaries

The read-only review covered `release/aegis-submission-ready-v1`, including its README, architecture, implementation notes, core implementation, tests, and final-submission validation report.

The release branch currently describes:

- a Python standard-library-only offline harness;
- one in-memory mock email tool and two synthetic scenarios (one attack and one benign);
- baseline, detection-only, and enforcement modes;
- HMAC attestations issued by the trusted scenario harness and bound to tool, arguments, and provenance labels;
- a hash-chained event stream and a separate run-end manifest;
- a 19-test suite in the current release candidate.

The earlier final-submission report validates commit `bdeec39c8069e642a018592f1e08c8e344f4dd81`. The current release branch is seven commits ahead of that validated commit. The current README correctly states that the later release revision still requires a fresh independent Linux validation. The earlier report must not be presented as validation of the current branch.

AEGIS's HMAC establishes that metadata has not changed since the trusted harness issued it; it does not prove that the labels were semantically correct. Its event chain detects edits when checked against the separately retained final digest, but an actor able to rewrite both the event stream and manifest can replace the pair. The implementation is not immutable storage or non-repudiation.

## 4. Interoperability proposal — not implemented

The safest future design is a one-way, optional adapter boundary, not a merged repository or shared runtime dependency:

```mermaid
flowchart TD
    A[AI agent proposes action] --> B[NEXVITA decision gate]
    B -->|Least-destructive action| C[Explicitly integrated executor]
    B -->|Safe probe| D[Bounded non-destructive observation]
    B -->|Abstain| E[No execution; escalation decision]
    C --> F[Outcome and functional verification]
    D --> B
    E --> G[Decision receipt]
    F --> G
    G --> H[Optional independent evidence adapter]
    H -. future contract only .-> I[AEGIS]
    I --> J[Independent verifier / auditor]
```

The dotted AEGIS edge is intentional: no generic AEGIS receipt-ingestion interface was found in the current release. The diagram is a target architecture, not a claim of working integration.

Before implementation, agree a versioned, vendor-neutral receipt contract. At minimum it should distinguish:

- the proposed action from the action actually executed;
- an allow decision from a probe request and an abstention;
- an executor invocation from a verified functional outcome;
- source evidence from caller-supplied context;
- a local digest from an independently retained or externally anchored checkpoint.

A future NEXVITA-side receipt could include a schema version, event and correlation IDs, timestamp, actor/tool identity, canonical action digest, decision and reason codes, policy/context digests, evidence references, whether execution was invoked, execution outcome, functional verification result, and chain linkage. This schema is only a proposal; it is not currently implemented or accepted by AEGIS.

No claim that every agent action is captured is valid unless the integration controls every relevant execution route. Until a separate contract is agreed and independently tested, NEXVITA and AEGIS remain complementary but separate products.

## 5. Recommended work sequence

1. Preserve AEGIS as-is. No changes to its source, branches, releases, media, README, licensing, or sales materials.
2. Resolve the NEXVITA H20 detection/health-observation gap and the H18 incident-result attribution defect on a separate NEXVITA branch, with regression tests.
3. Investigate H02/H03/H08/H18 heartbeat-advancement failures without weakening the health gate or reclassifying failed trials as passes.
4. Define and review the neutral receipt contract before writing an adapter.
5. If approved, implement the adapter only in NEXVITA or a separate integration repository; keep AEGIS optional and backward-compatible.
6. Run a fresh independent evaluation against exact commit SHAs. Report operational outcomes, evidence completeness, and verifier results separately.

## 6. Claims that are not currently justified

Do not claim that the combined products are already integrated, that AEGIS verifies NEXVITA records, that either product intercepts every possible agent action, that local hash chains are immutable, that the H01–H21 campaign passed completely, or that either PoC is production-ready.

---

**Original NEXVITA project concept, architecture, and direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**.  
No project-wide open-source license is granted by this document. Third-party components retain their own licenses and notices.
