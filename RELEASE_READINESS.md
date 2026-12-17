# NEXVITA v1 — Release Readiness & Evidence Summary

**Baseline:** main  
**Research/showcase consolidation:** [PR #32](https://github.com/zopair/NEXVITA/pull/32) · merge 4f12c9835f8c8ab9ec5a8112bf9071509da11cdb  
**Heartbeat correction:** [PR #33](https://github.com/zopair/NEXVITA/pull/33) · merge 2551d852d3f74c9b78d2c71ce88242f5b5fdf9a5  
**Latest recorded hosted test validation:** [Run #186](https://github.com/zopair/NEXVITA/actions/runs/50011489024) · **379 passed, 0 failed**  
**Project authorship and direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

## 1. Reconciled validation record

| Measure | Result |
|---|---:|
| Scenarios | 21 |
| Total trials | 475 |
| Clean trials | 40 |
| Fault trials | 395 |
| Fault incidents | 475 |
| Detected fault incidents | 475 / 475 |
| False alarms on clean trials | 0 / 40 |
| Trial-level detection mean | 0.648 ms, n=395 |
| Trial-level 95% interval | 0.633–0.662 ms |
| Incident-level detection mean | 0.676 ms, n=475 |
| Incident-level cluster-bootstrap 95% interval | 0.660–0.692 ms |
| Bootstrap procedure | 10,000 Trial-ID cluster resamples; seed 20261217 |
| Hosted automated tests | 379 passed, 0 failed; run #186 |

The old 0.813 ms / n=425 statement is withdrawn. It came from a partial evidence bundle and did not represent the full campaign. See [statistical reconciliation](reports/STATISTICAL_RECONCILIATION.md), [machine-readable record](research/evidence/statistical-reconciliation-2026-12-17.json), and [technical evidence attestation](docs/RELEASE_ATTESTATION.md).

## 2. Validation boundary

- The runtime campaign ran in an unprivileged Linux container.
- Results apply to the documented synthetic workloads, environment, and protocol.
- Host-specific validation remains **NOT EXECUTED**.
- The latest recorded hosted test suite passed in PR validation run #186 on the PR #33 head; PR #33 was subsequently merged to main.
- No production-service, kernel-level, privileged, or same-account attacker protection is claimed.
- No third-party security, medical, legal, patent, or trademark certification is claimed.

## 3. Project presentation

- Static showcase source: [docs/index.html](docs/index.html).
- Root GitHub Pages redirect: [index.html](index.html).
- Editable diagrams: assets/diagrams/.
- Concept videos: assets/promo/ (illustrative, not implementation evidence).
- Repository map: [REPOSITORY_MAP.md](REPOSITORY_MAP.md).
- User guide: [USER_GUIDE.md](USER_GUIDE.md).

## 4. Intellectual property and rights

Original project concept, architecture, and direction: **ALY HUSSEIN ZOPAIR — علي حسين زبير**.

No repository-wide open-source license is granted. No LICENSE file is added, preserving the recorded IP decision. Public GitHub visibility is not a grant to copy, redistribute, modify, or commercially exploit original NEXVITA materials. Third-party components retain their own licenses and notices.

- [Copyright notice](COPYRIGHT.md)
- [Full intellectual-property statement](docs/INTELLECTUAL_PROPERTY.md)
- [Third-party notices and dependency inventory](THIRD_PARTY_NOTICES.md)
- [Citation metadata](CITATION.cff)

These records are not a legal ownership, patentability, or trademark-clearance determination.

## 5. GitHub Pages publication

The site source is prepared, but repository metadata reports has_pages=false. The website is **NOT PUBLISHED / NOT VERIFIED LIVE**.

The GitHub Pages setting is an owner-level setting not writable through the repository-content connection used for this work. Follow [PAGES_DEPLOYMENT.md](PAGES_DEPLOYMENT.md): enable **Deploy from a branch → main → /(root)**, then verify the HTTPS site and all assets before announcing it.

## 6. Acceptance checklist

- [x] Statistical units and corrected latency claims documented.
- [x] Previous 0.813 ms / n=425 claim withdrawn.
- [x] Container/host boundary explicit.
- [x] Authorship, rights, contribution, and third-party notices documented.
- [x] No project-wide license added contrary to the owner's decision.
- [x] Citation metadata added.
- [x] Technical evidence attestation added without claiming external certification.
- [x] Responsive static showcase and editable SVG diagrams present.
- [x] Root GitHub Pages entry point prepared.
- [x] PR #32 merged to main.
- [x] PR #33 heartbeat correction merged to main.
- [x] Hosted test run #186 recorded 379 passed, 0 failed.
- [ ] GitHub Pages enabled by repository owner and live deployment confirmed.
- [ ] Host-level validation executed on a dedicated test host.
- [ ] Real-service comparison against an existing tool completed.
- [ ] Independent external certification or audit (not currently claimed).
