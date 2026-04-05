---
phase: 05-api-dashboard
plan: 02
type: execute
wave: 2
depends_on:
  - 05-01
files_modified:
  - services/api/src/es/queries.py
  - services/api/src/es/__init__.py
  - services/api/src/routers/games.py
  - services/api/src/routers/live.py
  - services/api/src/schemas/live.py
  - services/api/src/schemas/__init__.py
  - services/api/src/main.py
  - services/api/tests/unit/test_es_query_builder.py
  - services/api/tests/integration/test_games_list.py
  - services/api/tests/integration/test_pgn_bulk.py
  - services/api/tests/integration/test_live_games_proxy.py
  - services/matchmaker/src/live_registry.py
  - services/matchmaker/src/game/runner.py
  - services/matchmaker/src/main.py
  - services/matchmaker/tests/unit/test_live_registry.py
autonomous: true
requirements:
  - API-01
  - API-05
  - DASH-01

must_haves:
  truths:
    - "GET /api/v1/games returns paginated list with filters: engine, date_from, date_to, opening_eco, result (API-01)"
    - "GET /api/v1/games/export.pgn streams concatenated PGN blobs bound by the same filters, hard-capped at 10k games (API-05 bulk)"
    - "GET /api/v1/live-games on api service proxies to matchmaker and returns JSON array snapshot of active games (D-03, D-03a, D-04)"
    - "Matchmaker LiveGameRegistry adds a GameRunner on game start and removes it on game end, protected by asyncio.Lock (D-03, Pitfall 8)"
    - "LiveGameRegistry.snapshot() copies the runner list under the lock and calls snapshot() OUTSIDE the lock (Pitfall 8 lock-hold-minimal)"
    - "GameRunner.snapshot() is a plain synchronous method returning {game_id, white, black, fen, last_move_uci, last_move_san, move_number, last_eval_cp, started_at}"
    - "Bulk PGN export uses session.stream_scalars + yield_per=100 + StreamingResponse (never loads all rows into memory)"
    - "services/api/tests and services/matchmaker/tests unit + integration suites pass after the change"
  artifacts:
    - path: "services/api/src/es/queries.py"
      provides: "build_games_query() function constructing ES search body from filters (engine, date_from, date_to, opening_eco, result) with offset/limit pagination and completed_at DESC sort"
      contains: "def build_games_query"
    - path: "services/api/src/routers/games.py"
      provides: "Extended with GET /games (paginated list via ES) and GET /games/export.pgn (streaming bulk PGN via PG)"
      contains: '@router.get("/games")'
    - path: "services/api/src/routers/live.py"
      provides: "GET /live-games proxy to matchmaker via app.state.matchmaker_client"
      contains: '@router.get("/live-games")'
    - path: "services/matchmaker/src/live_registry.py"
      provides: "LiveGameRegistry class with asyncio.Lock, add(), remove(), snapshot() — snapshot copies list under lock then releases"
      contains: "class LiveGameRegistry"
    - path: "services/matchmaker/src/game/runner.py"
      provides: "GameRunner.snapshot() synchronous method + started_at_iso captured in __init__"
      contains: "def snapshot"
    - path: "services/matchmaker/src/main.py"
      provides: "Lifespan creates LiveGameRegistry and stores on app.state; _run_game adds/removes the runner in the registry; GET /live-games endpoint returns registry.snapshot()"
      contains: 'LiveGameRegistry'
    - path: "services/matchmaker/tests/unit/test_live_registry.py"
      provides: "Tests for add/remove/snapshot semantics, lock discipline, empty-snapshot case"
      contains: "test_live_registry"
  key_links:
    - from: "services/api/src/routers/games.py"
      to: "services/api/src/es/queries.py"
      via: "build_games_query called from list handler, executed via app.state.es_client.search()"
      pattern: "build_games_query"
    - from: "services/api/src/routers/live.py"
      to: "services/matchmaker/src/main.py"
      via: "httpx.AsyncClient GET /live-games through app.state.matchmaker_client"
      pattern: 'matchmaker_client\.get\("/live-games"\)'
    - from: "services/matchmaker/src/main.py"
      to: "services/matchmaker/src/live_registry.py"
      via: "registry.add(runner) in _run_game, registry.remove(runner.id) in finally"
      pattern: "registry\\.add|registry\\.remove"
---

<objective>
Close out API-01 (games list with filters + pagination) and API-05 (bulk PGN export), and deliver the live-games pipeline end-to-end: matchmaker exposes an in-memory `LiveGameRegistry` via a new `GET /live-games` endpoint, the api service proxies that endpoint at `/api/v1/live-games`, and DASH-01's data source is complete. This plan depends on 05-01's scaffolding and runs in Wave 2 alongside 05-04 (dashboard pages).

Purpose: Deliver the last PG+ES endpoints needed to serve the dashboard. The matchmaker change is additive-only (new module, new endpoint, three small hooks in main.py and runner.py) — no schema changes, no persistence-layer changes. Every Pitfall 8 safety rule about lock discipline is baked into the tasks.

Output:
- `services/api/src/es/queries.py` with `build_games_query()`
- `services/api/src/routers/games.py` extended with `GET /games` and `GET /games/export.pgn`
- `services/api/src/routers/live.py` — proxy to matchmaker
- `services/matchmaker/src/live_registry.py` — new module with `LiveGameRegistry` class
- `services/matchmaker/src/game/runner.py` — `.snapshot()` method + `started_at_iso`
- `services/matchmaker/src/main.py` — registry wiring + `/live-games` endpoint
- `services/matchmaker/tests/unit/test_live_registry.py` — full unit coverage
- `services/api/tests/integration/{test_games_list,test_pgn_bulk,test_live_games_proxy}.py`
- `services/api/tests/unit/test_es_query_builder.py`
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@.planning/PROJECT.md
@.planning/ROADMAP.md
@.planning/REQUIREMENTS.md
@.planning/STATE.md
@.planning/phases/05-api-dashboard/05-CONTEXT.md
@.planning/phases/05-api-dashboard/05-RESEARCH.md
@.planning/phases/05-api-dashboard/05-VALIDATION.md
@.planning/phases/05-api-dashboard/05-01-api-scaffold-pg-endpoints-PLAN.md
@services/matchmaker/src/main.py
@services/matchmaker/src/game/runner.py
@services/matchmaker/src/game/models.py
@services/matchmaker/src/es/mapping.py

<interfaces>
<!-- Key types and call sites the executor needs. Extracted from codebase. -->

