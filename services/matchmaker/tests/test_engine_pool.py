"""Tests for engine pool with asyncio.Lock-protected busy/free tracking.

Covers MATCH-01: continuous matchmaking with engine availability tracking.
"""

from __future__ import annotations

import asyncio

import pytest

from src.engine_pool import EngineEntry, EnginePool


class TestEnginePoolAcquire:
    """Tests for acquiring engine pairs."""

    async def test_acquire_pair_success(self, engine_entries: list[EngineEntry]) -> None:
        """Acquire a pair of free engines -- both should be marked busy."""
        pool = EnginePool(engine_entries)

        result = await pool.acquire_pair("stockfish", "ethereal")

        assert result is not None
        white, black = result
        assert white.name == "stockfish"
        assert black.name == "ethereal"
        assert white.busy is True
        assert black.busy is True

    async def test_acquire_pair_one_busy(self, engine_entries: list[EngineEntry]) -> None:
        """If one engine is already busy, acquire_pair returns None."""
        pool = EnginePool(engine_entries)

        # Acquire stockfish in a pair first
        await pool.acquire_pair("stockfish", "ethereal")

        # Try to acquire stockfish again with a different partner
        result = await pool.acquire_pair("stockfish", "gnuchess")
        assert result is None

    async def test_acquire_pair_unknown_engine(self, engine_entries: list[EngineEntry]) -> None:
        """Unknown engine name returns None."""
        pool = EnginePool(engine_entries)

        result = await pool.acquire_pair("stockfish", "unknown_engine")
        assert result is None

    async def test_acquire_pair_both_unknown(self, engine_entries: list[EngineEntry]) -> None:
        """Both unknown engine names returns None."""
        pool = EnginePool(engine_entries)

        result = await pool.acquire_pair("unknown1", "unknown2")
        assert result is None


class TestEnginePoolRelease:
    """Tests for releasing engines back to pool."""

    async def test_release(self, engine_entries: list[EngineEntry]) -> None:
        """Released engines become free again."""
        pool = EnginePool(engine_entries)

        await pool.acquire_pair("stockfish", "ethereal")

        # Both should be busy
        assert await pool.is_free("stockfish") is False
        assert await pool.is_free("ethereal") is False

        # Release them
        await pool.release("stockfish", "ethereal")

        # Now free
        assert await pool.is_free("stockfish") is True
        assert await pool.is_free("ethereal") is True

    async def test_release_unknown_engine(self, engine_entries: list[EngineEntry]) -> None:
        """Releasing an unknown engine name is a no-op (no error)."""
        pool = EnginePool(engine_entries)
        await pool.release("nonexistent")  # Should not raise


class TestEnginePoolCounting:
    """Tests for free count and size tracking."""

    async def test_free_count(self, engine_entries: list[EngineEntry]) -> None:
        """Free count decreases when engines are acquired and increases on release."""
        pool = EnginePool(engine_entries)

        assert await pool.free_count() == 4

        await pool.acquire_pair("stockfish", "ethereal")
        assert await pool.free_count() == 2

        await pool.release("stockfish", "ethereal")
        assert await pool.free_count() == 4

    async def test_size(self, engine_entries: list[EngineEntry]) -> None:
        """Pool size reflects total registered engines."""
        pool = EnginePool(engine_entries)
        assert pool.size == 4

    async def test_engine_names(self, engine_entries: list[EngineEntry]) -> None:
        """Engine names returns all registered names."""
        pool = EnginePool(engine_entries)
        names = pool.engine_names
        assert len(names) == 4
        assert "stockfish" in names
        assert "ethereal" in names


class TestEnginePoolDoubleBooking:
    """Tests for double-booking prevention under concurrency."""

    async def test_double_booking_prevention(self, engine_entries: list[EngineEntry]) -> None:
        """Concurrent acquire_pair calls for overlapping engines -- only one succeeds."""
        pool = EnginePool(engine_entries)

        # Run two acquires concurrently, both wanting stockfish
        results = await asyncio.gather(
            pool.acquire_pair("stockfish", "ethereal"),
            pool.acquire_pair("stockfish", "gnuchess"),
        )

        # Exactly one should succeed, one should fail
        successes = [r for r in results if r is not None]
        failures = [r for r in results if r is None]

        assert len(successes) == 1
        assert len(failures) == 1

    async def test_concurrent_non_overlapping_pairs(self, engine_entries: list[EngineEntry]) -> None:
        """Concurrent acquire_pair for non-overlapping engines -- both succeed."""
        pool = EnginePool(engine_entries)

        results = await asyncio.gather(
            pool.acquire_pair("stockfish", "ethereal"),
            pool.acquire_pair("gnuchess", "arasan"),
        )

        # Both should succeed (no overlap)
        successes = [r for r in results if r is not None]
        assert len(successes) == 2
