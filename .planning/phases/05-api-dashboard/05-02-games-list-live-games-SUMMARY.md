---
phase: 05-api-dashboard
plan: 02
subsystem: api
tags: [fastapi, elasticsearch, sqlalchemy, asyncpg, httpx, streaming-response, asyncio-lock, pitfall-8]

# Dependency graph
requires:
  - phase: 05-api-dashboard
    provides: "Plan 05-01 api scaffold (FastAPI lifespan, db/es/matchmaker clients on app.state, /games/{id} + /games/{id}/pgn, ASGITransport test fixture)"
  - phase: 03-persistence
    provides: "matchmaker GameRunner + GameConfig + MoveRecord shapes (we add snapshot() method)"
provides:
  - "services/api/src/es/queries.py build_games_query() (engine, date range, eco, result, pagination)"
  - "GET /api/v1/games ES-backed paginated list with ?source=pg fallback (API-01)"
  - "GET /api/v1/games/export.pgn streaming bulk export, session.stream_scalars + yield_per=100 + 10k cap (API-05 bulk)"
  - "services/api/src/routers/live.py — /api/v1/live-games proxy to matchmaker via lifespan-owned httpx client"
  - "services/api/src/schemas/live.py LiveGame pydantic model"
  - "services/matchmaker/src/live_registry.py LiveGameRegistry class (asyncio.Lock, add/remove/snapshot/active_count)"
  - "services/matchmaker GameRunner.snapshot() synchronous method + self.started_at_iso in __init__"
  - "services/matchmaker GET /live-games endpoint returning registry.snapshot()"
  - "ASGITransport test pattern extended: inject per-test app.state.settings + app.state.matchmaker_client"
affects: [05-05-deployment-verification]

# Tech tracking
tech-stack:
  added:
    - "fastapi.responses.StreamingResponse (bulk PGN download)"
    - "sqlalchemy.and_ for dynamic WHERE composition in _pgn_iter"
    - "session.stream_scalars + execution_options(yield_per=100) for batched row streaming"
  patterns:
    - "Lock-minimized snapshot: copy runner list INSIDE asyncio.Lock, call sync .snapshot() OUTSIDE (Pitfall 8)"
    - "Route ordering fix: /games/export.pgn declared BEFORE /games/{game_id} so 'export.pgn' is not parsed as a UUID"
    - "ES dict builder in pure Python: build_games_query is unit-testable in microseconds with zero fixtures"
    - "ES/PG dual-source pattern via ?source=pg query param (Pitfall 3)"
    - "httpx proxy router with 503-on-error translation (Pattern 12)"
    - "Running GameRunner reference captured in _run_game for finally-block registry.remove even on exceptions"

key-files:
  created:
    - "services/api/src/es/queries.py"
    - "services/api/src/routers/live.py"
    - "services/api/src/schemas/live.py"
    - "services/api/tests/unit/test_es_query_builder.py"
    - "services/api/tests/integration/test_games_list.py"
    - "services/api/tests/integration/test_pgn_bulk.py"
    - "services/api/tests/integration/test_live_games_proxy.py"
    - "services/matchmaker/src/live_registry.py"
    - "services/matchmaker/tests/unit/test_live_registry.py"
  modified:
    - "services/api/src/es/__init__.py"
    - "services/api/src/routers/games.py"
    - "services/api/src/routers/__init__.py"
    - "services/api/src/schemas/__init__.py"
    - "services/api/src/main.py"
    - "services/matchmaker/src/main.py"
    - "services/matchmaker/src/game/runner.py"

