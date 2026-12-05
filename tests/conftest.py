from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from valueprop.loader import load_criteria, load_propositions

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def data(root: Path):
    constraints, absolutes, props = load_propositions(root / "data" / "propositions.yaml")
    crit = load_criteria(root / "data" / "criteria.yaml")
    return constraints, absolutes, props, crit


@pytest.fixture()
def sandbox(tmp_path: Path, root: Path) -> Path:
    shutil.copytree(root / "data", tmp_path / "data")
    (tmp_path / "deliverables").mkdir()
    return tmp_path
