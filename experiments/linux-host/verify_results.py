"""Verify one run bundle with the independent verifier.

    python experiments/linux-host/verify_results.py results/<run-id>
    python experiments/linux-host/verify_results.py results/<run-id> --json

Exit codes: 0 verified, 1 not verified, 2 usage problem.
"""
from __future__ import annotations

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nexvita_evidence_verify.cli import main as verifier_main  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(__doc__)
        return 2
    return verifier_main(args)


if __name__ == "__main__":
    sys.exit(main())
