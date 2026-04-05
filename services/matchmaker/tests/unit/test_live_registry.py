"""Unit tests for LiveGameRegistry (Phase 5 D-03, RESEARCH.md Pattern 13 + Pitfall 8)."""
from __future__ import annotations

from types import SimpleNamespace

import chess

from src.live_registry import LiveGameRegistry


def _fake_runner(game_id: str, fen: str = chess.STARTING_FEN):
    """Build a GameRunner-shaped SimpleNamespace.

    snapshot() is a real callable so registry.snapshot() calls it as it
    would on a real GameRunner.
    """
    runner = SimpleNamespace()
    runner.id = game_id

    def _snapshot():
        return {
            "game_id": game_id,
            "white": "white-engine",
            "black": "black-engine",
            "fen": fen,
            "last_move_uci": None,
            "last_move_san": None,
            "move_number": 1,
            "last_eval_cp": None,
            "started_at": "2026-04-05T12:00:00+00:00",
        }

    runner.snapshot = _snapshot
    return runner


async def test_empty_snapshot():
    registry = LiveGameRegistry()
    assert await registry.snapshot() == []


async def test_add_and_snapshot_returns_required_keys():
    registry = LiveGameRegistry()
    runner = _fake_runner("g-1")
    await registry.add(runner)
    snap = await registry.snapshot()
    assert len(snap) == 1
    required = {
        "game_id",
        "white",
        "black",
        "fen",
        "last_move_uci",
        "last_move_san",
        "move_number",
        "last_eval_cp",
        "started_at",
    }
    assert set(snap[0].keys()) == required
    assert snap[0]["game_id"] == "g-1"


async def test_remove_empties_registry():
    registry = LiveGameRegistry()
    runner = _fake_runner("g-1")
    await registry.add(runner)
    await registry.remove("g-1")
    assert await registry.snapshot() == []


async def test_remove_unknown_is_noop():
    registry = LiveGameRegistry()
    await registry.remove("does-not-exist")  # should not raise


async def test_snapshot_multiple_games():
    registry = LiveGameRegistry()
    await registry.add(_fake_runner("g-1"))
    await registry.add(_fake_runner("g-2"))
    snap = await registry.snapshot()
    ids = sorted(s["game_id"] for s in snap)
    assert ids == ["g-1", "g-2"]


async def test_active_count():
    registry = LiveGameRegistry()
    assert registry.active_count() == 0
    await registry.add(_fake_runner("g-1"))
    assert registry.active_count() == 1


# GameRunner.snapshot() tests — exercising the real GameRunner class
def test_runner_snapshot_shape():
    """Ensure real GameRunner.snapshot() returns correct keys (synchronous)."""
    from src.game.runner import GameRunner
    from src.game.models import EngineEndpoint, GameConfig

    config = GameConfig(
        white=EngineEndpoint(name="white-engine", url="http://w"),
        black=EngineEndpoint(name="black-engine", url="http://b"),
    )
    runner = GameRunner(config)
    snap = runner.snapshot()
    assert snap["game_id"] == runner.id
    assert snap["white"] == "white-engine"
    assert snap["black"] == "black-engine"
    assert snap["move_number"] == 1  # fresh board, fullmove_number starts at 1
    assert snap["last_move_uci"] is None
    assert snap["last_move_san"] is None
    assert snap["last_eval_cp"] is None
    assert "T" in snap["started_at"]  # ISO8601 contains T separator


def test_runner_snapshot_after_board_move():
    """After pushing a move directly, snapshot reflects new FEN."""
    from src.game.runner import GameRunner
    from src.game.models import EngineEndpoint, GameConfig

    config = GameConfig(
        white=EngineEndpoint(name="w", url="http://w"),
        black=EngineEndpoint(name="b", url="http://b"),
    )
    runner = GameRunner(config)
    runner.board.push_san("e4")
    snap = runner.snapshot()
    # After 1.e4 the fen begins with the move-affected rank structure
    assert "rnbqkbnr" in snap["fen"]
    assert snap["fen"] != chess.STARTING_FEN


def test_runner_snapshot_last_eval_reflects_last_move_record():
    """If runner.moves has a MoveRecord, snapshot surfaces eval_cp/uci/san."""
    from src.game.runner import GameRunner
    from src.game.models import EngineEndpoint, GameConfig, MoveRecord

    config = GameConfig(
        white=EngineEndpoint(name="w", url="http://w"),
        black=EngineEndpoint(name="b", url="http://b"),
    )
    runner = GameRunner(config)
    runner.moves.append(
        MoveRecord(
            move_number=1,
            color="white",
            move_uci="e2e4",
            move_san="e4",
            fen_after="x",
            eval_cp=42,
            depth=12,
            time_ms=100,
        )
    )
    snap = runner.snapshot()
    assert snap["last_eval_cp"] == 42
    assert snap["last_move_uci"] == "e2e4"
    assert snap["last_move_san"] == "e4"
