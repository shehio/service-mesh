"""Shared pytest fixtures for api tests.

- `client`: httpx.AsyncClient with ASGITransport (no running server)
- `mock_session_factory`: callable returning async context manager yielding a mock AsyncSession
- `mock_es_client`: AsyncMock-wrapped ES client
Pattern derived from services/analyzer/tests/conftest.py + RESEARCH.md Pattern 8.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
def mock_session():
    session = MagicMock()
    session.commit = AsyncMock()
    session.execute = AsyncMock()
    session.scalar = AsyncMock()
    session.scalars = AsyncMock()
    session.stream_scalars = AsyncMock()
    session.close = AsyncMock()
    return session


@pytest.fixture
def mock_session_factory(mock_session):
    @asynccontextmanager
    async def _factory():
        yield mock_session

    return _factory


@pytest.fixture
def mock_es_client():
    es = MagicMock()
    es.search = AsyncMock()
    es.close = AsyncMock()
    return es


@pytest.fixture
async def client(mock_session_factory, mock_es_client):
    # Import here so the app module is only imported once pytest collection starts
    from src.main import app

    # Stash fakes on app.state — lifespan will not run in ASGITransport, so we inject manually
    app.state.session_factory = mock_session_factory
    app.state.es_client = mock_es_client
    app.state.matchmaker_client = MagicMock()
    app.state.settings = SimpleNamespace()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
