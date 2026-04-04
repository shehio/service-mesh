"""Tests for Elasticsearch sync worker (DATA-03, DATA-04).

Verifies that the ESSyncWorker correctly indexes documents, retries on failure,
and drops documents after max_retries.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

from src.es.indexer import ESSyncWorker


def _make_sample_doc() -> dict:
    """Create a sample ES document matching the chess-games index mapping."""
    return {
        "game_id": "test-game-001",
        "white": "stockfish",
        "black": "ethereal",
        "result": "1-0",
        "termination": "checkmate",
        "move_count": 42,
        "opening_eco": None,
        "avg_eval_cp": 1.5,
        "started_at": "2026-04-04T10:00:00+00:00",
        "completed_at": "2026-04-04T10:05:00+00:00",
    }


@pytest.mark.asyncio
async def test_es_worker_enqueue_and_process():
    """ESSyncWorker processes enqueued documents and calls es.index."""
    mock_es = AsyncMock()
    worker = ESSyncWorker(es=mock_es, index="chess-games", max_retries=3)

    doc = _make_sample_doc()
    await worker.enqueue("game-001", doc)

    # Run the worker as a task for a short period
    task = asyncio.create_task(worker.run())
    # Wait for queue to drain
    await asyncio.wait_for(worker.queue.join(), timeout=5.0)
    worker.stop()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    mock_es.index.assert_awaited_once_with(
        index="chess-games",
        id="game-001",
        document=doc,
    )


@pytest.mark.asyncio
async def test_es_worker_retry_on_failure():
    """ESSyncWorker retries when es.index raises, then succeeds."""
    mock_es = AsyncMock()
    # Fail on first call, succeed on second
    mock_es.index.side_effect = [ConnectionError("ES down"), None]

    worker = ESSyncWorker(es=mock_es, index="chess-games", max_retries=3)

    doc = _make_sample_doc()
    await worker.enqueue("game-002", doc)

    task = asyncio.create_task(worker.run())
    # Give enough time for retry (first attempt fails, re-enqueued with delay 2^0=1s)
    await asyncio.sleep(2.5)
    worker.stop()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    # Should have been called twice: first attempt failed, second succeeded
    assert mock_es.index.await_count == 2


@pytest.mark.asyncio
async def test_es_worker_drops_after_max_retries():
    """ESSyncWorker drops a document after exhausting max_retries."""
    mock_es = AsyncMock()
    mock_es.index.side_effect = ConnectionError("ES permanently down")

    # Use max_retries=1 and minimal backoff for fast testing
    worker = ESSyncWorker(es=mock_es, index="chess-games", max_retries=1)

    doc = _make_sample_doc()
    await worker.enqueue("game-003", doc)

    task = asyncio.create_task(worker.run())
    # Wait for initial attempt + 1 retry (2^0=1s backoff) + processing time
    await asyncio.sleep(3.0)
    worker.stop()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    # First attempt (attempt=0) fails, re-enqueued with attempt=1
    # Second attempt (attempt=1) fails, >= max_retries, dropped
    assert mock_es.index.await_count == 2
    # Queue should be empty (document was dropped)
    assert worker.queue.empty()


@pytest.mark.asyncio
async def test_es_worker_stop():
    """ESSyncWorker stops cleanly when stop() is called."""
    mock_es = AsyncMock()
    worker = ESSyncWorker(es=mock_es, index="chess-games", max_retries=3)

    task = asyncio.create_task(worker.run())
    # Yield to let the task start running and set _running = True
    await asyncio.sleep(0.1)
    assert worker._running is True

    worker.stop()
    assert worker._running is False

    # Wait for the worker loop to exit (it checks _running after timeout)
    await asyncio.sleep(6.0)
    assert task.done() or task.cancelled()
    if not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


@pytest.mark.asyncio
async def test_es_worker_pending_count():
    """ESSyncWorker.pending reports correct queue size."""
    mock_es = AsyncMock()
    worker = ESSyncWorker(es=mock_es, index="chess-games", max_retries=3)

    assert worker.pending == 0

    await worker.enqueue("doc-1", {"test": True})
    assert worker.pending == 1

    await worker.enqueue("doc-2", {"test": True})
    assert worker.pending == 2
