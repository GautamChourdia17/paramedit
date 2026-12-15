"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from paramedit.engine import EditEngine
from paramedit.types import EditOptions


@pytest.fixture
def tmp_workspace(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture
def engine(tmp_workspace: Path) -> EditEngine:
    return EditEngine(workspace=tmp_workspace)


@pytest.fixture
def opts(tmp_workspace: Path) -> EditOptions:
    return EditOptions(workspace=tmp_workspace, backup=True, overwrite=False)
