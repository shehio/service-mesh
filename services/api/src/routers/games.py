"""Games router — detail + single-game PGN.

The list endpoint (`GET /games`) and bulk PGN export live in plan 05-02.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.db.models import GameModel
from src.db.session import get_session
from src.schemas.games import GameDetail, MoveOut

router = APIRouter(tags=["games"])


@router.get("/games/{game_id}", response_model=GameDetail)
async def get_game_detail(
    game_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> GameDetail:
    """Return full game detail with all moves (PG-backed per RESEARCH.md Pattern 4).

    selectinload is safe here because we're loading exactly one game; Pitfall 4
    warns against using selectinload on the list endpoint (05-02), not here.
    """
    stmt = (
        select(GameModel)
        .options(selectinload(GameModel.moves))
        .where(GameModel.id == game_id)
    )
    result = await session.execute(stmt)
    game = result.scalar_one_or_none()
    if game is None:
        raise HTTPException(status_code=404, detail=f"Game {game_id} not found")

    # Order moves explicitly — relationship order is not guaranteed.
    ordered_moves = sorted(
        game.moves,
        key=lambda m: (m.move_number, 0 if m.color == "white" else 1),
    )

    return GameDetail(
        id=game.id,
        white=game.white,
        black=game.black,
        result=game.result,
        termination=game.termination,
        move_count=game.move_count,
        opening_eco=game.opening_eco,
        started_at=game.started_at,
        completed_at=game.completed_at,
        pgn=game.pgn,
        time_control=game.time_control,
        moves=[
            MoveOut(
                move_number=m.move_number,
                color=m.color,
                move_uci=m.move_uci,
                move_san=m.move_san,
                fen_after=m.fen_after,
                eval_cp=m.eval_cp,
                depth=m.depth,
                time_ms=m.time_ms,
            )
            for m in ordered_moves
        ],
    )


@router.get("/games/{game_id}/pgn")
async def download_single_pgn(
    game_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> PlainTextResponse:
    """Return the game's pre-built PGN with attachment headers (API-05 single)."""
    pgn = await session.scalar(
        select(GameModel.pgn).where(GameModel.id == game_id)
    )
    if pgn is None:
        raise HTTPException(status_code=404, detail=f"Game {game_id} not found")
    return PlainTextResponse(
        content=pgn,
        media_type="application/x-chess-pgn",
        headers={
            "Content-Disposition": f'attachment; filename="game-{game_id}.pgn"',
        },
    )
