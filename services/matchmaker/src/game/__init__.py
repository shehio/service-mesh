"""Game subpackage -- preserves Phase 2 game logic (GameRunner, AdjudicationEngine, models).

Adapted from services/game-manager/src/ per D-01 (matchmaker subsumes game-manager).
"""

from .adjudication import AdjudicationEngine
from .models import (
    AdjudicationConfig,
    EngineEndpoint,
    GameConfig,
    GameResult,
    GameState,
    GameSummary,
    MoveRecord,
    TimeControl,
)
from .runner import GameRunner

__all__ = [
    "AdjudicationEngine",
    "AdjudicationConfig",
    "EngineEndpoint",
    "GameConfig",
    "GameResult",
    "GameRunner",
    "GameState",
    "GameSummary",
    "MoveRecord",
    "TimeControl",
]
