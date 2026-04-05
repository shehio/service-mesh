"""Shared pytest fixtures for analyzer tests.

Uses SimpleNamespace duck-typing to avoid importing production models in unit
tests (pattern established in services/matchmaker/tests/test_persistence.py).
"""
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def sample_game_id() -> uuid.UUID:
    return uuid.UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def sample_game(sample_game_id):
    """Duck-typed GameModel-ish object for unit tests."""
    return SimpleNamespace(
        id=sample_game_id,
        white="stockfish",
        black="ethereal",
        result="1-0",
        termination="checkmate",
        pgn="[Event \"Test\"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 1-0",
        move_count=6,
        opening_eco=None,
        processed_at=None,
        started_at=datetime(2026, 4, 4, 12, 0, 0, tzinfo=timezone.utc),
        completed_at=datetime(2026, 4, 4, 12, 5, 0, tzinfo=timezone.utc),
    )


@pytest.fixture
def mock_session():
    """Mock AsyncSession — MagicMock for sync methods (add), AsyncMock for async (commit/execute)."""
    session = MagicMock()
    session.commit = AsyncMock()
    session.flush = AsyncMock()
    session.execute = AsyncMock()
    return session
