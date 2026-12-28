"""Every scheduled pairing is played, in both colors, and games run concurrently."""

from __future__ import annotations

import asyncio
from collections import Counter
from types import SimpleNamespace

import chess

from src import main
from src.engine_pool import EngineEntry, EnginePool
from src.game import EngineEndpoint, GameConfig, GameRunner
from src.scheduler import RoundRobinScheduler


async def test_no_pairing_is_dropped_with_five_engines(monkeypatch) -> None:
    names = ["a", "b", "c", "d", "e"]
    pool = EnginePool([EngineEntry(name=n, url="") for n in names])
    scheduler = RoundRobinScheduler(names)
    played: Counter = Counter()
    dropped: list[tuple[str, str]] = []
    running = most_running = 0
    round_done = asyncio.Event()

    async def fake_game(pool, white, black, *_args) -> None:
        nonlocal running, most_running
        if await pool.acquire_pair(white, black) is None:
            dropped.append((white, black))
            return
        running += 1
        most_running = max(most_running, running)
        await asyncio.sleep(0)
        played[(white, black)] += 1
        running -= 1
        await pool.release(white, black)
        if sum(played.values()) >= scheduler.round_size:
            round_done.set()

    monkeypatch.setattr(main, "_run_game", fake_game)
    loop = asyncio.create_task(main._matchmaking_loop(
        pool, scheduler, SimpleNamespace(game_delay_seconds=0), None, None, None, None))
    try:
        await asyncio.wait_for(round_done.wait(), timeout=5)
    finally:
        loop.cancel()

    assert dropped == []
    assert most_running == 2
    assert set(played) == {(x, y) for x in names for y in names if x != y}


async def test_black_moves_share_whites_move_number(monkeypatch) -> None:
    white, black = EngineEndpoint(name="w", url=""), EngineEndpoint(name="b", url="")
    runner = GameRunner(GameConfig(white=white, black=black))
    replies = iter(["e2e4", "e7e5", "g1f3", "b8c6"])

    async def reply(*_args) -> dict:
        return {"bestmove": next(replies)}

    monkeypatch.setattr(runner, "_request_move", reply)
    numbers = [
        (await runner._play_move(engine, color)).move_number
        for engine, color in [(white, "white"), (black, "black")] * 2
    ]
    assert numbers == [1, 1, 2, 2]
    assert runner.board.turn == chess.WHITE
