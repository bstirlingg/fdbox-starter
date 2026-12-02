"""Generate the Gullwing world into data/."""

from __future__ import annotations

import argparse
from pathlib import Path

from data_gen.world import generate


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate the Gullwing Energy synthetic world")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Directory for DBs, JSON and PDFs",
    )
    args = parser.parse_args(argv)
    print(generate(args.output).line())


if __name__ == "__main__":
    main()
