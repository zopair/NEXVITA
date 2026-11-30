"""Run the first NEXVITA synthetic generational-memory experiment."""
from __future__ import annotations

import json
from pathlib import Path
from hashlib import sha256

from nexvita_immune.experiment import run_generation_experiment


def main() -> None:
    result = run_generation_experiment()
    output_dir = Path("artifacts")
    output_dir.mkdir(exist_ok=True)
    result_path = output_dir / "generation-experiment.json"
    encoded = json.dumps(result, indent=2, sort_keys=True) + "\n"
    result_path.write_text(encoded, encoding="utf-8")
    digest = sha256(result_path.read_bytes()).hexdigest()
    manifest_path = output_dir / "SHA256SUMS.txt"
    manifest_path.write_text(
        f"{digest}  {result_path.name}\n", encoding="utf-8"
    )
    print(encoded)
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    main()