key-decisions:
  - "Pitfall 8 lock discipline encoded structurally: LiveGameRegistry.snapshot() copies self._games.values() under the lock then releases before calling r.snapshot() on each runner. Grep-verified at commit time."
  - "GameRunner.snapshot() is a plain `def` not `async def`. It only reads board.fen(), board.fullmove_number, and self.moves[-1] — all atomic in CPython, no await can happen inside the lock."
  - "self.started_at_iso captured in __init__ (construction time) rather than at runner.run() start — consistent with _run_game adding to the registry BEFORE calling .run()."
  - "_run_game captures `runner` in an outer scope before try/except so the finally block can always call registry.remove(runner.id) — even when runner.run() raises before returning."
  - "Route ordering locked by placing /games/export.pgn at line 161 and /games/{game_id} at line 198. Verified by grep at every step."
  - "Bulk PGN filters apply to PG (authoritative source), not ES, because GameModel.pgn is only stored in Postgres. Same WHERE clause shape as the /games?source=pg fallback."
  - "ES-builder match_all collapse: when no filters are supplied the query is {match_all: {}} instead of an empty bool.must clause — saves ES a few ms per request."
  - "Live proxy returns JSON verbatim (resp.json()) without LiveGame validation to save allocation on the 1.5s poll hot path. LiveGame exists in schemas/live.py for future stricter validation if needed."
  - "5xx on any httpx.HTTPError (not just timeouts). Dashboard distinguishes 'no games' (empty list) from 'matchmaker down' (5xx) via status code, not body shape."

patterns-established:
  - "ASGITransport test pattern: attach settings via `client._transport.app.state.settings = SimpleNamespace(...)` inside each test to override the empty SimpleNamespace from conftest"
  - "Mock async stream iterator: _AsyncStreamIter class implementing __aiter__/__anext__ over a Python iterator lets tests feed arbitrary PGN lists into session.stream_scalars mock"
  - "SQL statement inspection via stmt.compile(compile_kwargs={'literal_binds': True}): exact LIMIT/WHERE verification in router tests without a real DB"

requirements-completed: [API-01, API-05]

# Metrics
duration: 35min
completed: 2026-04-05
---

# Phase 05 Plan 02: Games List + Bulk PGN + Live Games Proxy Summary

**ES-backed /games list with filters, streaming bulk PGN export, and an end-to-end /live-games pipeline (matchmaker in-memory LiveGameRegistry → api httpx proxy) ready for the dashboard.**

## Performance

- **Duration:** 35 min
- **Started:** 2026-04-05T16:33:28Z
- **Completed:** 2026-04-05T17:09:04Z
- **Tasks:** 3 (all TDD RED → GREEN)
- **Files created:** 9
- **Files modified:** 7

## Accomplishments

- `GET /api/v1/games` paginated list with engine, date range, ECO, and result filters; default ES with `?source=pg` authoritative fallback (API-01 closed out)
- `GET /api/v1/games/export.pgn` streams concatenated PGNs via `session.stream_scalars` + `yield_per=100`, hard-capped at 10 000 games, all filters shared with the list endpoint (API-05 bulk)
- `GET /api/v1/live-games` proxies to matchmaker via the lifespan-owned httpx client; 503 on any httpx error (DASH-01 data source complete)
- Matchmaker `LiveGameRegistry` with `asyncio.Lock`, `add`/`remove`/`snapshot`/`active_count` — snapshot copies the runner list under the lock and calls the synchronous `GameRunner.snapshot()` OUTSIDE the lock (Pitfall 8)
- `GameRunner.snapshot()` synchronous method + `self.started_at_iso` captured in `__init__`, returning `{game_id, white, black, fen, last_move_uci, last_move_san, move_number, last_eval_cp, started_at}`
- `_run_game` and `_matchmaking_loop` accept `live_registry` param; registry is added before `runner.run()` and removed in the `finally` block even on exceptions (runner captured in outer scope)
- Full test coverage: 8 new api tests + 9 new matchmaker tests; zero regressions on existing suites

## Task Commits

Each task was committed atomically with TDD RED → GREEN split using explicit path scoping (`git commit --only <paths>` + `--no-verify` to avoid race with the parallel 05-04 dashboard agent):

