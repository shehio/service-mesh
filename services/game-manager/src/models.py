"""Game manager data models for game state, configuration, and results."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class EngineEndpoint(BaseModel):
    """An engine service endpoint."""

    name: str
    url: str  # e.g. "http://stockfish.chess-engines.svc.cluster.local:8000"


class TimeControl(BaseModel):
    """Time control configuration for a game."""

    mode: Literal["fixed", "classical"] = "fixed"
    movetime: int = 1000  # ms, for fixed mode (per D-16)
    wtime: int = 60000  # ms, white time for classical
    btime: int = 60000  # ms, black time for classical
    winc: int = 0  # ms, white increment
    binc: int = 0  # ms, black increment


class AdjudicationConfig(BaseModel):
    """Adjudication thresholds (per D-13, D-14, D-15)."""

    # Draw adjudication
    draw_enabled: bool = True
    draw_score_threshold: int = 10  # centipawns -- both engines within +/- this
    draw_move_count: int = 10  # consecutive moves both near 0
    draw_min_move: int = 40  # don't adjudicate before this move number

    # Resignation adjudication
    resign_enabled: bool = True
    resign_score_threshold: int = -500  # centipawns -- losing side below this
    resign_move_count: int = 5  # consecutive moves below threshold
    resign_min_move: int = 40


class GameConfig(BaseModel):
    """Configuration for a single game."""

    white: EngineEndpoint
    black: EngineEndpoint
    time_control: TimeControl = TimeControl()
    adjudication: AdjudicationConfig = AdjudicationConfig()


class MoveRecord(BaseModel):
    """Record of a single move with evaluation data."""

    move_number: int
    color: Literal["white", "black"]
    move_uci: str  # e.g. "e2e4"
    move_san: str  # e.g. "e4"
    fen_after: str
    eval_cp: int | None = None  # normalized to white's perspective
    depth: int = 0
    pv: str = ""
    nodes: int = 0
    nps: int = 0
    time_ms: int = 0


class GameResult(BaseModel):
    """Result of a completed game."""

    result: Literal["1-0", "0-1", "1/2-1/2", "*"]
    termination: str
    # Valid terminations: checkmate, stalemate, threefold_repetition,
    # fivefold_repetition, fifty_move_rule, seventy_five_move_rule,
    # insufficient_material, draw_adjudication, resign_adjudication,
    # time_forfeit, illegal_move, error
    move_count: int


class GameState(BaseModel):
    """Full state of a game (in progress or completed)."""

    id: str  # UUID
    config: GameConfig
    status: Literal["pending", "running", "completed"] = "pending"
    result: GameResult | None = None
    moves: list[MoveRecord] = []
    pgn: str = ""
    started_at: str | None = None
    completed_at: str | None = None


class GameSummary(BaseModel):
    """Summary of a game for list endpoints."""

    id: str
    white: str
    black: str
    result: str
    termination: str
    move_count: int
    started_at: str | None = None
    completed_at: str | None = None
