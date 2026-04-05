"""In-memory registry of active GameRunner tasks for the /live-games endpoint.

Phase 5 D-03, D-04a: the registry is populated from _run_game when a
GameRunner is spawned and drained when it completes. snapshot() provides
a consistent list of live game states to the GET /live-games endpoint.

Lock discipline (RESEARCH.md Pitfall 8): snapshot() copies the runner
list under the lock but calls runner.snapshot() OUTSIDE the lock, because
GameRunner.snapshot() is synchronous and the lock should be held for
microseconds -- never across awaits or python-chess method calls.
"""
from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .game.runner import GameRunner


class LiveGameRegistry:
    """Lock-protected registry of active GameRunner instances."""

    def __init__(self) -> None:
        self._games: dict[str, "GameRunner"] = {}
        self._lock = asyncio.Lock()

    async def add(self, runner: "GameRunner") -> None:
        """Register a running game."""
        async with self._lock:
            self._games[runner.id] = runner

    async def remove(self, game_id: str) -> None:
        """Unregister a finished or errored game. No-op if unknown."""
        async with self._lock:
            self._games.pop(game_id, None)

    async def snapshot(self) -> list[dict]:
        """Return a list of live-game snapshot dicts.

        Copies the runner list under the lock, then calls the synchronous
        .snapshot() OUTSIDE the lock (Pitfall 8). runner.snapshot() must
        not await anything -- it only reads self.board.fen(),
        self.board.fullmove_number, and the last MoveRecord.
        """
        async with self._lock:
            runners = list(self._games.values())
        # Outside lock -- snapshot() is synchronous
        return [r.snapshot() for r in runners]

    def active_count(self) -> int:
        """Best-effort active count without awaiting the lock (for /status)."""
        return len(self._games)