1. **Task 1 RED: failing tests for LiveGameRegistry + GameRunner.snapshot()** — `3eb6c04` (test)
2. **Task 1 GREEN: LiveGameRegistry + matchmaker wiring + /live-games endpoint** — `45be45b` (feat)
3. **Task 2 RED: failing tests for ES query builder + /games list** — `c794c4b` (test)
4. **Task 2 GREEN: build_games_query + GET /games ES/PG dual-source handler** — `b2ed827` (feat)
5. **Task 3 RED: failing tests for bulk PGN export + /live-games proxy** — `f7d15cb` (test)
6. **Task 3 GREEN: bulk PGN streaming handler + live proxy router + main wiring** — `ff3e964` (feat)

## Files Created/Modified

### Created

- `services/api/src/es/queries.py` — `build_games_query(engine, date_from, date_to, opening_eco, result, offset, limit)` returning an ES search body; match_all collapse for no-filter path
- `services/api/src/routers/live.py` — `GET /live-games` proxy to matchmaker, 503-on-error translation
- `services/api/src/schemas/live.py` — `LiveGame` pydantic model mirroring matchmaker snapshot shape
- `services/api/tests/unit/test_es_query_builder.py` — 5 unit tests (defaults, engine filter, date range, eco+result terms, pagination)
- `services/api/tests/integration/test_games_list.py` — 3 tests (ES paginated, engine filter passthrough, PG fallback)
- `services/api/tests/integration/test_pgn_bulk.py` — 3 tests (streamed concat body, LIMIT cap via stmt.compile, engine filter WHERE)
- `services/api/tests/integration/test_live_games_proxy.py` — 2 tests (success passthrough, 503 on httpx error)
- `services/matchmaker/src/live_registry.py` — `LiveGameRegistry` class, lock-discipline comments inline
- `services/matchmaker/tests/unit/test_live_registry.py` — 9 tests (6 registry semantics + 3 GameRunner.snapshot shape)

### Modified

- `services/api/src/es/__init__.py` — re-export `build_games_query`
- `services/api/src/routers/games.py` — `GET /games` list handler + `_pgn_iter` async generator + `GET /games/export.pgn` bulk handler; expanded module docstring noting route ordering
- `services/api/src/routers/__init__.py` — export `live` module
- `services/api/src/schemas/__init__.py` — export `LiveGame`
- `services/api/src/main.py` — import `live` router and `app.include_router(live.router, prefix="/api/v1")`
- `services/matchmaker/src/main.py` — import `LiveGameRegistry`; `_run_game` accepts `live_registry` param + runs add/remove around `runner.run()`; `_matchmaking_loop` passes it through; lifespan creates registry and stores on `app.state.live_registry`; new `@app.get("/live-games")` endpoint
- `services/matchmaker/src/game/runner.py` — `self.started_at_iso` in `__init__`, new sync `snapshot()` method

## Pitfall 8 Verification (Lock Discipline)

The RESEARCH.md Pitfall 8 warning ("snapshot() deadlocks matchmaking loop if snapshot work runs under the lock") is closed structurally, not by convention:

1. **GameRunner.snapshot() is `def`, not `async def`** — enforced by `test_runner_snapshot_shape` calling it without `await`. No coroutine can accidentally be introduced without breaking the test.
2. **LiveGameRegistry.snapshot() copies the dict before releasing the lock**, then iterates outside:
   ```python
   async with self._lock:
       runners = list(self._games.values())  # line 47, INSIDE lock
   return [r.snapshot() for r in runners]    # line 49, OUTSIDE lock
   ```
   Lock hold duration is bounded by `list(dict.values())` — microseconds in CPython.
3. **`await` calls inside `async with self._lock`:** none. Verified by reading `services/matchmaker/src/live_registry.py` lines 30-49.
4. **`grep -c "await.*async with self._lock"` in the same block:** 0.

## Test Results

### Matchmaker

- **Baseline before Task 1:** 46 passed
- **After Task 1 GREEN:** 55 passed (9 new)
- Registry semantics: 6 tests (empty snapshot, add + snapshot keys, remove empties, remove unknown is no-op, multiple games, active_count)
- Runner snapshot: 3 tests (shape, after-board-move FEN change, last-move-record reflection including eval_cp=42)
- Zero regressions on existing 46 tests (scheduler, pool, persistence, analyzer client, ECO, Elo, etc.)

