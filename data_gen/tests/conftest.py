"""Shared fixtures for the generated world."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from data_gen.config import load_config
from data_gen.models import GroundTruth
from data_gen.world import generate


@pytest.fixture(scope="module")
def world_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    destination = tmp_path_factory.mktemp("world")
    generate(destination, with_policies=False)
    return destination


@pytest.fixture(scope="module")
def ground_truth(world_dir: Path) -> GroundTruth:
    payload = (world_dir / "ground_truth.json").read_text(encoding="utf-8")
    return GroundTruth.model_validate_json(payload)


@pytest.fixture(scope="module")
def config():
    return load_config()


def query(database: Path, sql: str) -> list[sqlite3.Row]:
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    try:
        return list(connection.execute(sql))
    finally:
        connection.close()
