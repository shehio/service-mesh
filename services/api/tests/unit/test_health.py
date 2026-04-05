"""Smoke tests for /health + /ready endpoints (Wave 0)."""
import pytest
from httpx import AsyncClient


async def test_health(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api"}


async def test_ready_key_present(client: AsyncClient):
    response = await client.get("/ready")
    assert response.status_code in (200, 503)
    body = response.json()
    assert "status" in body