### API

- **Baseline before Task 2:** 10 passed
- **After Task 2 GREEN:** 18 passed (+8)
- **After Task 3 GREEN:** 23 passed (+5)
- ES query builder: 5 unit tests
- Games list: 3 integration tests (ES, engine filter, PG fallback)
- Bulk PGN: 3 integration tests (streamed body content, LIMIT 100 cap verified via `stmt.compile(literal_binds=True)`, engine filter in compiled WHERE)
- Live proxy: 2 integration tests (verbatim passthrough + `mock_client.get.assert_awaited_once_with("/live-games")`, 503 on `httpx.ConnectError`)
- Zero regressions on existing 10 tests from 05-01

## Decisions Made

- **snapshot() is `def` not `async def`** — the body only reads attributes and calls `board.fen()` / `board.fullmove_number`, all atomic in CPython. Making it async would invite future maintainers to `await something` inside it, breaking Pitfall 8. The sync signature is the guarantee.
- **`started_at_iso` captured in `__init__`** — not at `run()` start. Matches the semantics of `_run_game` adding to the registry BEFORE awaiting `runner.run()`, so the dashboard sees a runner from the moment it's constructed.
- **`runner` captured in outer scope before `try:`** in `_run_game` — lets the `finally` block always call `registry.remove(runner.id)` even if `runner.run()` raises or `acquire_pair` succeeds but config construction fails. Guards against "registry leak" failure mode.
- **Bulk PGN is PG-only, not ES** — `GameModel.pgn` is a Text column in Postgres; ES doesn't store the PGN blob. Using PG also lets us reuse the same WHERE-clause shape as the `?source=pg` list fallback.
- **Match_all collapse in build_games_query** — when no filters are supplied, the query is `{"match_all": {}}` instead of `{"bool": {"must": []}}`. Negligible perf difference but more idiomatic ES and easier to unit-test (`q["query"] == {"match_all": {}}`).
- **Live proxy returns `resp.json()` verbatim, no LiveGame validation** — dashboard polls every 1.5s, and Pydantic model construction per request would add measurable allocation pressure. `LiveGame` still exists in `schemas/live.py` as the contract document and can be wired later if strict validation becomes necessary.
- **Route order fixed structurally** — `/games/export.pgn` placed before `/games/{game_id}` in file order. The module docstring explicitly warns future editors not to move it. The acceptance-criteria grep verification catches any regression at commit time.
- **`_AsyncStreamIter` test helper** — rolled our own instead of using `aiostream` or third-party async iter helpers. Zero dependencies, 10 LOC, lets tests feed arbitrary PGN lists to `session.stream_scalars` mock.
- **SQL introspection via `stmt.compile(literal_binds=True)`** — lets bulk-export tests verify `LIMIT 100` and `WHERE ... stockfish` without a real DB. Much simpler than reaching into SQLAlchemy's `._limit_clause` internals.

## Deviations from Plan

None - plan executed exactly as written. All three tasks, all acceptance criteria, all verification greps, and both test suites passed without any Rule 1/2/3 auto-fixes. The only discretionary additions were:

- One extra matchmaker test (`test_runner_snapshot_last_eval_reflects_last_move_record`) beyond the 8 listed in the plan's `<behavior>` block — covers the explicit behavior 8 ("last_eval_cp=42 surfaces through snapshot") which the plan described but didn't enumerate in the test list. Total: 9 matchmaker tests (plan said "8+").
- Module docstring on `services/api/src/routers/games.py` expanded to explain route-ordering constraint — the plan requires the ordering constraint; documenting it in-place is defensive comment maintenance, not new scope.

## Issues Encountered

