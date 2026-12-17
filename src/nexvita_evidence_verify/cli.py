"""Command line: nexvita-evidence-verify --run-dir DIR

Exit codes: 0 verified, 1 not verified, 2 usage problem.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .verifier import BundleVerifier, VERIFIER_NAME, VERIFIER_VERSION

EXIT_VERIFIED = 0
EXIT_NOT_VERIFIED = 1
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=VERIFIER_NAME,
        description=(
            "Verify one NEXVITA evidence bundle: manifest hashes, event hash chain, "
            "stage order, incident and identity consistency, and contradictions "
            "between a report and its evidence. Read-only apart from the report it writes."
        ),
        epilog=(
            "examples:\n"
            f"  {VERIFIER_NAME} --run-dir results/2026-12-17T09-00-00Z\n"
            f"  {VERIFIER_NAME} --run-dir results/... --json\n"
            f"  {VERIFIER_NAME} --run-dir results/... --no-write\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"{VERIFIER_NAME} {VERIFIER_VERSION}")
    parser.add_argument("--run-dir", required=True, help="directory holding one run bundle")
    parser.add_argument("--json", action="store_true", help="print the verification report as JSON")
    parser.add_argument("--no-write", action="store_true", help="do not write verification-report.json")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from pathlib import Path as _Path

    if not _Path(args.run_dir).is_dir():
        print(f"{VERIFIER_NAME}: error: {args.run_dir} is not a directory", file=sys.stderr)
        return EXIT_USAGE
    verifier = BundleVerifier(args.run_dir)
    report = verifier.run()
    if not args.no_write:
        verifier.write_report()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"{VERIFIER_NAME} {VERIFIER_VERSION} — {args.run_dir}")
        print(f"  run id      : {report.get('run_id')}")
        print(f"  verified    : {report.get('verified')}")
        print(f"  checks      : {report.get('checks_passed')}/{report.get('checks_total')} passed")
        for check in report.get("checks", []):
            print(f"    [{'ok' if check['passed'] else 'FAIL'}] {check['check']}: {check['detail']}")
        for problem in report.get("problems", []):
            print(f"  problem     : {problem}")
    return EXIT_VERIFIED if report.get("verified") else EXIT_NOT_VERIFIED


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