From services/matchmaker/src/es/mapping.py (fields available in the chess-games ES index — these are the ONLY fields safe to filter on):
```python
GAMES_INDEX_MAPPING: dict = {
    "properties": {
        "game_id": {"type": "keyword"},
        "white": {"type": "keyword"},
        "black": {"type": "keyword"},
        "result": {"type": "keyword"},
        "termination": {"type": "keyword"},
        "move_count": {"type": "integer"},
        "opening_eco": {"type": "keyword"},
        "avg_eval_cp": {"type": "float"},
        "started_at": {"type": "date"},
        "completed_at": {"type": "date"},
    }
}
```

From services/matchmaker/src/game/runner.py (current GameRunner shape — the snapshot method does NOT exist yet; Task 1 adds it):
```python
class GameRunner:
    def __init__(self, config: GameConfig, initial_moves=None) -> None:
        self.config = config                   # GameConfig with .white, .black (both EngineEndpoint with .name, .url)
        self.board = chess.Board()             # python-chess Board — .fen() and .fullmove_number available
        self.moves: list[MoveRecord] = []      # MoveRecord has .move_uci, .move_san, .eval_cp
        self.id = str(uuid.uuid4())            # game_id string
        # NEW in this plan: self.started_at_iso = datetime.now(timezone.utc).isoformat()
```

From services/matchmaker/src/main.py (current structure — _run_game is where registry.add/remove must hook):
```python
async def _run_game(pool, white_name, black_name, settings, adjudication,
                   session_factory, es_worker, book, analyzer_client=None) -> None:
    pair = await pool.acquire_pair(white_name, black_name)
    if pair is None:
        return
    white_entry, black_entry = pair
    try:
        config = GameConfig(...)
        runner = GameRunner(config, initial_moves=initial_moves)
        # REGISTRY HOOK: await registry.add(runner) here
        game_state = await runner.run()
        # persist ... analyzer notify ...
    finally:
        # REGISTRY HOOK: await registry.remove(runner.id) here (if runner defined)
        await pool.release(white_entry.name, black_entry.name)
```

From services/api/src/main.py (created in 05-01 — lifespan already stashes matchmaker_client):
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    ...
    matchmaker_client = httpx.AsyncClient(base_url=settings.matchmaker_url, timeout=5.0)
    app.state.matchmaker_client = matchmaker_client
    ...
```

From .planning/phases/05-api-dashboard/05-RESEARCH.md Pattern 13 (LiveGameRegistry — corrected Pitfall 8 version):
```python
class LiveGameRegistry:
    def __init__(self):
        self._games: dict[str, GameRunner] = {}
        self._lock = asyncio.Lock()

    async def add(self, runner: GameRunner) -> None:
        async with self._lock:
            self._games[runner.id] = runner

    async def remove(self, game_id: str) -> None:
        async with self._lock:
            self._games.pop(game_id, None)

    async def snapshot(self) -> list[dict]:
        async with self._lock:
            runners = list(self._games.values())
        # Outside lock — each snapshot() is sync
        return [r.snapshot() for r in runners]
