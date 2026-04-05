"""Pydantic response models for ratings / standings / cross-table / openings."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class StandingsRow(BaseModel):
    rank: int
    name: str
    rating: int
    games_played: int
    wins: int
    draws: int
    losses: int
    updated_at: datetime


class CrossTableRow(BaseModel):
    white: str
    black: str
    wins: int
    draws: int
    losses: int
    games: int


class OpeningStatsRow(BaseModel):
    opening_eco: str
    engine: str
    wins: int
    draws: int
    losses: int
    games: int
