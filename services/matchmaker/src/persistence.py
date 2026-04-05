"""Game persistence layer: writes to PostgreSQL, enqueues Elasticsearch sync.

Per D-04: PostgreSQL is the sole source of truth. ES is populated via async queue
after PG commit -- never via dual-write.
Per D-06: Batch insert game row + all move rows in a single transaction.
"""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from .db.models import GameModel, MoveModel
from .es.indexer import ESSyncWorker

logger = logging.getLogger(__name__)


async def persist_game(
    session: AsyncSession,
    game_state,  # GameState from game.models (duck-typed for testability)
    es_worker: ESSyncWorker | None = None,
    analyzer_client=None,  # Phase 4: optional, type hint omitted to avoid circular import
) -> uuid.UUID:
    """Persist a completed game to PostgreSQL and enqueue ES sync.

    Writes game row + all move rows in a single transaction (per D-06).
    After PG commit, enqueues ES document (per D-04/D-08 -- PG first, ES second).

    Args:
        session: Async SQLAlchemy session (will be committed).
        game_state: Completed game state with config, result, moves, pgn.
        es_worker: Optional ES sync worker. If None, ES sync is skipped.

    Returns:
        The game UUID.
    """
    game_id = uuid.UUID(game_state.id) if isinstance(game_state.id, str) else game_state.id

    # Parse timestamps
    started_at = _parse_timestamp(game_state.started_at)
    completed_at = _parse_timestamp(game_state.completed_at)

    # Build time_control JSONB from config
    tc = game_state.config.time_control
    time_control_json = {
        "mode": tc.mode,
        "movetime": tc.movetime,
        "wtime": tc.wtime,
        "btime": tc.btime,
        "winc": tc.winc,
        "binc": tc.binc,
    }

    game = GameModel(
        id=game_id,
        white=game_state.config.white.name,
        black=game_state.config.black.name,
        result=game_state.result.result,
        termination=game_state.result.termination,
        pgn=game_state.pgn,
        move_count=game_state.result.move_count,
        opening_eco=None,  # ECO classification deferred to Phase 4
        time_control=time_control_json,
        started_at=started_at,
        completed_at=completed_at,
    )
    session.add(game)

    for m in game_state.moves:
        move = MoveModel(
            game_id=game_id,
            move_number=m.move_number,
            color=m.color,
            move_uci=m.move_uci,
            move_san=m.move_san,
            fen_after=m.fen_after,
            eval_cp=m.eval_cp,
            depth=m.depth,
            pv=m.pv,
            nodes=m.nodes,
            nps=m.nps,
            time_ms=m.time_ms,
        )
        session.add(move)

    await session.commit()
    logger.info("Persisted game %s to PostgreSQL (%d moves)", game_id, len(game_state.moves))

    # Enqueue ES sync AFTER PG commit (per D-04 -- PG is source of truth)
    if es_worker is not None:
        # Compute avg eval for ES document (per D-09)
        evals = [m.eval_cp for m in game_state.moves if m.eval_cp is not None]
        avg_eval = sum(evals) / len(evals) if evals else 0.0

        es_doc = {
            "game_id": str(game_id),
            "white": game_state.config.white.name,
            "black": game_state.config.black.name,
            "result": game_state.result.result,
            "termination": game_state.result.termination,
            "move_count": game_state.result.move_count,
            "opening_eco": None,
            "avg_eval_cp": avg_eval,
            "started_at": game_state.started_at,
            "completed_at": game_state.completed_at,
        }
        await es_worker.enqueue(str(game_id), es_doc)

    # Phase 4 D-03/D-05: fire-and-forget push to analyzer. Failure is WARN-logged,
    # never retried — backfill loop on the analyzer side catches misses.
    if analyzer_client is not None:
        try:
            await analyzer_client.notify(str(game_id))
        except Exception as exc:
            logger.warning(
                "Failed to notify analyzer for game %s: %s (backfill will retry)",
                game_id,
                exc,
            )

    return game_id


def _parse_timestamp(value: str | None) -> datetime:
    """Parse ISO timestamp string to datetime, defaulting to now (UTC)."""
    if value is None:
        return datetime.now(timezone.utc)
    return datetime.fromisoformat(value)
