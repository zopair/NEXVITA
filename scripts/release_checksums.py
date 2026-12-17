#!/usr/bin/env python3
"""Write or check SHA-256 checksums for the files a reviewer needs to verify a release.

Standard library only. The list below is the released artifact set; it is
deliberately small and stable so a reviewer can check the exact files that carry
the claims in the README and in the release notes.

    python3 scripts/release_checksums.py            # write release/SHA256SUMS
    python3 scripts/release_checksums.py --check    # fail if a file changed or is missing
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ARTIFACTS = [
    "README.md",
    "CHANGELOG.md",
    "docs/THREAT_MODEL.md",
    "docs/ACCOUNTABLE_AI_EXECUTION.md",
    "reports/G2_EXECUTION_SAFETY_BENCHMARK.md",
    "reports/g2-execution-safety-benchmark.json",
]


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def sbom_path() -> str | None:
    candidates = sorted((ROOT / "sbom").glob("nexvita-*.cdx.json"))
    return str(candidates[-1].relative_to(ROOT)) if candidates else None


def render() -> str:
    artifacts = list(ARTIFACTS)
    sbom = sbom_path()
    if sbom:
        artifacts.append(sbom)
    lines = []
    for relative in artifacts:
        path = ROOT / relative
        if not path.is_file():
            raise SystemExit(f"missing release artifact: {relative}")
        lines.append(f"{digest(path)}  {relative}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    target = ROOT / "release" / "SHA256SUMS"
    document = render()
    if "--check" in argv:
        if not target.is_file():
            print("FAIL release/SHA256SUMS is missing")
            return 1
        if target.read_text(encoding="utf-8") != document:
            print("FAIL release/SHA256SUMS is stale; run python3 scripts/release_checksums.py")
            return 1
        print("PASS release checksums are current")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(document, encoding="utf-8")
    print(f"wrote {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
