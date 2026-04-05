"""Cross-table router (API-04 / DASH-05).

Per CONTEXT.md "Claude's Discretion": cross-table is computed on the fly via
SQL `GROUP BY white, black` aggregation. In-flight games (result="*") are
excluded.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import GameModel
from src.db.session import get_session
from src.schemas.ratings import CrossTableRow

router = APIRouter(tags=["ratings"])


@router.get("/cross-table", response_model=list[CrossTableRow])
async def get_cross_table(
    session: AsyncSession = Depends(get_session),
) -> list[CrossTableRow]:
    """Return W/D/L per (white, black) engine pair across all completed games."""
    wins_case = func.sum(case((GameModel.result == "1-0", 1), else_=0))
    losses_case = func.sum(case((GameModel.result == "0-1", 1), else_=0))
    draws_case = func.sum(case((GameModel.result == "1/2-1/2", 1), else_=0))

    stmt = (
        select(
            GameModel.white.label("white"),
            GameModel.black.label("black"),
            wins_case.label("wins"),
            losses_case.label("losses"),
            draws_case.label("draws"),
            func.count().label("games"),
        )
        .where(GameModel.result != "*")
        .group_by(GameModel.white, GameModel.black)
    )
    result = await session.execute(stmt)
    return [
        CrossTableRow(
            white=row.white,
            black=row.black,
            wins=int(row.wins or 0),
            losses=int(row.losses or 0),
            draws=int(row.draws or 0),
            games=int(row.games),
        )
        for row in result.all()
    ]
