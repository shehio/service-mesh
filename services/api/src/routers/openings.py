"""Openings router (API-04 — ECO-classified W/D/L per engine).

Per RESEARCH.md Open Question 3, this endpoint ships for API contract
completeness even though no DASH-0X route currently consumes it. The dashboard
may surface it later.

Aggregation groups by (opening_eco, white) and counts results from the white
side perspective. Games with `opening_eco IS NULL` or `result = '*'` are
excluded.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import GameModel
from src.db.session import get_session
from src.schemas.ratings import OpeningStatsRow

router = APIRouter(tags=["analytics"])


@router.get("/openings", response_model=list[OpeningStatsRow])
async def get_opening_stats(
    session: AsyncSession = Depends(get_session),
) -> list[OpeningStatsRow]:
    """Return W/D/L per (opening_eco, engine) across all completed games."""
    white_wins = func.sum(case((GameModel.result == "1-0", 1), else_=0))
    white_losses = func.sum(case((GameModel.result == "0-1", 1), else_=0))
    draws = func.sum(case((GameModel.result == "1/2-1/2", 1), else_=0))

    stmt = (
        select(
            GameModel.opening_eco.label("opening_eco"),
            GameModel.white.label("engine"),
            white_wins.label("wins"),
            white_losses.label("losses"),
            draws.label("draws"),
            func.count().label("games"),
        )
        .where(
            and_(
                GameModel.result != "*",
                GameModel.opening_eco.isnot(None),
            )
        )
        .group_by(GameModel.opening_eco, GameModel.white)
    )
    result = await session.execute(stmt)
    return [
        OpeningStatsRow(
            opening_eco=row.opening_eco,
            engine=row.engine,
            wins=int(row.wins or 0),
            losses=int(row.losses or 0),
            draws=int(row.draws or 0),
            games=int(row.games),
        )
        for row in result.all()
    ]
