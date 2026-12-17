#!/usr/bin/env python3
"""Structural checks for the NEXVITA presentation layer.

Standard library only. Checks that the banner is a parsable SVG with the required
text and palette, that CITATION.cff has the structure the Citation File Format
requires (a structural subset check, not a full CFF schema validation), and that
every internal Markdown and HTML link in the presentation documents resolves to a
file that exists on this branch.

Exit code 0 means every check passed. Exit code 1 lists what failed.
"""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BANNER = ROOT / "assets" / "nexvita-banner.svg"
CITATION = ROOT / "CITATION.cff"
README = ROOT / "README.md"

REQUIRED_FILES = [
    "README.md",
    "llms.txt",
    "REPRODUCIBILITY.md",
    "CITATION.cff",
    "NOTICE",
    "SECURITY.md",
    "assets/nexvita-banner.svg",
    "docs/THREAT_MODEL.md",
    "docs/ACCOUNTABLE_AI_EXECUTION.md",
    "reports/G2_EXECUTION_SAFETY_BENCHMARK.md",
    "reports/g2-execution-safety-benchmark.json",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "LICENSING.md",
    "release/SHA256SUMS",
    ".github/CODEOWNERS",
    ".github/pull_request_template.md",
    ".github/dependabot.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/workflows/ci.yml",
    "scripts/generate_sbom.py",
    "scripts/release_checksums.py",
]

LINK_DOCUMENTS = [
    "README.md",
    "REPRODUCIBILITY.md",
    "SECURITY.md",
    "NOTICE",
    "llms.txt",
    "CITATION.cff",
    "docs/ACCOUNTABLE_AI_EXECUTION.md",
    "docs/THREAT_MODEL.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSING.md",
]

BANNER_TEXT = [
    "NEXVITA",
    "Execution Safety Gate for AI Agents",
    "EXECUTE_LEAST_DESTRUCTIVE",
    "REQUEST_SAFE_PROBE",
    "ABSTAIN_AND_ESCALATE",
]

BANNER_COLOURS = ["#0a0a0c", "#d4af37", "#ffffff"]

MERMAID_TOKENS = [
    "Action Request",
    "Diagnostic Gate",
    "Safe Abstention Gate",
    "EXECUTE_LEAST_DESTRUCTIVE",
    "REQUEST_SAFE_PROBE",
    "ABSTAIN_AND_ESCALATE",
    "Functional Verifier",
    "Evidence Vault",
]

failures: list[str] = []
passes: list[str] = []


def ok(message: str) -> None:
    passes.append(message)


def fail(message: str) -> None:
    failures.append(message)


def check_required_files() -> None:
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).is_file()]
    for name in missing:
        fail(f"required file is missing: {name}")
    if not missing:
        ok(f"all {len(REQUIRED_FILES)} required files exist")


def check_banner() -> None:
    if not BANNER.is_file():
        fail("assets/nexvita-banner.svg is missing")
        return
    try:
        root = ET.parse(BANNER).getroot()
    except ET.ParseError as error:
        fail(f"assets/nexvita-banner.svg does not parse as XML: {error}")
        return
    if not root.tag.endswith("svg"):
        fail(f"banner root element is {root.tag!r}, expected an svg element")
        return
    for attribute in ("viewBox", "width", "height"):
        if attribute not in root.attrib:
            fail(f"banner is missing the {attribute} attribute")
    if "title" not in {child.tag.split("}")[-1] for child in root}:
        fail("banner has no <title> element for screen readers")
    visible = " ".join("".join(root.itertext()).split())
    for needle in BANNER_TEXT:
        if needle not in visible:
            fail(f"banner text is missing: {needle!r}")
    raw = BANNER.read_text(encoding="utf-8").lower()
    for colour in BANNER_COLOURS:
        if colour not in raw:
            fail(f"banner palette is missing {colour}")
    ok("banner parses as SVG with the required text, title and palette")


def check_citation() -> None:
    if not CITATION.is_file():
        fail("CITATION.cff is missing")
        return
    raw = CITATION.read_text(encoding="utf-8")
    top_level = [
        line.split(":", 1)[0]
        for line in raw.splitlines()
        if line and not line[0].isspace() and not line.startswith(("-", "#")) and ":" in line
    ]
    for key in ("cff-version", "message", "title", "authors", "type"):
        if key not in top_level:
            fail(f"CITATION.cff is missing the top-level key {key!r}")
    if not re.search(r"^cff-version:\s*1\.2\.0\s*$", raw, re.MULTILINE):
        fail("CITATION.cff must declare cff-version 1.2.0")
    if not re.search(r"^\s*-\s*family-names:\s*\S", raw, re.MULTILINE):
        fail("CITATION.cff has no author with family-names")
    if not re.search(r"^\s*given-names:\s*\S", raw, re.MULTILINE):
        fail("CITATION.cff has no author with given-names")
    if not re.search(r'^date-released:\s*"?\d{4}-\d{2}-\d{2}"?\s*$', raw, re.MULTILINE):
        fail("CITATION.cff has no valid date-released (YYYY-MM-DD)")
    if "Zopair" not in raw:
        fail("CITATION.cff does not name the author")
    ok("CITATION.cff has the required Citation File Format structure")


