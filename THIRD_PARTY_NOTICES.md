# Third-Party Notices & Dependency Inventory

**Snapshot:** 2026-12-17  
**Purpose:** Record the dependency categories declared by the repository without implying that third-party components are owned by NEXVITA.

## Declared dependency profile

| Layer | Declared dependency | Scope | License / provenance handling |
|---|---|---|---|
| Runtime | Python standard library | Runtime implementation | Distributed under the applicable Python license; no third-party runtime package is declared in pyproject.toml |
| Build backend | setuptools >=68 | Package build/install | Third-party build tool; consult the installed distribution metadata and upstream license |
| Test runner | pytest >=8.0 (development extra) | Automated tests only | Third-party development tool; consult the installed distribution metadata and upstream license |
| GitHub Actions | actions/checkout@v4, actions/setup-python@v5 | CI workflow only | External workflow actions; subject to their respective licenses and terms |

## Important interpretation

- The package declares no third-party runtime dependencies. This does not mean the entire development, build, or CI toolchain contains no third-party software.
- The minimum-version declarations are not a fully locked dependency graph.
- Transitive dependencies may be installed by the build or test environment.
- No software bill of materials (SBOM) has been generated or independently audited in this release record.
- This inventory is based on repository declarations, not a live scan of every installed environment.

## Required maintenance

Before a tagged release or external distribution:
1. inspect the complete resolved dependency graph;
2. record package versions and licenses, including transitive dependencies;
3. scan for known vulnerabilities using a selected, documented tool;
4. preserve upstream notices where redistribution requires them;
5. update this file and attach a machine-readable SBOM if the release scope warrants it.

Do not copy third-party code or assets into NEXVITA without recording source, version, license, and required attribution.

## Project rights

Original NEXVITA materials are not covered by a public open-source license at this time. This notice does not relicense third-party components.

See [COPYRIGHT.md](COPYRIGHT.md) and [docs/INTELLECTUAL_PROPERTY.md](docs/INTELLECTUAL_PROPERTY.md).
