"""POST /ingest must keep a reference to its background task until it finishes."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from src import main


async def test_ingest_holds_its_task_until_done(monkeypatch):
    release = asyncio.Event()

    async def _process(game_id, session_factory, classifier):
        await release.wait()

    monkeypatch.setattr(main, "_safe_process", _process)
    monkeypatch.setattr(
        main.app, "state", SimpleNamespace(session_factory=None, classifier=None)
    )

    assert (await main.ingest({"game_id": "g-1"}))["status"] == "accepted"
    assert len(main._ingest_tasks) == 1

    release.set()
    await asyncio.gather(*main._ingest_tasks)
    await asyncio.sleep(0)
    assert not main._ingest_tasks
