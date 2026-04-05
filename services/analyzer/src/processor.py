"""process_game() — the unit of analyzer work (Phase 4 ANLYT-01 + ANLYT-03).

Idempotent per-game Elo + ECO update. Called from two entry points:
  1. POST /ingest (fire-and-forget push from matchmaker)
  2. Periodic backfill loop (safety net for misses)

Key invariants (RESEARCH.md Pitfalls 1 and 2):
  - Early-exit if processed_at IS NOT NULL (idempotency — safe to call twice)
  - SELECT FOR UPDATE on engine_ratings rows ORDERED BY name (deadlock prevention
    when two games for the same engine pair race)
  - Both engine updates and the processed_at mark happen in a single transaction
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Models live in the analyzer's OWN services/analyzer/src/db/models.py (duplicated
# from matchmaker per Plan 04-01 Task 2 / revision 1). Matchmaker owns the
# canonical schema; analyzer keeps a verbatim copy to stay standalone.
from src.db.models import EngineRatingModel, GameModel
from src.elo import INITIAL_RATING, compute_update

if TYPE_CHECKING:
    from src.eco.classifier import ECOClassifier


logger = logging.getLogger(__name__)


async def process_game(
    session: AsyncSession,
    game_id: uuid.UUID | str,
    classifier: "ECOClassifier",
) -> None:
    """Process a single completed game: classify ECO, update Elo, mark processed.

    Idempotent: calling twice on the same game_id is a no-op on the second call.
    """
    if isinstance(game_id, str):
        game_id = uuid.UUID(game_id)

    # Load the game row with FOR UPDATE to serialize concurrent ingest+backfill
    stmt = select(GameModel).where(GameModel.id == game_id).with_for_update()
    result = await session.execute(stmt)
    game = result.scalar_one_or_none()

    if game is None:
        logger.warning("Game %s not found in PG; nothing to process", game_id)
        return

    if game.processed_at is not None:
        logger.debug(
            "Game %s already processed at %s; skipping (idempotent)",
            game_id,
            game.processed_at,
        )
        return

    # Skip unfinished games defensively. Matchmaker only pushes to /ingest
    # after session.commit() with a terminal result, but the backfill query
    # also filters these out. This guards both paths.
    if game.result == "*" or not game.result:
        logger.debug(
            "Game %s is unfinished (result=%r); skipping — will reprocess "
            "once matchmaker finalizes",
            game_id,
            game.result,
        )
        return

    # --- ECO classification (D-09, D-10) ---
    eco: str | None = None
    if game.pgn:
        eco = classifier.classify(game.pgn)
    if eco:
        game.opening_eco = eco

    # --- Load engine ratings with name-ordered locks (Pitfall 2 deadlock prevention) ---
    # Sort names so both process_game calls acquire in the same order regardless
    # of which engine is white.
    names_sorted = sorted([game.white, game.black])
    ratings_by_name: dict[str, EngineRatingModel] = {}
    for name in names_sorted:
        rating = await _get_or_create_rating(session, name)
        ratings_by_name[name] = rating

    white_rating = ratings_by_name[game.white]
    black_rating = ratings_by_name[game.black]

    # --- Elo update (D-06, D-07, D-08) ---
    update = compute_update(white_rating.rating, black_rating.rating, game.result)

    white_rating.rating = update.white_new
    black_rating.rating = update.black_new
    white_rating.games_played += 1
    black_rating.games_played += 1

    now = datetime.now(timezone.utc)
    white_rating.updated_at = now
    black_rating.updated_at = now

    if game.result == "1-0":
        white_rating.wins += 1
        black_rating.losses += 1
    elif game.result == "0-1":
        white_rating.losses += 1
        black_rating.wins += 1
    elif game.result == "1/2-1/2":
        white_rating.draws += 1
        black_rating.draws += 1
    # compute_update already raised ValueError for anything else

    # Mark processed (D-04)
    game.processed_at = now

    await session.commit()
    logger.info(
        "Processed game %s: %s(%+d -> %d) vs %s(%+d -> %d) eco=%s",
        game_id,
        game.white,
        update.white_delta,
        update.white_new,
        game.black,
        update.black_delta,
        update.black_new,
        eco,
    )


async def _get_or_create_rating(
    session: AsyncSession, name: str
) -> EngineRatingModel:
    """Load engine_ratings row by name, creating if absent.

    Uses SELECT FOR UPDATE to serialize concurrent updates. If the row does
    not exist, creates it with INITIAL_RATING (handles the "first game for
    a new engine" case — see Pitfall 2 which recommends pre-seeding in lifespan
    to avoid this race entirely, but this path is still the fallback).
    """
    stmt = (
        select(EngineRatingModel)
        .where(EngineRatingModel.name == name)
        .with_for_update()
    )
    result = await session.execute(stmt)
    row = result.scalar_one_or_none()
    if row is None:
        row = EngineRatingModel(
            name=name,
            rating=INITIAL_RATING,
            games_played=0,
            wins=0,
            draws=0,
            losses=0,
            updated_at=datetime.now(timezone.utc),
        )
        session.add(row)
        await session.flush()  # make row visible for subsequent lookups
    return row
