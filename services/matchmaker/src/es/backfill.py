"""Backfill loop that copies finished games from PostgreSQL to Elasticsearch.

ESSyncWorker indexes a game the moment it is saved, but its queue lives in memory
and drops a document after a few failures, and the ECO code is only known once the
analyzer has run. This loop indexes every game once more after the analyzer has
processed it, so Elasticsearch ends up with all games and their ECO codes.
"""

import asyncio
import logging
from datetime import datetime, timezone

from elasticsearch import ApiError, AsyncElasticsearch
from sqlalchemy import func, or_, select

from ..db.models import GameModel, MoveModel
from .indexer import ESSyncWorker

logger = logging.getLogger(__name__)


async def es_backfill_loop(
    session_factory, es: AsyncElasticsearch, es_worker: ESSyncWorker, settings
) -> None:
    """Run forever; cancel via task.cancel() at shutdown."""
    while True:
        try:
            # Let queued documents land first: they predate the ECO code and
            # must not overwrite the ones written below.
            await es_worker.queue.join()
            while (
                await _run_once(
                    session_factory,
                    es,
                    settings.es_index_name,
                    settings.es_backfill_batch_size,
                )
                == settings.es_backfill_batch_size
            ):
                pass
        except Exception:
            logger.exception("ES backfill failed; will retry next interval")

        await asyncio.sleep(settings.es_backfill_interval_s)


async def _run_once(session_factory, es: AsyncElasticsearch, index: str, batch_size: int) -> int:
    """Index up to batch_size games that need it and return how many were indexed."""
    async with session_factory() as session:
        games = (
            await session.scalars(
                select(GameModel)
                .where(GameModel.es_synced_at.is_(None))
                # The analyzer never processes unfinished games, so don't wait for it.
                .where(or_(GameModel.processed_at.is_not(None), GameModel.result == "*"))
                .order_by(GameModel.completed_at.asc())
                .limit(batch_size)
            )
        ).all()
        if not games:
            return 0

        avg_evals = dict(
            (
                await session.execute(
                    select(MoveModel.game_id, func.avg(MoveModel.eval_cp))
                    .where(MoveModel.game_id.in_([game.id for game in games]))
                    .group_by(MoveModel.game_id)
                )
            )
            .tuples()
            .all()
        )

        synced = 0
        for game in games:
            document = {
                "game_id": str(game.id),
                "white": game.white,
                "black": game.black,
                "result": game.result,
                "termination": game.termination,
                "move_count": game.move_count,
                "opening_eco": game.opening_eco,
                "avg_eval_cp": float(avg_evals.get(game.id) or 0.0),
                "started_at": game.started_at.isoformat(),
                "completed_at": game.completed_at.isoformat(),
            }
            try:
                await es.index(index=index, id=str(game.id), document=document)
            except ApiError:
                # Elasticsearch answered and refused this one; the others can still go.
                logger.exception("ES backfill failed for game %s", game.id)
                continue
            game.es_synced_at = datetime.now(timezone.utc)
            synced += 1
        await session.commit()

    logger.info("ES backfill indexed %d games", synced)
    return synced
