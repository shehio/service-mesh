"""Games router — list (ES), detail (PG), single PGN, bulk PGN export (PG stream).

Routes are ordered so FastAPI matches the most specific path first:
  1. GET /games              — ES-backed paginated list (plan 05-02)
  2. GET /games/{game_id}    — PG-backed detail with moves (plan 05-01)
  3. GET /games/{game_id}/pgn — single PGN download (plan 05-01)
The bulk export at /games/export.pgn is added in plan 05-02 Task 3 and must
be declared BEFORE /games/{game_id} so "export.pgn" is not parsed as a UUID.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone
from typing import AsyncIterator, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.db.models import GameModel
from src.db.session import get_session
from src.es.queries import build_games_query
from src.schemas.games import GameDetail, GameSummary, MoveOut, PaginatedGames

router = APIRouter(tags=["games"])

# Elasticsearch rejects searches past index.max_result_window (default 10,000).
ES_MAX_RESULT_WINDOW = 10_000


def _parse_date(value: Optional[str], *, end_of_day: bool = False) -> Optional[datetime]:
    """Parse an ISO8601 date or datetime filter for Postgres (UTC unless it says otherwise).

    A bare date used as an upper bound covers the whole day, as it does in Elasticsearch.
    """
    if not value:
        return None
    try:
        parsed = datetime.combine(
            date.fromisoformat(value), time.max if end_of_day else time.min
        )
    except ValueError:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Not an ISO8601 date: {value}")
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _filter_conditions(
    *,
    engine: Optional[str],
    date_from: Optional[datetime],
    date_to: Optional[datetime],
    opening_eco: Optional[str],
    result: Optional[str],
) -> list:
    """WHERE conditions for the filters shared by the PG list and the bulk export."""
    conditions = []
    if engine:
        conditions.append((GameModel.white == engine) | (GameModel.black == engine))
    if opening_eco:
        conditions.append(GameModel.opening_eco == opening_eco)
    if result:
        conditions.append(GameModel.result == result)
    if date_from:
        conditions.append(GameModel.completed_at >= date_from)
    if date_to:
        conditions.append(GameModel.completed_at <= date_to)
    return conditions


@router.get("/games", response_model=PaginatedGames)
async def list_games(
    request: Request,
    engine: Optional[str] = Query(None, description="Filter by engine name (white or black)"),
    date_from: Optional[str] = Query(None, description="ISO8601 completed_at lower bound"),
    date_to: Optional[str] = Query(None, description="ISO8601 completed_at upper bound"),
    opening_eco: Optional[str] = Query(None, description="ECO code, e.g. C20"),
    result: Optional[str] = Query(None, description="1-0, 0-1, 1/2-1/2"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    source: str = Query("es", pattern="^(es|pg)$", description="es (default) or pg fallback"),
    session: AsyncSession = Depends(get_session),
) -> PaginatedGames:
    """Paginated game list with filters (API-01).

    Default source is Elasticsearch (fast aggregation). `?source=pg` reads
    from Postgres authoritatively — use when ES sync lag is suspected
    (RESEARCH.md Pitfall 3). PG path loads summary columns only; no
    selectinload on moves (Pitfall 4).
    """
    completed_from = _parse_date(date_from)
    completed_to = _parse_date(date_to, end_of_day=True)

    if source == "pg":
        conditions = _filter_conditions(
            engine=engine,
            date_from=completed_from,
            date_to=completed_to,
            opening_eco=opening_eco,
            result=result,
        )
        # Minimal PG fallback: summary columns only
        stmt = (
            select(
                GameModel.id,
                GameModel.white,
                GameModel.black,
                GameModel.result,
                GameModel.termination,
                GameModel.move_count,
                GameModel.opening_eco,
                GameModel.started_at,
                GameModel.completed_at,
            )
            .where(*conditions)
            .order_by(GameModel.completed_at.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = (await session.execute(stmt)).all()
        items = [
            GameSummary(
                id=r.id,
                white=r.white,
                black=r.black,
                result=r.result,
                termination=r.termination,
                move_count=r.move_count,
                opening_eco=r.opening_eco,
                started_at=r.started_at,
                completed_at=r.completed_at,
            )
            for r in rows
        ]
        total = await session.scalar(
            select(func.count()).select_from(GameModel).where(*conditions)
        ) or 0
        return PaginatedGames(items=items, total=int(total), offset=offset, limit=limit)

    # Default: Elasticsearch
    if offset + limit > ES_MAX_RESULT_WINDOW:
        raise HTTPException(
            status_code=400,
            detail=f"offset + limit must be at most {ES_MAX_RESULT_WINDOW}; "
            "add filters or use source=pg",
        )
    es = request.app.state.es_client
    settings = request.app.state.settings
    body = build_games_query(
        engine=engine,
        date_from=date_from,
        date_to=date_to,
        opening_eco=opening_eco,
        result=result,
        offset=offset,
        limit=limit,
    )
    resp = await es.search(index=settings.es_index_name, body=body)
    hits = [h["_source"] for h in resp["hits"]["hits"]]
    total = resp["hits"]["total"]["value"]

    items = [
        GameSummary(
            id=h["game_id"],
            white=h["white"],
            black=h["black"],
            result=h["result"],
            termination=h.get("termination", ""),
            move_count=h.get("move_count", 0),
            opening_eco=h.get("opening_eco"),
            started_at=h["started_at"],
            completed_at=h["completed_at"],
        )
        for h in hits
    ]
    return PaginatedGames(items=items, total=int(total), offset=offset, limit=limit)


async def _pgn_iter(
    session: AsyncSession,
    *,
    engine: Optional[str],
    date_from: Optional[datetime],
    date_to: Optional[datetime],
    opening_eco: Optional[str],
    result: Optional[str],
    cap: int,
) -> AsyncIterator[bytes]:
    """Stream PGN blobs from PG matching filters, up to `cap` games.

    RESEARCH.md Pattern 7 + anti-pattern "do not load all games into
    memory". Uses session.stream_scalars() + yield_per=100 for batched
    row streaming. Plain concatenation with double newline between games
    is the standard chess-tool format (lichess, chessbase) — do NOT zip.
    """
    conditions = [
        GameModel.result != "*",
        *_filter_conditions(
            engine=engine,
            date_from=date_from,
            date_to=date_to,
            opening_eco=opening_eco,
            result=result,
        ),
    ]

    stmt = (
        select(GameModel.pgn)
        .where(and_(*conditions))
        .order_by(GameModel.completed_at.desc())
        .limit(cap)
        .execution_options(yield_per=100)
    )
    result_stream = await session.stream_scalars(stmt)
    async for pgn in result_stream:
        if pgn:
            yield (pgn + "\n\n").encode("utf-8")


@router.get("/games/export.pgn")
async def bulk_export_pgn(
    request: Request,
    engine: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    opening_eco: Optional[str] = Query(None),
    result: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_session),
):
    """Stream concatenated PGNs bound by the same filters as GET /games (API-05 bulk).

    Hard-capped by Settings.max_bulk_pgn_games (default 10,000 per
    CONTEXT.md). FastAPI matches routes in definition order, so this
    handler MUST be declared BEFORE @router.get("/games/{game_id}") or
    "export.pgn" will be routed to the UUID-typed detail handler and
    return 422.
    """
    settings = request.app.state.settings
    cap = getattr(settings, "max_bulk_pgn_games", 10_000)
    return StreamingResponse(
        _pgn_iter(
            session,
            engine=engine,
            date_from=_parse_date(date_from),
            date_to=_parse_date(date_to, end_of_day=True),
            opening_eco=opening_eco,
            result=result,
            cap=cap,
        ),
        media_type="application/x-chess-pgn",
        headers={
            "Content-Disposition": 'attachment; filename="arena-games.pgn"',
        },
    )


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
