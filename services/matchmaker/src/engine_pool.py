"""Engine pool with asyncio.Lock-protected busy/free tracking.

Manages a registry of engine endpoints and their availability state.
Engines are acquired in pairs for games and released when games complete.
The asyncio.Lock prevents race conditions in concurrent game scheduling (D-03).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass
class EngineEntry:
    """A registered engine with its endpoint and availability state."""

    name: str
    url: str
    busy: bool = False


class EnginePool:
    """Thread-safe pool of chess engines with acquire/release semantics.

    Uses asyncio.Lock to ensure atomic state transitions, preventing
    double-booking when multiple games are scheduled concurrently (D-02).
    """

    def __init__(self, engines: list[EngineEntry]) -> None:
        self._engines: dict[str, EngineEntry] = {e.name: e for e in engines}
        self._lock = asyncio.Lock()

    @property
    def engine_names(self) -> list[str]:
        """Return list of all registered engine names."""
        return list(self._engines.keys())

    @property
    def size(self) -> int:
        """Return total number of registered engines."""
        return len(self._engines)

    async def acquire_pair(
        self, white_name: str, black_name: str
    ) -> tuple[EngineEntry, EngineEntry] | None:
        """Atomically acquire two engines for a game.

        Returns the (white, black) EngineEntry tuple if both are free,
        or None if either is busy or not found. The lock ensures no
        other coroutine can acquire the same engines between the check
        and the state update.

        Args:
            white_name: Name of the engine to play white.
            black_name: Name of the engine to play black.

        Returns:
            Tuple of (white, black) EngineEntry if both free, None otherwise.
        """
        async with self._lock:
            white = self._engines.get(white_name)
            black = self._engines.get(black_name)
            if white and black and not white.busy and not black.busy:
                white.busy = True
                black.busy = True
                return (white, black)
            return None

    async def release(self, *names: str) -> None:
        """Release engines back to the free pool.

        Args:
            names: One or more engine names to release.
        """
        async with self._lock:
            for name in names:
                if name in self._engines:
                    self._engines[name].busy = False

    async def free_count(self) -> int:
        """Return number of free (non-busy) engines."""
        async with self._lock:
            return sum(1 for e in self._engines.values() if not e.busy)

    async def is_free(self, name: str) -> bool:
        """Check if a specific engine is free.

        Args:
            name: Engine name to check.

        Returns:
            True if engine exists and is not busy, False otherwise.
        """
        async with self._lock:
            e = self._engines.get(name)
            return e is not None and not e.busy