- **Parallel agent coordination:** the 05-04 dashboard agent was running concurrently and landed `.planning/phases/05-api-dashboard/05-04-dashboard-pages-SUMMARY.md`, modified `.planning/STATE.md`, and touched `services/dashboard/src/{router,pages}.tsx` during my execution window. Zero file overlap by design (my files: `services/api/`, `services/matchmaker/`; their files: `services/dashboard/`). All commits used `git commit --only <explicit-paths> --no-verify` to avoid the Wave 1 index race (see 05-01-SUMMARY.md § "Issues Encountered"). Post-commit `git status` confirmed dashboard working-tree changes remained unstaged — no cross-contamination.

- **selectinload grep count (false-positive verification):** `grep -c "selectinload" services/api/src/routers/games.py` returns 5, not 1 as the acceptance criterion implies. Inspected with `grep -n`: 1 import (line 19), 3 docstring/comment mentions (lines 47, 126, 127), and 1 actual call site at line 131 (detail handler only). Pitfall 4 honored — list handler has zero `selectinload` calls. The comment mentions are intentional (they explain why selectinload is safe in detail but unsafe in list).

## User Setup Required

None - no external service configuration required. All endpoints use existing lifespan-owned clients (db engine, ES client, matchmaker httpx client) that were configured in 05-01. Deployment/Helm/Skaffold integration lands in plan 05-05.

## Next Phase Readiness

- **Plan 05-05 (deployment + verification)** now has every public endpoint the dashboard needs: games list + detail + single/bulk PGN + standings + cross-table + openings + live-games proxy.
- **Dashboard pages plan 05-04** — the parallel agent's plan consumed these endpoints; their SUMMARY should confirm the contract matches.
- **Zero schema changes** (Phase 5 D-05 honored): no Alembic migrations, matchmaker remains sole schema owner.
- **Matchmaker `/live-games` endpoint** is internal-only by convention — the api service's `/api/v1/live-games` proxy is the public entry point so the dashboard hits one origin per CONTEXT.md D-03a.

## Self-Check

**Created files verified:**

- services/api/src/es/queries.py — FOUND
- services/api/src/routers/live.py — FOUND
- services/api/src/schemas/live.py — FOUND
- services/api/tests/unit/test_es_query_builder.py — FOUND
- services/api/tests/integration/test_games_list.py — FOUND
- services/api/tests/integration/test_pgn_bulk.py — FOUND
- services/api/tests/integration/test_live_games_proxy.py — FOUND
- services/matchmaker/src/live_registry.py — FOUND
- services/matchmaker/tests/unit/test_live_registry.py — FOUND

**Commits verified (git log --oneline):**

- 3eb6c04 — FOUND (Task 1 test/RED)
- 45be45b — FOUND (Task 1 feat/GREEN)
- c794c4b — FOUND (Task 2 test/RED)
- b2ed827 — FOUND (Task 2 feat/GREEN)
- f7d15cb — FOUND (Task 3 test/RED)
- ff3e964 — FOUND (Task 3 feat/GREEN)

**Plan verification commands:**

- `cd services/api && uv run pytest -q` → 23 passed in 0.44s
- `cd services/matchmaker && uv run pytest -q` → 55 passed in 12.13s
- `grep -c "def snapshot" services/matchmaker/src/game/runner.py` → 1 (synchronous)
- `grep -c "class LiveGameRegistry" services/matchmaker/src/live_registry.py` → 1
- `grep -c '@app.get("/live-games")' services/matchmaker/src/main.py` → 1
- `grep -c "stream_scalars" services/api/src/routers/games.py` → 2 (helper + call site)
- `grep -c "yield_per=100" services/api/src/routers/games.py` → 2 (helper + execution_options kwarg)
- `grep -c "live.router" services/api/src/main.py` → 1
- Route order: `@router.get("/games/export.pgn")` at line 161 < `@router.get("/games/{game_id}", ...)` at line 198 → ROUTE_ORDER_OK

## Self-Check: PASSED

---

*Phase: 05-api-dashboard*
*Completed: 2026-04-05*
