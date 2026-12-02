"""The same seed rebuilds the same bytes even when hash randomisation differs."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_same_seed_is_byte_identical_across_processes(tmp_path: Path) -> None:
    destinations: list[Path] = []
    for hash_seed in ("1", "2"):
        destination = tmp_path / hash_seed
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = hash_seed
        subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; from pathlib import Path; from data_gen import generate; "
                "generate(Path(sys.argv[1]), with_policies=False)",
                str(destination),
            ],
            check=True,
            env=env,
        )
        destinations.append(destination)
    for name in ("crm.db", "billing.db", "tickets.db", "ground_truth.json"):
        left = (destinations[0] / name).read_bytes()
        right = (destinations[1] / name).read_bytes()
        assert left == right, name
