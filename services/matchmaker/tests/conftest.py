"""Shared test fixtures for matchmaker tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Ensure matchmaker src is importable from tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.engine_pool import EngineEntry


@pytest.fixture
def engine_entries() -> list[EngineEntry]:
    """Four engine entries for pool tests."""
    return [
        EngineEntry(name="stockfish", url="http://stockfish:8000"),
        EngineEntry(name="ethereal", url="http://ethereal:8000"),
        EngineEntry(name="gnuchess", url="http://gnuchess:8000"),
        EngineEntry(name="arasan", url="http://arasan:8000"),
    ]


@pytest.fixture
def engine_names() -> list[str]:
    """Four engine names for scheduler tests."""
    return ["stockfish", "ethereal", "gnuchess", "arasan"]