def slugify(heading: str) -> str:
    slug = heading.strip().lower()
    slug = re.sub(r"[^\w\s-]", "", slug, flags=re.UNICODE)
    return re.sub(r"\s+", "-", slug).strip("-")


def headings_of(text: str) -> set[str]:
    return {
        slugify(match.group(2))
        for match in re.finditer(r"^(#{1,6})\s+(.*)$", text, re.MULTILINE)
    }


FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.DOTALL | re.MULTILINE)
MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_LINK = re.compile(r'(?:src|href)="([^"]+)"')


def check_links() -> None:
    checked = 0
    for relative in LINK_DOCUMENTS:
        path = ROOT / relative
        if not path.is_file():
            continue
        text = FENCE.sub("", path.read_text(encoding="utf-8"))
        anchors = headings_of(path.read_text(encoding="utf-8"))
        targets = MARKDOWN_LINK.findall(text) + HTML_LINK.findall(text)
        for target in targets:
            if target.startswith(("http://", "https://", "mailto:", "tel:", "sms:")):
                continue
            checked += 1
            file_part, _, anchor = target.partition("#")
            if not file_part:
                if anchor and anchor not in anchors:
                    fail(f"{relative}: anchor #{anchor} does not match any heading in the same file")
                continue
            resolved = (path.parent / file_part).resolve()
            if not resolved.exists():
                fail(f"{relative}: link target does not exist: {target}")
                continue
            if anchor and resolved.suffix == ".md":
                if anchor not in headings_of(resolved.read_text(encoding="utf-8")):
                    fail(f"{relative}: anchor #{anchor} does not match any heading in {file_part}")
    ok(f"checked {checked} internal links across {len(LINK_DOCUMENTS)} documents")


def check_readme_contract() -> None:
    if not README.is_file():
        fail("README.md is missing")
        return
    raw = README.read_text(encoding="utf-8")
    if "assets/nexvita-banner.svg" not in raw:
        fail("README.md does not embed assets/nexvita-banner.svg")
    if "actions/workflows/ci.yml/badge.svg" not in raw:
        fail("README.md does not carry the CI status badge")
    if "NEXVITA - Controlled Execution. Verifiable Recovery." not in raw:
        fail("README.md does not carry the required positioning line")
    for heading in ("Why NEXVITA?", "How the gate decides", "Quickstart", "Evidence and honest limits", "Non-Claims", "License"):
        if f"## {heading}" not in raw:
            fail(f"README.md is missing the section '## {heading}'")
    mermaid = re.search(r"```mermaid\n(.*?)```", raw, re.DOTALL)
    if not mermaid:
        fail("README.md has no Mermaid diagram")
    else:
        for token in MERMAID_TOKENS:
            if token not in mermaid.group(1):
                fail(f"Mermaid diagram is missing the node text {token!r}")
    for link in ("docs/THREAT_MODEL.md", "docs/ACCOUNTABLE_AI_EXECUTION.md", "reports/G2_EXECUTION_SAFETY_BENCHMARK.md"):
        if link not in raw:
            fail(f"README.md does not link {link}")
    if "synthetic" not in raw.lower():
        fail("README.md does not state that the comparison results are synthetic")
    ok("README.md carries the banner, badge, positioning line, sections, Mermaid diagram and required links")


def check_versions() -> None:
    def search(path: Path, pattern: str) -> str | None:
        if not path.is_file():
            return None
        match = re.search(pattern, path.read_text(encoding="utf-8"), re.MULTILINE)
        return match.group(1) if match else None

    pyproject = search(ROOT / "pyproject.toml", r'^version\s*=\s*"([^"]+)"')
    citation = search(ROOT / "CITATION.cff", r'^version:\s*"?([^"\n]+)"?\s*$')
    changelog = search(ROOT / "CHANGELOG.md", r'^## \[([0-9][^\]]*)\] - ')
    sboms = sorted((ROOT / "sbom").glob("nexvita-*.cdx.json"))
    sbom_version = None
    if sboms:
        try:
            document = json.loads(sboms[-1].read_text(encoding="utf-8"))
            sbom_version = document["metadata"]["component"]["version"]
        except (ValueError, KeyError):
            sbom_version = None
        expected_name = f"nexvita-{pyproject}.cdx.json"
        if sboms[-1].name != expected_name:
            fail(f"SBOM file is {sboms[-1].name}, expected {expected_name}")
    else:
        fail("no SBOM file found in sbom/")

    seen = {"pyproject.toml": pyproject, "CITATION.cff": citation, "CHANGELOG.md": changelog, "sbom": sbom_version}
    missing = [name for name, value in seen.items() if not value]
    if missing:
        fail(f"could not read a version from: {', '.join(missing)}")
        return
    if len(set(seen.values())) != 1:
        fail(f"version drift: {seen}")
        return
    if f"v{pyproject}" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        fail(f"README.md does not name the current release v{pyproject}")
    ok(f"version {pyproject} is consistent across pyproject, CITATION, CHANGELOG, SBOM and README")


def main() -> int:
    check_required_files()
    check_banner()
    check_citation()
    check_links()
    check_readme_contract()
    check_versions()

    for message in passes:
        print(f"PASS {message}")
    for message in failures:
        print(f"FAIL {message}")
    if failures:
        print(f"\n{len(failures)} check(s) failed")
        return 1
    print(f"\nall {len(passes)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
