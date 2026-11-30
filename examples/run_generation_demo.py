"""Run the reproducible NEXVITA synthetic generational-memory experiments."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from nexvita_immune.experiment import (
    run_generation_experiment,
    run_repeated_experiment,
)


def main() -> None:
    result = {
        "single_run": run_generation_experiment(seed=20261130),
        "repeated_trials": run_repeated_experiment(
            repetitions=10,
            base_seed=20261130,
        ),
    }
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
