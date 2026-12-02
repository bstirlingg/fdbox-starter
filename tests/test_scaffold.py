"""Phase 0 scaffold check: every workspace package is installed into the environment."""

import importlib

import pytest

PACKAGES = ["agent", "data_gen", "evals", "exporter", "mcp_server", "ontology", "systems"]


@pytest.mark.parametrize("name", PACKAGES)
def test_workspace_package_is_installed(name: str) -> None:
    module = importlib.import_module(name)
    # The repo root has a directory named after each package. When the repo root is on sys.path
    # (e.g. `python -m pytest`) and the package is not installed, Python imports that directory
    # as an empty namespace package instead of failing. Namespace packages have no __file__.
    assert module.__file__ is not None
