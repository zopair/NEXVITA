# NEXVITA v1 — Release Readiness & Evidence Summary

**Release candidate branch:** `release/nexvita-v1-showcase`  
**Research baseline:** `research/linux-host-independent-validation-v1`  
**Baseline commit:** `350ee2ee1741deef9b5f3743607a49faf30581c7`  
**Project authorship:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

## Release scope

This release packages the existing NEXVITA research work for public technical review. It improves project navigation and presentation, reconciles public claims with the raw-evidence statistical report, and adds a static showcase page. It does not add runtime capabilities or change the immunity implementation.

## What is included

- A consolidated repository README with business/problem framing, four-system architecture, quick start, evidence summary, limitations, and canonical documentation links.
- A responsive, dependency-free static showcase at `docs/index.html`. It is a project presentation page, not an operational dashboard.
- Three editable SVG diagrams: four-system architecture, bounded runtime recovery cycle, and validation metrics.
- Updated concept-video navigation and corrected user-guide checkout instructions.
- GitHub Actions push validation on `main` so the existing bounded test workflow can continue after consolidation.

## Reconciled validation record

| Measure | Result |
|---|---:|
| Scenarios | 21 |
| Total trials | 475 |
| Clean trials | 40 |
| Cleanup-only trials | 25 |
| Capability-refusal trials | 15 |
| Fault trials | 395 |
| Fault incidents | 475 |
| Detected fault incidents | 475 / 475 |
| False alarms on clean trials | 0 / 40 |
| Trial-level detection mean | 0.648 ms, n=395 |
| Trial-level 95% CI | 0.633–0.662 ms |
| Incident-level detection mean | 0.676 ms, n=475 |
| Incident-level cluster-bootstrap 95% CI | 0.660–0.692 ms |
| Cluster bootstrap | 10,000 resamples over Trial IDs; seed 20261217 |
| Local test run reported for this revision | 378 passed, 0 failed |

The old `0.813 ms / n=425` statement is withdrawn. The original partial-bundle metric was mislabeled as the complete campaign and its sample count matched neither fault trials nor fault incidents.

See [the complete statistical reconciliation](reports/STATISTICAL_RECONCILIATION.md) and its [machine-readable companion](research/evidence/statistical-reconciliation-2026-12-17.json).

## Validation boundary

- The campaign environment was classified as an unprivileged Linux container.
- The 475 trials and 475 fault incidents are results from that container campaign.
- Host-specific validation is **NOT EXECUTED**.
- The 378-test count is the reported local run; hosted PR CI is the separate merge gate.
- No production-service, kernel-level, privileged, or same-account attacker protection is claimed.

## IP and licensing

The repository's existing IP decision is preserved. No repository-wide license is added. Original NEXVITA materials are not granted an open-source reuse license by public repository visibility. Third-party materials retain their own license obligations. Authorship notice:

**ALY HUSSEIN ZOPAIR — علي حسين زبير**

See [docs/INTELLECTUAL_PROPERTY.md](docs/INTELLECTUAL_PROPERTY.md). This release does not make a legal ownership, patentability, or trademark-clearance determination.

## Publication status

- Static showcase source: `docs/index.html`.
- Recommended GitHub Pages source: branch `main`, folder `/docs`.
- The repository Pages setting is outside this code change and has not been changed or independently verified here. The HTML is ready to publish; the live Pages URL must not be represented as active until GitHub Pages reports a successful deployment.

## Release acceptance checklist

- [x] Statistical reconciliation is documented and linked.
- [x] Trial and incident units are distinct in the public summary.
- [x] The 0.813 ms claim is withdrawn.
- [x] Container/host boundary is explicit.
- [x] Authorship and IP notice retained.
- [x] No project-wide license added contrary to the recorded IP decision.
- [x] No runtime dependencies or paid services added by the presentation work.
- [ ] Pull-request CI passes on the release candidate.
- [ ] Merge to `main`.
- [ ] GitHub Pages publication is confirmed (repository setting prerequisite).