```
</interfaces>
</context>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Matchmaker LiveGameRegistry + GameRunner.snapshot() + /live-games endpoint</name>
  <files>
    services/matchmaker/src/live_registry.py,
    services/matchmaker/src/game/runner.py,
    services/matchmaker/src/main.py,
    services/matchmaker/tests/unit/test_live_registry.py
  </files>
  <read_first>
    - services/matchmaker/src/main.py (entire file — we hook into lifespan, _run_game, add new endpoint)
    - services/matchmaker/src/game/runner.py (entire file — GameRunner __init__ + run method)
    - services/matchmaker/src/game/models.py (MoveRecord shape: .eval_cp, .move_uci, .move_san)
    - services/matchmaker/src/engine_pool.py (to confirm EnginePool doesn't care about registry)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pitfall 8: GameRunner.snapshot() Deadlocks Matchmaking Loop"
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pattern 13: Matchmaker /live-games In-Memory Registry"
    - .planning/phases/05-api-dashboard/05-CONTEXT.md §D-03, D-03a, D-04a (freshness guarantee)
  </read_first>
  <behavior>
    - Test 1 (test_live_registry_empty_snapshot): `registry.snapshot()` on a fresh registry returns `[]`
    - Test 2 (test_live_registry_add_and_snapshot): `await registry.add(runner)` then `await registry.snapshot()` returns a list with one dict whose keys are exactly `{game_id, white, black, fen, last_move_uci, last_move_san, move_number, last_eval_cp, started_at}`
    - Test 3 (test_live_registry_remove): after `await registry.add(runner)` and `await registry.remove(runner.id)`, snapshot is empty again
    - Test 4 (test_live_registry_remove_unknown_is_noop): `await registry.remove("not-a-real-id")` does not raise
    - Test 5 (test_live_registry_snapshot_multiple): add two runners with distinct ids — snapshot returns both, order-insensitive
    - Test 6 (test_runner_snapshot_shape): `GameRunner(config).snapshot()` returns dict with required keys and `move_number` matches `board.fullmove_number`
    - Test 7 (test_runner_snapshot_after_move): after pushing a legal move to `runner.board`, `snapshot()` reflects the new FEN (called WITHOUT async — snapshot is sync)
    - Test 8 (test_runner_snapshot_last_eval): if `runner.moves` has a MoveRecord with `eval_cp=42`, `snapshot()["last_eval_cp"] == 42`
  </behavior>
  <action>
    **Step A: Add `snapshot()` + `started_at_iso` to `GameRunner` in `services/matchmaker/src/game/runner.py`.**

    In `GameRunner.__init__`, after the existing lines, capture the start time:
    ```python
    from datetime import datetime, timezone  # add if not already imported
    ...
    # At the END of __init__, after all existing assignments:
    self.started_at_iso = datetime.now(timezone.utc).isoformat()
    ```

    Add a synchronous `snapshot()` method to `GameRunner` (NO `async` keyword — Pitfall 8 forbids awaiting inside the lock-protected snapshot path):
    ```python
    def snapshot(self) -> dict:
        """Return a synchronous, consistent snapshot of this game's live state.

        Called by LiveGameRegistry.snapshot() OUTSIDE its asyncio.Lock
        (Pitfall 8). Must not await anything. board.fen() and
        self.moves[-1] reads are atomic in CPython.
        """
        last_move = self.moves[-1] if self.moves else None
        return {
            "game_id": self.id,
            "white": self.config.white.name,
            "black": self.config.black.name,
            "fen": self.board.fen(),
            "last_move_uci": last_move.move_uci if last_move else None,
            "last_move_san": last_move.move_san if last_move else None,
            "move_number": self.board.fullmove_number,
            "last_eval_cp": last_move.eval_cp if last_move else None,
            "started_at": self.started_at_iso,
        }
    ```

    **Step B: Create `services/matchmaker/src/live_registry.py`** (brand new file):
    ```python
    """In-memory registry of active GameRunner tasks for the /live-games endpoint.

    Phase 5 D-03, D-04a: the registry is populated from _run_game when a
    GameRunner is spawned and drained when it completes. snapshot() provides
    a consistent list of live game states to the GET /live-games endpoint.

    Lock discipline (RESEARCH.md Pitfall 8): snapshot() copies the runner
    list under the lock but calls runner.snapshot() OUTSIDE the lock, because
    GameRunner.snapshot() is synchronous and the lock should be held for
    microseconds — never across awaits or Python-chess method calls.
    """
    from __future__ import annotations

    import asyncio
    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from .game.runner import GameRunner


    class LiveGameRegistry:
        """Lock-protected registry of active GameRunner instances."""

        def __init__(self) -> None:
            self._games: dict[str, "GameRunner"] = {}
            self._lock = asyncio.Lock()

        async def add(self, runner: "GameRunner") -> None:
            """Register a running game."""
            async with self._lock:
                self._games[runner.id] = runner

        async def remove(self, game_id: str) -> None:
            """Unregister a finished or errored game. No-op if unknown."""
            async with self._lock:
                self._games.pop(game_id, None)

        async def snapshot(self) -> list[dict]:
            """Return a list of live-game snapshot dicts.

            Copies the runner list under the lock, then calls the
            synchronous .snapshot() OUTSIDE the lock (Pitfall 8).
            """
            async with self._lock:
                runners = list(self._games.values())
            return [r.snapshot() for r in runners]

        def active_count(self) -> int:
            """Best-effort active count without awaiting the lock (for /status)."""
            return len(self._games)
    ```

    **Step C: Wire the registry into `services/matchmaker/src/main.py`.**

    1. Add import at the top of the file: `from .live_registry import LiveGameRegistry`

    2. In `_run_game`, accept a new `live_registry: LiveGameRegistry` parameter, and add the registry calls:
    ```python
    async def _run_game(
        pool,
        white_name: str,
        black_name: str,
        settings,
        adjudication,
        session_factory,
        es_worker,
        book,
        analyzer_client=None,
        live_registry: "LiveGameRegistry | None" = None,
    ) -> None:
        pair = await pool.acquire_pair(white_name, black_name)
        if pair is None:
            return
        white_entry, black_entry = pair
        runner: GameRunner | None = None
        try:
            config = GameConfig(...)  # existing
            initial_moves = book.get_opening_moves() if book else None
            runner = GameRunner(config, initial_moves=initial_moves)

            if live_registry is not None:
                await live_registry.add(runner)

            game_state = await runner.run()

            async with session_factory() as session:
                await persist_game(session, game_state, es_worker, analyzer_client=analyzer_client)

            logger.info(...)
        except Exception:
            logger.exception(...)
        finally:
            if runner is not None and live_registry is not None:
                await live_registry.remove(runner.id)
            await pool.release(white_entry.name, black_entry.name)
    ```
    (Preserve the existing body verbatim around the inserted lines — only add registry.add, runner-capture, and registry.remove in finally.)

    3. In `_matchmaking_loop`, accept `live_registry` parameter and pass it through to `_run_game`:
    ```python
    async def _matchmaking_loop(
        pool, scheduler, settings, adjudication, session_factory,
        es_worker, book, analyzer_client=None, live_registry=None,
    ) -> None:
        ...
        task = asyncio.create_task(
            _run_game(
                pool, white_name, black_name, settings, adjudication,
                session_factory, es_worker, book, analyzer_client, live_registry,
            )
        )
        ...
    ```

    4. In `lifespan`, create the registry, stash on `app.state`, pass to `_matchmaking_loop`:
    ```python
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings = Settings()
        ...
        # NEW: live game registry (D-03)
        live_registry = LiveGameRegistry()
        app.state.live_registry = live_registry

        ...
        match_task = asyncio.create_task(
            _matchmaking_loop(
                pool, scheduler, settings, adjudication, session_factory,
                es_worker, book, analyzer_client, live_registry,
            )
        )
        ...
    ```

    5. Add a new endpoint to the FastAPI app:
    ```python
    @app.get("/live-games")
    async def live_games():
        """Return a snapshot of all currently active games (D-03)."""
        registry = getattr(app.state, "live_registry", None)
        if registry is None:
            return []
        return await registry.snapshot()
    ```

    **Step D: Create `services/matchmaker/tests/unit/test_live_registry.py`.**

    ```python
    """Unit tests for LiveGameRegistry (Phase 5 D-03, RESEARCH.md Pattern 13 + Pitfall 8)."""
    from __future__ import annotations

    from types import SimpleNamespace
    from unittest.mock import MagicMock

    import chess
    import pytest

    from src.live_registry import LiveGameRegistry


    def _fake_runner(game_id: str, fen: str = chess.STARTING_FEN):
        """Build a GameRunner-shaped SimpleNamespace.

        snapshot() is a real callable so registry.snapshot() calls it as it
        would on a real GameRunner.
        """
        runner = SimpleNamespace()
        runner.id = game_id
        def _snapshot():
            return {
                "game_id": game_id,
                "white": "white-engine",
                "black": "black-engine",
                "fen": fen,
                "last_move_uci": None,
                "last_move_san": None,
                "move_number": 1,
                "last_eval_cp": None,
                "started_at": "2026-04-05T12:00:00+00:00",
            }
        runner.snapshot = _snapshot
        return runner


    async def test_empty_snapshot():
        registry = LiveGameRegistry()
        assert await registry.snapshot() == []


    async def test_add_and_snapshot_returns_required_keys():
        registry = LiveGameRegistry()
        runner = _fake_runner("g-1")
        await registry.add(runner)
        snap = await registry.snapshot()
        assert len(snap) == 1
        required = {"game_id", "white", "black", "fen", "last_move_uci",
                    "last_move_san", "move_number", "last_eval_cp", "started_at"}
        assert set(snap[0].keys()) == required
        assert snap[0]["game_id"] == "g-1"


    async def test_remove_empties_registry():
        registry = LiveGameRegistry()
        runner = _fake_runner("g-1")
        await registry.add(runner)
        await registry.remove("g-1")
        assert await registry.snapshot() == []


    async def test_remove_unknown_is_noop():
        registry = LiveGameRegistry()
        await registry.remove("does-not-exist")  # should not raise


    async def test_snapshot_multiple_games():
        registry = LiveGameRegistry()
        await registry.add(_fake_runner("g-1"))
        await registry.add(_fake_runner("g-2"))
        snap = await registry.snapshot()
        ids = sorted(s["game_id"] for s in snap)
        assert ids == ["g-1", "g-2"]


    async def test_active_count():
        registry = LiveGameRegistry()
        assert registry.active_count() == 0
        await registry.add(_fake_runner("g-1"))
        assert registry.active_count() == 1


    # GameRunner.snapshot() tests
    def test_runner_snapshot_shape():
        """Ensure real GameRunner.snapshot() returns correct keys (synchronous)."""
        from src.game.runner import GameRunner
        from src.game.models import EngineEndpoint, GameConfig

        config = GameConfig(
            white=EngineEndpoint(name="white-engine", url="http://w"),
            black=EngineEndpoint(name="black-engine", url="http://b"),
        )
        runner = GameRunner(config)
        snap = runner.snapshot()
        assert snap["game_id"] == runner.id
        assert snap["white"] == "white-engine"
        assert snap["black"] == "black-engine"
        assert snap["move_number"] == 1  # fresh board, fullmove_number starts at 1
        assert snap["last_move_uci"] is None
        assert snap["last_eval_cp"] is None
        assert "T" in snap["started_at"]  # ISO8601 contains T separator


    def test_runner_snapshot_after_board_move():
        """After pushing a move directly, snapshot reflects new FEN."""
        from src.game.runner import GameRunner
        from src.game.models import EngineEndpoint, GameConfig

        config = GameConfig(
            white=EngineEndpoint(name="w", url="http://w"),
            black=EngineEndpoint(name="b", url="http://b"),
        )
        runner = GameRunner(config)
        runner.board.push_san("e4")
        snap = runner.snapshot()
        assert "e4" in snap["fen"] or "rnbqkbnr" in snap["fen"]
    ```

    Run `cd services/matchmaker && uv run pytest tests/unit/test_live_registry.py -x -q`. All 9 tests must pass.

    Also run the full matchmaker suite to confirm no regression: `cd services/matchmaker && uv run pytest -x -q`.
  </action>
  <verify>
    <automated>cd services/matchmaker && uv run pytest tests/unit/test_live_registry.py -x -q 2>&1 | tail -15; cd services/matchmaker && uv run pytest -x -q 2>&1 | tail -5; grep -c "def snapshot" services/matchmaker/src/game/runner.py; grep -c "LiveGameRegistry" services/matchmaker/src/main.py; grep -c "@app.get(\"/live-games\")" services/matchmaker/src/main.py</automated>
  </verify>
  <acceptance_criteria>
    - `services/matchmaker/src/live_registry.py` exists and defines `class LiveGameRegistry` with `add`, `remove`, `snapshot`, `active_count` methods
    - `services/matchmaker/src/game/runner.py` contains `def snapshot(self) -> dict` (synchronous — no `async def snapshot`)
    - `services/matchmaker/src/game/runner.py` contains `self.started_at_iso` assignment in `__init__`
    - `services/matchmaker/src/main.py` imports `LiveGameRegistry` and stores one on `app.state.live_registry`
    - `services/matchmaker/src/main.py` defines `@app.get("/live-games")` returning `await registry.snapshot()`
    - `_run_game` signature includes `live_registry` parameter and has `await live_registry.add(runner)` before `runner.run()` and `await live_registry.remove(runner.id)` in the `finally` block
    - `services/matchmaker/tests/unit/test_live_registry.py` exists with at least 8 tests
    - `cd services/matchmaker && uv run pytest -x -q` exits 0 (no regression)
    - Critical: `services/matchmaker/src/live_registry.py` MUST contain `runners = list(self._games.values())` INSIDE the `async with self._lock` block, AND `return [r.snapshot() for r in runners]` OUTSIDE the lock (Pitfall 8 verification — grep both patterns)
  </acceptance_criteria>
  <done>Matchmaker exposes `/live-games` endpoint reading from a lock-safe in-memory registry. GameRunner has a sync snapshot() method with started_at_iso field. Full test coverage for registry semantics + lock discipline. Existing matchmaker tests still pass.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: API service — games list (ES-backed) + es query builder</name>
  <files>
    services/api/src/es/queries.py,
    services/api/src/es/__init__.py,
    services/api/src/routers/games.py,
    services/api/tests/unit/test_es_query_builder.py,
    services/api/tests/integration/test_games_list.py
  </files>
  <read_first>
    - services/api/src/routers/games.py (current state from 05-01 — has /games/{id} and /games/{id}/pgn; we ADD /games list)
    - services/matchmaker/src/es/mapping.py (ES field names — engine names are stored as `white` and `black`, ECO as `opening_eco`, etc.)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Pattern 2 "ES List/Filter Query Builder"
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Pitfall 3 "ES/PG Dual-Source Inconsistency" — default source ES, PG fallback via `?source=pg`
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Pitfall 4 "selectinload on bulk queries" — list endpoint MUST NOT selectinload moves
    - services/api/src/schemas/games.py (PaginatedGames, GameSummary response models from 05-01)
    - services/api/tests/conftest.py (client + mock_session + mock_es_client fixtures from 05-01)
  </read_first>
  <behavior>
    - Test 1 (unit test_es_query_builder_no_filters): `build_games_query()` returns `{"from": 0, "size": 50, "sort": [...], "query": {"match_all": {}}, "track_total_hits": True}`
    - Test 2 (unit test_es_query_builder_engine_filter): `build_games_query(engine="stockfish")` produces a `bool.should` with both `{"term": {"white": "stockfish"}}` and `{"term": {"black": "stockfish"}}` and `minimum_should_match: 1`
    - Test 3 (unit test_es_query_builder_date_range): `build_games_query(date_from="2026-01-01", date_to="2026-04-05")` includes `{"range": {"completed_at": {"gte": ..., "lte": ...}}}`
    - Test 4 (unit test_es_query_builder_eco_and_result): `build_games_query(opening_eco="C20", result="1-0")` emits both `term` clauses in `bool.must`
    - Test 5 (unit test_es_query_builder_pagination): `build_games_query(offset=100, limit=25)` emits `from: 100, size: 25`
    - Test 6 (integration test_games_list_returns_paginated): `GET /api/v1/games` hits `mock_es_client.search`, returns `{"items": [...], "total": N, "offset": 0, "limit": 50}`
    - Test 7 (integration test_games_list_with_engine_filter): `GET /api/v1/games?engine=stockfish` passes the engine value into the search body
    - Test 8 (integration test_games_list_pg_fallback): `GET /api/v1/games?source=pg` bypasses ES and reads from PG via the SQLAlchemy session (minimal fields; no move eager-loading)
  </behavior>
  <action>
    **Step A: Create `services/api/src/es/queries.py`** implementing RESEARCH.md Pattern 2 verbatim:
    ```python
    """Elasticsearch query builders for the api service (RESEARCH.md Pattern 2)."""
    from __future__ import annotations

    from typing import Optional


    def build_games_query(
        engine: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        opening_eco: Optional[str] = None,
        result: Optional[str] = None,
        offset: int = 0,
        limit: int = 50,
    ) -> dict:
        """Build an ES search body for the games list endpoint.

        Field names match services/matchmaker/src/es/mapping.py
        (GAMES_INDEX_MAPPING): white, black, result, opening_eco, completed_at.

        The engine filter matches either white or black via a bool.should
        with minimum_should_match: 1, so a single `engine` param returns
        all games that engine played as either color.
        """
        must: list[dict] = []
        if engine:
            must.append({
                "bool": {
                    "should": [
                        {"term": {"white": engine}},
                        {"term": {"black": engine}},
                    ],
                    "minimum_should_match": 1,
                }
            })
        if opening_eco:
            must.append({"term": {"opening_eco": opening_eco}})
        if result:
            must.append({"term": {"result": result}})
        if date_from or date_to:
            range_clause: dict = {}
            if date_from:
                range_clause["gte"] = date_from
            if date_to:
                range_clause["lte"] = date_to
            must.append({"range": {"completed_at": range_clause}})

        return {
            "from": offset,
            "size": limit,
            "sort": [{"completed_at": "desc"}],
            "query": {"bool": {"must": must}} if must else {"match_all": {}},
            "track_total_hits": True,
        }
    ```

    Update `services/api/src/es/__init__.py`:
    ```python
    from .client import create_es_client
    from .queries import build_games_query

    __all__ = ["create_es_client", "build_games_query"]
    ```

    **Step B: Add the `GET /games` list handler to `services/api/src/routers/games.py`.**

    Append the following to the existing file (preserve the existing detail + pgn handlers):
    ```python
    from typing import Optional

    from fastapi import Query, Request
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    from src.es.queries import build_games_query
    from src.schemas.games import GameSummary, PaginatedGames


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
        """Paginated game list with filters.

        Default source is ES (fast aggregation). `?source=pg` reads from
        Postgres authoritatively — use when ES sync lag is suspected
        (RESEARCH.md Pitfall 3).
        """
        if source == "pg":
            # Minimal PG fallback: summary columns only, NO selectinload (Pitfall 4)
            stmt = (
                select(
                    GameModel.id, GameModel.white, GameModel.black, GameModel.result,
                    GameModel.termination, GameModel.move_count, GameModel.opening_eco,
                    GameModel.started_at, GameModel.completed_at,
                )
                .order_by(GameModel.completed_at.desc())
                .offset(offset)
                .limit(limit)
            )
            rows = (await session.execute(stmt)).all()
            items = [
                GameSummary(
                    id=r.id, white=r.white, black=r.black, result=r.result,
                    termination=r.termination, move_count=r.move_count,
                    opening_eco=r.opening_eco, started_at=r.started_at,
                    completed_at=r.completed_at,
                )
                for r in rows
            ]
            # Cheap total count for PG fallback path
            from sqlalchemy import func
            total = await session.scalar(select(func.count()).select_from(GameModel)) or 0
            return PaginatedGames(items=items, total=int(total), offset=offset, limit=limit)

        # Default: Elasticsearch
        es = request.app.state.es_client
        settings = request.app.state.settings
        body = build_games_query(
            engine=engine, date_from=date_from, date_to=date_to,
            opening_eco=opening_eco, result=result, offset=offset, limit=limit,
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
    ```

    **Step C: Create `services/api/tests/unit/test_es_query_builder.py`:**
    ```python
    """Unit tests for build_games_query (ES body construction, API-01)."""
    from src.es.queries import build_games_query


    def test_default_no_filters():
        q = build_games_query()
        assert q["from"] == 0
        assert q["size"] == 50
        assert q["query"] == {"match_all": {}}
        assert q["sort"] == [{"completed_at": "desc"}]
        assert q["track_total_hits"] is True


    def test_engine_filter_matches_white_or_black():
        q = build_games_query(engine="stockfish")
        must = q["query"]["bool"]["must"]
        assert len(must) == 1
        bool_clause = must[0]["bool"]
        assert bool_clause["minimum_should_match"] == 1
        should_terms = [list(s["term"].items())[0] for s in bool_clause["should"]]
        assert ("white", "stockfish") in should_terms
        assert ("black", "stockfish") in should_terms


    def test_date_range_emits_range_clause():
        q = build_games_query(date_from="2026-01-01", date_to="2026-04-05")
        must = q["query"]["bool"]["must"]
        range_clauses = [m for m in must if "range" in m]
        assert len(range_clauses) == 1
        rc = range_clauses[0]["range"]["completed_at"]
        assert rc["gte"] == "2026-01-01"
        assert rc["lte"] == "2026-04-05"


    def test_eco_and_result_terms():
        q = build_games_query(opening_eco="C20", result="1-0")
        must = q["query"]["bool"]["must"]
        terms = [list(m["term"].items())[0] for m in must if "term" in m]
        assert ("opening_eco", "C20") in terms
        assert ("result", "1-0") in terms


    def test_pagination():
        q = build_games_query(offset=100, limit=25)
        assert q["from"] == 100
        assert q["size"] == 25
    ```

    **Step D: Create `services/api/tests/integration/test_games_list.py`:**
    ```python
    """Integration tests for /api/v1/games list endpoint (API-01)."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from httpx import AsyncClient


    def _es_hit(game_id: str, white: str, black: str) -> dict:
        return {
            "_source": {
                "game_id": game_id,
                "white": white,
                "black": black,
                "result": "1-0",
                "termination": "checkmate",
                "move_count": 40,
                "opening_eco": "C20",
                "started_at": "2026-04-05T12:00:00+00:00",
                "completed_at": "2026-04-05T12:05:00+00:00",
            }
        }


    async def test_games_list_returns_paginated_from_es(client: AsyncClient, mock_es_client):
        mock_es_client.search = AsyncMock(return_value={
            "hits": {
                "total": {"value": 2},
                "hits": [
                    _es_hit("11111111-1111-1111-1111-111111111111", "stockfish", "lc0"),
                    _es_hit("22222222-2222-2222-2222-222222222222", "lc0", "stockfish"),
                ],
            }
        })
        # Settings fake — attach es_index_name
        client._transport.app.state.settings = SimpleNamespace(es_index_name="chess-games")

        response = await client.get("/api/v1/games")
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 2
        assert body["offset"] == 0
        assert body["limit"] == 50
        assert len(body["items"]) == 2
        assert body["items"][0]["white"] == "stockfish"


    async def test_games_list_passes_engine_filter(client: AsyncClient, mock_es_client):
        mock_es_client.search = AsyncMock(return_value={
            "hits": {"total": {"value": 0}, "hits": []}
        })
        client._transport.app.state.settings = SimpleNamespace(es_index_name="chess-games")

        response = await client.get("/api/v1/games?engine=stockfish")
        assert response.status_code == 200
        assert mock_es_client.search.await_count == 1
        call_kwargs = mock_es_client.search.await_args.kwargs
        body = call_kwargs["body"]
        must = body["query"]["bool"]["must"]
        # engine filter is a bool.should with white/black terms
        assert any(
            "bool" in m and "should" in m["bool"]
            for m in must
        )


    async def test_games_list_pg_fallback(client: AsyncClient, mock_session):
        # PG path: execute returns rows, scalar returns count
        row = SimpleNamespace(
            id="33333333-3333-3333-3333-333333333333",
            white="stockfish", black="lc0", result="1-0", termination="checkmate",
            move_count=40, opening_eco="C20",
            started_at="2026-04-05T12:00:00+00:00",
            completed_at="2026-04-05T12:05:00+00:00",
        )
        exec_result = MagicMock()
        exec_result.all = MagicMock(return_value=[row])
        mock_session.execute = AsyncMock(return_value=exec_result)
        mock_session.scalar = AsyncMock(return_value=1)

        response = await client.get("/api/v1/games?source=pg")
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        assert len(body["items"]) == 1
        assert body["items"][0]["white"] == "stockfish"
    ```

    Run `cd services/api && uv run pytest tests/unit/test_es_query_builder.py tests/integration/test_games_list.py -x -q`. All tests must pass.
  </action>
  <verify>
    <automated>cd services/api && uv run pytest tests/unit/test_es_query_builder.py tests/integration/test_games_list.py -x -q 2>&1 | tail -15; grep -c "def build_games_query" services/api/src/es/queries.py; grep -c '@router.get("/games")' services/api/src/routers/games.py; grep -c "selectinload" services/api/src/routers/games.py</automated>
  </verify>
  <acceptance_criteria>
    - `services/api/src/es/queries.py` exists and defines `build_games_query` with signature `(engine, date_from, date_to, opening_eco, result, offset, limit)`
    - `services/api/src/routers/games.py` contains `@router.get("/games")` (list) in addition to existing `@router.get("/games/{game_id}")` and `/pgn` handler
    - `services/api/src/routers/games.py` uses `selectinload` EXACTLY ONCE (only in the detail handler, never in the list handler — Pitfall 4)
    - `services/api/tests/unit/test_es_query_builder.py` contains 5+ tests
    - `services/api/tests/integration/test_games_list.py` contains `test_games_list_returns_paginated_from_es`, `test_games_list_passes_engine_filter`, `test_games_list_pg_fallback`
    - `cd services/api && uv run pytest -x -q` exits 0 (full suite green, no regression from 05-01)
  </acceptance_criteria>
  <done>API-01 complete — paginated games list with all filters via ES, PG fallback via `?source=pg`. Query builder fully unit tested. Integration tests cover both backends.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 3: Bulk PGN export (streaming) + /live-games proxy router</name>
  <files>
    services/api/src/routers/games.py,
    services/api/src/routers/live.py,
    services/api/src/schemas/live.py,
    services/api/src/schemas/__init__.py,
    services/api/src/main.py,
    services/api/tests/integration/test_pgn_bulk.py,
    services/api/tests/integration/test_live_games_proxy.py
  </files>
  <read_first>
    - services/api/src/routers/games.py (current state from Task 2 — appends bulk export handler)
    - services/api/src/main.py (lifespan already owns matchmaker_client from 05-01 — we include a new live router)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Pattern 7 "PGN Download — Single + Bulk Streaming"
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Pattern 12 "Live-Games Proxy"
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Anti-Patterns to Avoid" — bullet "Loading all games into memory for bulk PGN export"
    - .planning/phases/05-api-dashboard/05-CONTEXT.md §"Claude's Discretion" — bulk PGN export shape, 10k cap
    - services/api/src/config.py (Settings.max_bulk_pgn_games field added in 05-01)
  </read_first>
  <behavior>
    - Test 1 (integration test_pgn_bulk_streams_pgns): `GET /api/v1/games/export.pgn` returns 200 with `Content-Type: application/x-chess-pgn` and `Content-Disposition: attachment; filename="arena-games.pgn"`; body is the concatenation of N pgn blobs separated by `\n\n`
    - Test 2 (integration test_pgn_bulk_respects_filters): `GET /api/v1/games/export.pgn?engine=stockfish&result=1-0` issues a SQL select with those filters (verified via inspecting mock call args)
    - Test 3 (integration test_pgn_bulk_respects_max_cap): max_bulk_pgn_games from settings caps the query LIMIT (verified by inspecting SQL limit parameter)
    - Test 4 (integration test_live_games_proxy_returns_matchmaker_data): `GET /api/v1/live-games` calls `matchmaker_client.get("/live-games")` and returns the JSON verbatim
    - Test 5 (integration test_live_games_proxy_503_on_error): if `matchmaker_client.get` raises, endpoint returns 503
  </behavior>
  <action>
    **Step A: INSERT `GET /games/export.pgn` bulk export at the TOP of `services/api/src/routers/games.py`, BEFORE the existing `@router.get("/games/{game_id}")` handler.**

    **CRITICAL — FastAPI matches routes in definition order.** The existing file (from 05-01 Task 3) already registers `@router.get("/games/{game_id}")` and `@router.get("/games/{game_id}/pgn")`. If `/games/export.pgn` is placed AFTER those, FastAPI will route `/games/export.pgn` to the `{game_id}` handler and return 422 because `export.pgn` is not a valid UUID. The bulk export handler + its `_pgn_iter` helper MUST be inserted ABOVE the first `@router.get("/games/{game_id}")` line.

    Insert the following code block at the TOP of `services/api/src/routers/games.py`, immediately AFTER the existing imports and the `router = APIRouter(...)` line (or the list handler `@router.get("/games")` added in Task 2 of this plan, if present — i.e. the block must be BEFORE any `/games/{game_id}` route), but BEFORE any `@router.get("/games/{...}")` handler. Add the new imports to the existing import block at the top of the file:

    ```python
    from typing import AsyncIterator
    from fastapi.responses import StreamingResponse
    from sqlalchemy import and_


    async def _pgn_iter(
        session: AsyncSession,
        *,
        engine: Optional[str],
        date_from: Optional[str],
        date_to: Optional[str],
        opening_eco: Optional[str],
        result: Optional[str],
        cap: int,
    ) -> AsyncIterator[bytes]:
        """Stream PGN blobs from PG matching filters, up to `cap` games.

        RESEARCH.md Pattern 7 + anti-pattern "do not load all games in memory".
        Uses session.stream_scalars() + yield_per=100 for batched row streaming.
        Plain concatenation with double newline between games is the standard
        chess-tool format (lichess, chessbase) — do NOT zip.
        """
        conditions = [GameModel.result != "*"]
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

        Hard-capped by Settings.max_bulk_pgn_games (default 10,000 per CONTEXT.md).
        """
        settings = request.app.state.settings
        cap = getattr(settings, "max_bulk_pgn_games", 10_000)
        return StreamingResponse(
            _pgn_iter(
                session,
                engine=engine, date_from=date_from, date_to=date_to,
                opening_eco=opening_eco, result=result, cap=cap,
            ),
            media_type="application/x-chess-pgn",
            headers={
                "Content-Disposition": 'attachment; filename="arena-games.pgn"',
            },
        )
    ```

    **Step B: Create `services/api/src/schemas/live.py`:**
    ```python
    """Pydantic response model for /api/v1/live-games."""
    from __future__ import annotations
    from typing import Optional

    from pydantic import BaseModel


    class LiveGame(BaseModel):
        game_id: str
        white: str
        black: str
        fen: str
        last_move_uci: Optional[str] = None
        last_move_san: Optional[str] = None
        move_number: int
        last_eval_cp: Optional[int] = None
        started_at: str
    ```

    Update `services/api/src/schemas/__init__.py` to also export `LiveGame`:
    ```python
    from .games import GameDetail, GameSummary, MoveOut, PaginatedGames
    from .live import LiveGame
    from .ratings import CrossTableRow, OpeningStatsRow, StandingsRow

    __all__ = [
        "GameDetail", "GameSummary", "MoveOut", "PaginatedGames",
        "StandingsRow", "CrossTableRow", "OpeningStatsRow", "LiveGame",
    ]
    ```

    **Step C: Create `services/api/src/routers/live.py`** (RESEARCH.md Pattern 12):
    ```python
    """Live-games proxy router (API-exposed path for matchmaker's in-memory /live-games).

    Dashboard hits /api/v1/live-games (same origin via Istio HTTPRoute). This
    handler proxies to matchmaker.chess-services.svc.cluster.local:8000/live-games
    through the lifespan-owned httpx.AsyncClient. Single origin for the SPA
    (CONTEXT.md D-03a), matchmaker stays internal-only.
    """
    from __future__ import annotations

    import logging

    import httpx
    from fastapi import APIRouter, HTTPException, Request

    logger = logging.getLogger(__name__)

    router = APIRouter(tags=["live"])


    @router.get("/live-games")
    async def live_games_proxy(request: Request) -> list[dict]:
        """Proxy to matchmaker /live-games. Returns JSON array verbatim."""
        client: httpx.AsyncClient = request.app.state.matchmaker_client
        try:
            resp = await client.get("/live-games")
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as exc:
            logger.warning("matchmaker /live-games unavailable: %s", exc)
            raise HTTPException(status_code=503, detail=f"matchmaker unavailable: {exc}")
    ```

    **Step D: Update `services/api/src/routers/__init__.py`** to export `live`:
    ```python
    from . import cross_table, games, live, openings, standings

    __all__ = ["games", "standings", "cross_table", "openings", "live"]
    ```

    **Step E: Update `services/api/src/main.py` to include the live router.**

    Add `live` to the router imports and `app.include_router` calls:
    ```python
    from src.routers import cross_table, games, live, openings, standings
    ...
    app.include_router(games.router, prefix="/api/v1")
    app.include_router(standings.router, prefix="/api/v1")
    app.include_router(cross_table.router, prefix="/api/v1")
    app.include_router(openings.router, prefix="/api/v1")
    app.include_router(live.router, prefix="/api/v1")
    ```

    **Step F: Create `services/api/tests/integration/test_pgn_bulk.py`:**
    ```python
    """Integration tests for GET /api/v1/games/export.pgn (API-05 bulk)."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    import pytest
    from httpx import AsyncClient


    class _AsyncStreamIter:
        """Async iterator that yields the given PGN strings."""
        def __init__(self, pgns: list[str]):
            self._pgns = iter(pgns)

        def __aiter__(self):
            return self

        async def __anext__(self):
            try:
                return next(self._pgns)
            except StopIteration:
                raise StopAsyncIteration


    async def test_bulk_export_streams_concatenated_pgns(client: AsyncClient, mock_session):
        pgns = ['[Event "Test"]\n\n1. e4 e5 1-0', '[Event "Test 2"]\n\n1. d4 d5 0-1']
        mock_session.stream_scalars = AsyncMock(return_value=_AsyncStreamIter(pgns))

        # Attach settings with cap
        client._transport.app.state.settings = SimpleNamespace(
            es_index_name="chess-games", max_bulk_pgn_games=10_000,
        )

        response = await client.get("/api/v1/games/export.pgn")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("application/x-chess-pgn")
        assert 'attachment; filename="arena-games.pgn"' in response.headers["content-disposition"]
        body = response.text
        assert '1. e4 e5 1-0' in body
        assert '1. d4 d5 0-1' in body


    async def test_bulk_export_respects_cap(client: AsyncClient, mock_session):
        mock_session.stream_scalars = AsyncMock(return_value=_AsyncStreamIter([]))
        client._transport.app.state.settings = SimpleNamespace(
            es_index_name="chess-games", max_bulk_pgn_games=100,
        )

        response = await client.get("/api/v1/games/export.pgn")
        assert response.status_code == 200
        # Verify the SQL select had .limit(100) — inspect the Select statement passed to stream_scalars
        assert mock_session.stream_scalars.await_count == 1
        stmt = mock_session.stream_scalars.await_args.args[0]
        # SQLAlchemy 2.0 Select has ._limit or .get_final_froms — use the compile representation
        compiled = str(stmt.compile(compile_kwargs={"literal_binds": True}))
        assert "LIMIT 100" in compiled.upper()


    async def test_bulk_export_applies_engine_filter(client: AsyncClient, mock_session):
        mock_session.stream_scalars = AsyncMock(return_value=_AsyncStreamIter([]))
        client._transport.app.state.settings = SimpleNamespace(
            es_index_name="chess-games", max_bulk_pgn_games=10_000,
        )

        response = await client.get("/api/v1/games/export.pgn?engine=stockfish")
        assert response.status_code == 200
        stmt = mock_session.stream_scalars.await_args.args[0]
        compiled = str(stmt.compile(compile_kwargs={"literal_binds": True}))
        assert "stockfish" in compiled  # white = 'stockfish' OR black = 'stockfish' in WHERE
    ```

    **Step G: Create `services/api/tests/integration/test_live_games_proxy.py`:**
    ```python
    """Integration tests for /api/v1/live-games proxy (Pattern 12)."""
    from unittest.mock import AsyncMock, MagicMock

    import httpx
    import pytest
    from httpx import AsyncClient


    def _fake_response(status: int, json_body):
        req = httpx.Request("GET", "http://matchmaker/live-games")
        return httpx.Response(status, request=req, json=json_body)


    async def test_live_games_proxy_returns_matchmaker_json(client: AsyncClient):
        expected = [{
            "game_id": "g-1", "white": "stockfish", "black": "lc0",
            "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
            "last_move_uci": "e2e4", "last_move_san": "e4",
            "move_number": 1, "last_eval_cp": 20,
            "started_at": "2026-04-05T12:00:00+00:00",
        }]
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=_fake_response(200, expected))
        client._transport.app.state.matchmaker_client = mock_client

        response = await client.get("/api/v1/live-games")
        assert response.status_code == 200
        assert response.json() == expected
        mock_client.get.assert_awaited_once_with("/live-games")


    async def test_live_games_proxy_returns_503_on_error(client: AsyncClient):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))
        client._transport.app.state.matchmaker_client = mock_client

        response = await client.get("/api/v1/live-games")
        assert response.status_code == 503
    ```

    Run `cd services/api && uv run pytest -x -q`. Full suite must pass.
  </action>
  <verify>
    <automated>cd services/api && uv run pytest -x -q 2>&1 | tail -20; grep -c "StreamingResponse" services/api/src/routers/games.py; grep -c "stream_scalars" services/api/src/routers/games.py; grep -c "yield_per=100" services/api/src/routers/games.py; grep -c "live.router" services/api/src/main.py; bash -c 'export_line=$(grep -n "export.pgn" services/api/src/routers/games.py | head -1 | cut -d: -f1); id_line=$(grep -n "games/{game_id}" services/api/src/routers/games.py | head -1 | cut -d: -f1); test -n "$export_line" && test -n "$id_line" && test "$export_line" -lt "$id_line" && echo ROUTE_ORDER_OK || echo ROUTE_ORDER_BAD'</automated>
  </verify>
  <acceptance_criteria>
    - `services/api/src/routers/games.py` contains `@router.get("/games/export.pgn")` and uses `StreamingResponse` + `session.stream_scalars` + `execution_options(yield_per=100)`
    - `services/api/src/routers/games.py` contains `_pgn_iter` async generator with `and_(*conditions)` WHERE clause construction
    - **Route ordering (CRITICAL): in `services/api/src/routers/games.py`, the `@router.get("/games/export.pgn")` line number MUST be strictly LESS than the `@router.get("/games/{game_id}")` line number, verified by:** `grep -n 'export.pgn' services/api/src/routers/games.py | head -1` returning a line number strictly LESS than `grep -n 'games/{game_id}' services/api/src/routers/games.py | head -1`
    - `services/api/src/routers/live.py` exists and defines `@router.get("/live-games")` calling `request.app.state.matchmaker_client.get("/live-games")`
    - `services/api/src/schemas/live.py` defines `class LiveGame` with fields `game_id, white, black, fen, last_move_uci, last_move_san, move_number, last_eval_cp, started_at`
    - `services/api/src/main.py` includes the live router: `app.include_router(live.router, prefix="/api/v1")`
    - `services/api/src/routers/__init__.py` exports `live` in `__all__`
    - `services/api/tests/integration/test_pgn_bulk.py` exists with 3 tests (stream, cap, filter)
    - `services/api/tests/integration/test_live_games_proxy.py` exists with 2 tests (success, 503)
    - `cd services/api && uv run pytest -x -q` exits 0 (full suite — at least 15 tests passing)
    - Bulk export response header contains `attachment; filename="arena-games.pgn"`
  </acceptance_criteria>
  <done>API-01 and API-05 complete end-to-end. `/api/v1/live-games` proxies to matchmaker. The api service exposes all public routes needed by the dashboard. Every test green. Wave 2 api side done.</done>
</task>

</tasks>

<verification>
```bash
cd services/api && uv run pytest -q
cd services/matchmaker && uv run pytest -q
# All tests pass across both services

# Sanity checks:
grep -c "def snapshot" services/matchmaker/src/game/runner.py       # 1 (synchronous)
grep -c "class LiveGameRegistry" services/matchmaker/src/live_registry.py   # 1
grep -c "@app.get(\"/live-games\")" services/matchmaker/src/main.py # 1
grep -c "stream_scalars" services/api/src/routers/games.py          # 1
grep -c "yield_per=100" services/api/src/routers/games.py           # 1
grep -c "live.router" services/api/src/main.py                      # 1
```
</verification>

<success_criteria>
- `GET /api/v1/games` returns paginated JSON with filter support (API-01)
- `GET /api/v1/games/export.pgn` streams concatenated PGNs (API-05 bulk)
- `GET /api/v1/live-games` proxies matchmaker state to the dashboard (DASH-01 data source)
- Matchmaker `LiveGameRegistry` populated from `_run_game`, snapshot is lock-safe (Pitfall 8)
- `GameRunner.snapshot()` is synchronous and returns full required field set
- Full matchmaker + api test suites green, zero regressions
- Zero schema changes (D-05 honored)
</success_criteria>

<output>
After completion, create `.planning/phases/05-api-dashboard/05-02-SUMMARY.md` documenting:
- Files created vs modified
- Pitfall 8 verification (lock-hold window, sync snapshot)
- Test counts added to matchmaker and api suites
- Confirmation that `/live-games` works end-to-end (matchmaker → api proxy)
- Any deviations from RESEARCH.md Patterns 2/7/12/13
</output>
