#!/usr/bin/env python3
"""Generate a CycloneDX 1.5 software bill of materials for NEXVITA.

Standard library only. The project has no runtime dependencies, so the bill of
materials lists the project itself, the pinned CI actions and the declared test
dependency. Every entry is taken from a file in this repository; nothing is
looked up over the network.

    python3 scripts/generate_sbom.py            # write sbom/nexvita-<version>.cdx.json
    python3 scripts/generate_sbom.py --check    # fail if the committed file is stale
"""

from __future__ import annotations

import json
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
PYPROJECT = ROOT / "pyproject.toml"

ACTION_RE = re.compile(r"uses:\s*([\w.-]+/[\w.-]+)@([0-9a-f]{40})\s*#\s*(\S+)")


def project_version() -> str:
    match = re.search(r'^version\s*=\s*"([^"]+)"', PYPROJECT.read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        raise SystemExit("pyproject.toml has no version")
    return match.group(1)


def action_components() -> list[dict]:
    components = []
    for name, sha, tag in ACTION_RE.findall(WORKFLOW.read_text(encoding="utf-8")):
        components.append(
            {
                "type": "application",
                "name": name,
                "version": tag,
                "purl": f"pkg:github/{name}@{tag}",
                "licenses": [{"license": {"id": "MIT"}}],
                "properties": [
                    {"name": "nexvita:scope", "value": "ci"},
                    {"name": "nexvita:pinned-commit", "value": sha},
                ],
            }
        )
    return sorted(components, key=lambda component: component["name"])


def build() -> dict:
    version = project_version()
    components = action_components()
    components.append(
        {
            "type": "library",
            "name": "pytest",
            "version": ">=8,<9",
            "purl": "pkg:pypi/pytest",
            "licenses": [{"license": {"id": "MIT"}}],
            "properties": [{"name": "nexvita:scope", "value": "test"}],
        }
    )
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, f'https://github.com/zopair/NEXVITA@{version}')}",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "bom-ref": f"pkg:github/zopair/NEXVITA@{version}",
                "name": "NEXVITA",
                "version": version,
                "description": "Execution safety gate for AI agents and autonomous systems: research proof of concept.",
                "licenses": [{"license": {"name": "Proprietary - all rights reserved; see LICENSE and LICENSING.md"}}],
                "externalReferences": [{"type": "vcs", "url": "https://github.com/zopair/NEXVITA"}],
                "properties": [
                    {"name": "nexvita:runtime-dependencies", "value": "none"},
                    {"name": "nexvita:runtime-stack", "value": "Python standard library, sqlite3"},
                    {"name": "nexvita:evidence-status", "value": "research proof of concept; not a production security product"},
                ],
            }
        },
        "components": components,
    }


def target_path() -> Path:
    return ROOT / "sbom" / f"nexvita-{project_version()}.cdx.json"


def main(argv: list[str]) -> int:
    document = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    path = target_path()
    if "--check" in argv:
        if not path.is_file():
            print(f"FAIL missing {path.relative_to(ROOT)}")
            return 1
        if path.read_text(encoding="utf-8") != document:
            print(f"FAIL {path.relative_to(ROOT)} is stale; run python3 scripts/generate_sbom.py")
            return 1
        print(f"PASS SBOM is current ({path.relative_to(ROOT)})")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document, encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
