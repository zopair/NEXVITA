# NEXVITA v1 — Release Readiness & Evidence Summary

**Merged baseline:** `main`  
**Research consolidation:** [PR #32](https://github.com/zopair/NEXVITA/pull/32) · merge `4f12c9835f8c8ab9ec5a8112bf9071509da11cdb`  
**Heartbeat correction:** [PR #33](https://github.com/zopair/NEXVITA/pull/33) · merge `2551d852d3f74c9b78d2c71ce88242f5b5fdf9a5`  
**Latest hosted validation:** [GitHub Actions run #186](https://github.com/zopair/NEXVITA/actions/runs/50011489024) — **379 passed, 0 failed**  
**Project authorship:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

## Reconciled validation record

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
| Trial-level 95% CI | 0.633–0.662 ms |
| Incident-level detection mean | 0.676 ms, n=475 |
| Incident-level cluster-bootstrap 95% CI | 0.660–0.692 ms |
| Cluster bootstrap | 10,000 resamples over Trial IDs; seed 20261217 |
| Latest hosted test run | 379 passed, 0 failed |

The old `0.813 ms / n=425` statement is withdrawn. It came from an incomplete evidence bundle and did not represent the full campaign. See [the statistical reconciliation](reports/STATISTICAL_RECONCILIATION.md) and [machine-readable record](research/evidence/statistical-reconciliation-2026-12-17.json).

## Validation boundary

- The campaign environment was an unprivileged Linux container.
- Results apply to the recorded synthetic workloads, environment, and protocol.
- Host-specific validation remains **NOT EXECUTED**.
- The latest hosted suite passed in run #186. A prior main-branch run found four observation failures; PR #33 corrected the underlying repeated-read semantics.
- No production-service, kernel-level, privileged, or same-account attacker protection is claimed.

## Presentation

- Static showcase: `docs/index.html`.
- Editable diagrams: `docs/assets/diagrams/`.
- Concept videos: `assets/promo/` (illustrative, not implementation evidence).
- Repository map: [REPOSITORY_MAP.md](REPOSITORY_MAP.md).
- User guide: [USER_GUIDE.md](USER_GUIDE.md).

## Intellectual property & licensing

The existing IP decision is preserved. No repository-wide license is added. Public GitHub visibility does not grant permission to copy, redistribute, modify, or commercially use original NEXVITA materials. Third-party materials retain their own license obligations.

**ALY HUSSEIN ZOPAIR — علي حسين زبير**

See [docs/INTELLECTUAL_PROPERTY.md](docs/INTELLECTUAL_PROPERTY.md). This record is not a legal ownership, patentability, or trademark-clearance determination.

## GitHub Pages publication

The static page is ready, but the repository currently reports `has_pages=false`; the site is **NOT PUBLISHED**. The available GitHub connection does not expose the administrative Pages-setting write operation. The one-time owner setting is documented in [PAGES_DEPLOYMENT.md](PAGES_DEPLOYMENT.md). Do not advertise the URL as live until GitHub Pages confirms publication.

## Acceptance checklist

- [x] Statistical reconciliation linked and visible.
- [x] Trial and incident units separated.
- [x] The 0.813 ms claim withdrawn.
- [x] Container/host boundary explicit.
- [x] Authorship and IP notice retained.
- [x] No project-wide license added contrary to the recorded IP decision.
- [x] Responsive static showcase and editable diagrams committed.
- [x] PR #32 merged to main.
- [x] PR #33 heartbeat observation correction merged to main.
- [x] Hosted test suite: 379 passed, 0 failed.
- [ ] GitHub Pages enabled by repository owner and live deployment confirmed.
