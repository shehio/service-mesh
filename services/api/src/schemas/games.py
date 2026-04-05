"""Pydantic response models for game endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class MoveOut(BaseModel):
    move_number: int
    color: str
    move_uci: str
    move_san: str
    fen_after: str
    eval_cp: Optional[int] = None
    depth: int
    time_ms: int


class GameSummary(BaseModel):
    id: UUID
    white: str
    black: str
    result: str
    termination: str
    move_count: int
    opening_eco: Optional[str] = None
    started_at: datetime
    completed_at: datetime


class GameDetail(GameSummary):
    pgn: str
    time_control: Optional[dict] = None
    moves: list[MoveOut]


class PaginatedGames(BaseModel):
    items: list[GameSummary]
    total: int
    offset: int
    limit: int
