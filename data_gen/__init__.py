"""Let pytest's importlib mode treat this directory as the data_gen package.

The installable package lives in src/data_gen. This directory has the same name and is not
itself a package. Importing data_gen/tests would otherwise register an empty namespace called
data_gen and hide the real one. Point that module at the source tree.
"""

from pathlib import Path

__path__ = [str(Path(__file__).resolve().parent / "src" / "data_gen")]

from data_gen.world import generate  # noqa: E402

__all__ = ["generate"]
