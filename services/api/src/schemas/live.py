"""Pydantic response model for /api/v1/live-games (Phase 5 D-03).

Mirrors the dict shape returned by matchmaker's GameRunner.snapshot() so
the api service can validate matchmaker payloads if stricter checks are
ever enabled. Today the /live-games proxy returns JSON verbatim without
running it through the model to avoid the extra allocation on the hot
1.5s poll path (see RESEARCH.md Pitfall 5).
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class LiveGame(BaseModel):
    game_id: str
    white: str
    black: str
    fen: str
    last_move_uci: Optional[str] = None
    last_move_san: Optional[str] = None
    move_number: int
    last_eval_cp: Optional[int] = None
    started_at: str
