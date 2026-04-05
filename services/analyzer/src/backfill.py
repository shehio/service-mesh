"""Backfill loop for unprocessed games (RESEARCH.md Pattern 5).

Periodic safety net per D-03/D-04: if the matchmaker push to /ingest fails or
the analyzer pod was down, this loop catches the game on the next tick.

Uses a module-level asyncio.Lock to prevent overlapping ticks if processing
is slower than the interval.
"""
from __future__ import annotations

import asyncio
import logging
import uuid

from sqlalchemy import select

from src.db.models import GameModel  # analyzer-owned duplicate, see Plan 04-01
from src.processor import process_game

logger = logging.getLogger(__name__)


_lock = asyncio.Lock()


async def backfill_loop(session_factory, classifier, settings) -> None:
    """Periodic sweep for games with processed_at IS NULL.

    Runs forever; cancel via task.cancel() in lifespan shutdown.
    """
    logger.info(
        "Backfill loop started (interval=%ds, batch=%d)",
        settings.backfill_interval_s,
        settings.backfill_batch_size,
    )
    while True:
        try:
            if _lock.locked():
                logger.debug("Previous backfill tick still running; skipping")
            else:
                async with _lock:
                    await _run_once(session_factory, classifier, settings)
        except asyncio.CancelledError:
            logger.info("Backfill loop cancelled")
            raise
        except Exception:
            logger.exception("Backfill tick failed; will retry next interval")

        await asyncio.sleep(settings.backfill_interval_s)


async def _run_once(session_factory, classifier, settings) -> None:
    """One backfill tick: find up to batch_size unprocessed game IDs, process each."""
    async with session_factory() as session:
        # Filter out unfinished games (result='*') — these are in-progress rows
        # that matchmaker hasn't finalized yet. They land in process_game later
        # via /ingest once the game commits with a terminal result.
        stmt = (
            select(GameModel.id)
            .where(GameModel.processed_at.is_(None))
            .where(GameModel.result != "*")
            .order_by(GameModel.completed_at.asc())
            .limit(settings.backfill_batch_size)
        )
        result = await session.execute(stmt)
        unprocessed_ids: list[uuid.UUID] = [row[0] for row in result.all()]

    if not unprocessed_ids:
        return

    logger.info("Backfill found %d unprocessed games", len(unprocessed_ids))
    for game_id in unprocessed_ids:
        try:
            async with session_factory() as session:
                await process_game(session, game_id, classifier)
        except Exception:
            logger.exception(
                "Backfill failed on game %s; leaving for next tick", game_id
            )
