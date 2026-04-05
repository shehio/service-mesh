"""Standings router (API-03).

Per CONTEXT.md D-05, Phase 5 serves CURRENT standings only — no rating
history, no time-series, no snapshot endpoint. One row per engine ordered by
rating DESC with computed rank.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import EngineRatingModel
from src.db.session import get_session
from src.schemas.ratings import StandingsRow

router = APIRouter(tags=["ratings"])


@router.get("/standings", response_model=list[StandingsRow])
async def get_standings(
    session: AsyncSession = Depends(get_session),
) -> list[StandingsRow]:
    """Return engines ordered by rating DESC with name ASC tiebreak and 1-indexed rank."""
    stmt = select(EngineRatingModel).order_by(
        EngineRatingModel.rating.desc(),
        EngineRatingModel.name.asc(),
    )
    result = await session.scalars(stmt)
    rows = list(result)
    return [
        StandingsRow(
            rank=idx + 1,
            name=row.name,
            rating=row.rating,
            games_played=row.games_played,
            wins=row.wins,
            draws=row.draws,
            losses=row.losses,
            updated_at=row.updated_at,
        )
        for idx, row in enumerate(rows)
    ]
