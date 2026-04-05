---
phase: 04-analytics-ratings
plan: 04
subsystem: analytics
tags: [fastapi, async, sqlalchemy, httpx, helm, skaffold, backfill, idempotent, upsert]

# Dependency graph
requires:
  - phase: 04-analytics-ratings/04-01
    provides: services/analyzer scaffold, duplicated ORM (GameModel/MoveModel/EngineRatingModel), Alembic 0004, Wave 0 test stubs
  - phase: 04-analytics-ratings/04-02
    provides: src/elo.py — compute_update, expected_score, EloUpdate, K_FACTOR, INITIAL_RATING
  - phase: 04-analytics-ratings/04-03
    provides: src/eco/classifier.py — ECOClassifier.from_bundled_data(), classify(pgn_text)
provides:
  - "services/analyzer/src/processor.py — idempotent process_game with name-ordered SELECT FOR UPDATE locks"
  - "services/analyzer/src/backfill.py — periodic unprocessed-games sweep wrapped in asyncio.Lock"
  - "services/analyzer/src/main.py — FastAPI app with lifespan pre-seed, classifier load, backfill task, /ingest/health/ready endpoints"
  - "services/analyzer/src/config.py — Settings BaseSettings with parse_engine_names()"
  - "services/analyzer/src/db/engine.py + __init__.py — async engine/session factory (expire_on_commit=False)"
  - "services/matchmaker/src/analyzer_client.py — httpx-based AnalyzerClient with 2s timeout, fire-and-forget semantics"
  - "services/matchmaker persistence + main.py lifespan wiring — analyzer_client threaded through _matchmaking_loop -> _run_game -> persist_game"
  - "deploy/helm/analyzer/ Helm chart depending on chess-common 0.2.0 (Chart.yaml, values.yaml, one-line templates)"
  - "skaffold.yaml registry.localhost:5050/analyzer build artifact (single-context services/analyzer) + analyzer Helm release in chess-services"
  - "deploy/helm/matchmaker/values.yaml ANALYZER_URL env var"
  - "ANLYT-01/02/03/04 all satisfied; Phase 4 complete"
affects: [05-api-dashboard, phase-05-api-dashboard]

# Tech tracking
tech-stack:
  added: []  # All deps were already in services/analyzer/pyproject.toml from Plan 04-01
  patterns:
    - "FastAPI lifespan with pre-seed via INSERT ... ON CONFLICT DO NOTHING to eliminate first-engine race"
    - "Idempotent per-row processor with early-exit on processed_at IS NOT NULL + name-ordered SELECT FOR UPDATE for deadlock prevention"
    - "Backfill loop wrapped in asyncio.Lock to skip overlapping ticks if processing is slower than interval"
    - "Fire-and-forget HTTP push from matchmaker to analyzer: exceptions logged WARN, never retried (backfill is the retry path)"
    - "Hybrid event + reconciliation trigger model: push for low latency, periodic poll for robustness"
    - "Duck-typed SimpleNamespace test fixtures over mocked AsyncSession (Phase 3 pattern extended)"

key-files:
  created:
    - services/analyzer/src/config.py
    - services/analyzer/src/db/engine.py
    - services/analyzer/src/processor.py
    - services/analyzer/src/backfill.py
    - services/analyzer/src/main.py
    - services/matchmaker/src/analyzer_client.py
    - deploy/helm/analyzer/Chart.yaml
    - deploy/helm/analyzer/Chart.lock
    - deploy/helm/analyzer/values.yaml
    - deploy/helm/analyzer/templates/deployment.yaml
    - deploy/helm/analyzer/templates/service.yaml
  modified:
    - services/analyzer/src/db/__init__.py (was empty — now re-exports create_db_engine, create_session_factory)
    - services/analyzer/tests/integration/test_processor.py (Wave 0 skip removed, 8 real tests)
    - services/matchmaker/src/config.py (analyzer_url field added)
    - services/matchmaker/src/persistence.py (analyzer_client kwarg + post-commit notify with WARN-log swallow)
    - services/matchmaker/src/main.py (AnalyzerClient wired through lifespan, _matchmaking_loop, _run_game; close on shutdown)
    - services/matchmaker/tests/unit/test_analyzer_client.py (Wave 0 skip removed, 5 real tests)
    - services/matchmaker/tests/integration/test_phase4_regressions.py (Wave 0 skip removed, 5 real tests)
    - deploy/helm/matchmaker/values.yaml (ANALYZER_URL env var appended)
    - skaffold.yaml (analyzer build artifact + Helm release)

key-decisions:
  - "Name-ordered SELECT FOR UPDATE in process_game — sorted([white, black]) ensures deadlock-free lock acquisition when two games for the same engine pair race (Pitfall 2 prevention)"
  - "asyncio.Lock wraps backfill tick body — if previous tick is still running, skip this interval entirely rather than queuing work"
  - "FastAPI lifespan pre-seeds engine_ratings via pg_insert(...).on_conflict_do_nothing() from ENGINE_LIST — eliminates first-game-for-new-engine race; _get_or_create_rating is retained as fallback for engines not in ENGINE_LIST"
  - "/ingest returns 202 Accepted and schedules processing via asyncio.create_task + _safe_process wrapper that swallows exceptions (D-05: backfill handles retries)"
  - "Matchmaker push hook is additive and positioned AFTER session.commit AND AFTER es_worker.enqueue — preserves existing PG-first contract without changing ordering of prior Phase 3 side effects"
  - "httpx.Response in tests needs a bound httpx.Request for raise_for_status to succeed — introduced _resp() helper (minor test-infra fix, not a deviation)"
  - "analyzer_client type hint omitted from persistence.persist_game signature to avoid circular import between persistence.py and analyzer_client.py"

patterns-established:
  - "Idempotent processor pattern: load with FOR UPDATE -> early-exit if already-processed -> name-sorted dependency locks -> single commit"
  - "Pre-seed + lazy fallback: lifespan populates known identifiers via ON CONFLICT DO NOTHING, processor creates on-demand for unknown ones"
  - "Helm chart template one-liners: {{- include \"chess-common.<resource>\" . }} — all service-specific config lives in values.yaml"
  - "Fire-and-forget push with backfill safety net: 2s timeout, no retries, WARN log on failure — async safety net handles all misses"

requirements-completed: [ANLYT-01, ANLYT-02, ANLYT-03, ANLYT-04]

# Metrics
duration: 13min
completed: 2026-04-05
---

# Phase 04 Plan 04: Analyzer Wiring, Push Integration, and Deployment Summary

**Wired Elo math (04-02) and ECO classifier (04-03) into a deployable analyzer FastAPI service with idempotent processor, backfill loop, matchmaker push hook, Helm chart, and Skaffold registration — Phase 4 complete.**

## Performance

- **Duration:** ~13 minutes
- **Started:** 2026-04-05T07:05:41Z
- **Completed:** 2026-04-05T07:18:37Z
- **Tasks:** 3 (two TDD auto, one auto)
- **Commits:** 5 (2 test RED + 3 feat GREEN, plus this docs commit)
- **Files created:** 11
- **Files modified:** 9

## Accomplishments

- **Analyzer processor is idempotent and deadlock-safe.** `process_game()` early-exits on `processed_at IS NOT NULL`, acquires engine_ratings rows via `SELECT FOR UPDATE` in a name-sorted order so two concurrent process_game calls for the same engine pair can never deadlock (Pitfall 2).
- **Backfill loop ships with overlap protection.** Module-level `asyncio.Lock` is inspected before each tick; if a previous tick is still running (e.g., large backlog), the new tick is skipped rather than queued, preventing snowballing work.
- **FastAPI app boots with lifespan pre-seed + classifier load + backfill task.** `ECOClassifier.from_bundled_data()` loads 3663 positions in ~600ms; `_preseed_engine_ratings()` does an `INSERT ... ON CONFLICT DO NOTHING` over the parsed `ENGINE_LIST`; backfill runs as a background asyncio task; `/health` / `/ready` / `/ingest` endpoints live on `app.state.session_factory` + `app.state.classifier`.
- **Matchmaker pushes to analyzer after every game commit.** `AnalyzerClient` wraps `httpx.AsyncClient` with a 2s timeout. `persist_game` calls `analyzer_client.notify(str(game_id))` after `session.commit()` AND after `es_worker.enqueue()`, wrapped in `try/except` that logs WARN and returns normally — the backfill loop is the retry mechanism per D-05.
- **Helm chart lints green.** `deploy/helm/analyzer/` depends on `chess-common` v0.2.0, references `k3d-chess-registry:5050/analyzer`, wires `DATABASE_URL` from the `chess-db-app` CloudNativePG secret, `ENGINE_LIST` matching matchmaker verbatim, and distinct `/health`/`/ready` probes.
- **Skaffold registers the new service cleanly.** Single-context build artifact `context: services/analyzer` mirrors the matchmaker pattern — no cross-service `COPY`, no `sed` toml rewriting (revision 1 Blocker 1 guardrail holds). Analyzer helm release appended to `chess-services` namespace group.
- **Zero test regressions.** Analyzer suite: 49/49 (was 41, +8 processor integration). Matchmaker suite: 46/46 (was 36, +5 analyzer_client + 5 Phase 3 regressions). All 4 ANLYT requirements are now test-covered end-to-end.

## Task Commits

Each task was committed atomically; TDD tasks produced RED+GREEN commit pairs.

1. **Task 1 (RED): Add failing integration tests for process_game** — `4b14259` (test)
2. **Task 1 (GREEN): Implement analyzer core (config, db, processor, backfill)** — `27e74ea` (feat)
3. **Task 2 (RED): Add failing tests for analyzer push + Phase 3 regressions** — `7a05e9d` (test)
4. **Task 2 (GREEN): Wire analyzer FastAPI app + matchmaker push hook** — `619d99d` (feat)
5. **Task 3: Analyzer Helm chart, skaffold integration, matchmaker ANALYZER_URL** — `058e60f` (feat)

**Plan metadata commit:** pending (will include this SUMMARY.md, STATE.md, ROADMAP.md, REQUIREMENTS.md).

## Files Created/Modified

### Created (11)

**Analyzer service code (Tasks 1-2):**
- `services/analyzer/src/config.py` — `Settings(BaseSettings)` with `database_url`, `engine_list`, `backfill_interval_s`, `backfill_batch_size`; `async_database_url` property transforms `postgresql://` → `postgresql+asyncpg://` if needed; `parse_engine_names()` extracts NAMES only from ENGINE_LIST.
- `services/analyzer/src/db/engine.py` — Copy verbatim from matchmaker: `create_db_engine` and `create_session_factory` with `expire_on_commit=False`.
- `services/analyzer/src/processor.py` — `process_game(session, game_id, classifier)` — load game FOR UPDATE, early-exit if `processed_at`, classify ECO, acquire engine_ratings in `sorted([white, black])` order, compute Elo update, bump counters, commit. `_get_or_create_rating` fallback inserts with `INITIAL_RATING` for engines not in pre-seed list.
- `services/analyzer/src/backfill.py` — `backfill_loop(session_factory, classifier, settings)` — module-level `_lock = asyncio.Lock()`; each tick checks `_lock.locked()` to skip if overlapping. `_run_once` selects batch via `GameModel.processed_at.is_(None)` ordered by `completed_at ASC`.
- `services/analyzer/src/main.py` — FastAPI app; `@asynccontextmanager lifespan` creates engine/session_factory, loads `ECOClassifier.from_bundled_data()`, runs `_preseed_engine_ratings`, spawns `backfill_loop` task, stashes on `app.state`. Endpoints: `GET /health` (liveness), `GET /ready` (unprocessed_games + rated_engines counts), `POST /ingest` status_code=202 (schedules `_safe_process` via `asyncio.create_task`).

**Matchmaker client (Task 2):**
- `services/matchmaker/src/analyzer_client.py` — `AnalyzerClient(base_url, timeout_seconds=2.0)` holding `httpx.AsyncClient(timeout=httpx.Timeout(...))`. `notify(game_id)` POSTs `{"game_id": game_id}` to `/ingest` and `raise_for_status()`. `close()` calls `aclose()`.

**Helm chart (Task 3):**
- `deploy/helm/analyzer/Chart.yaml` — `name: analyzer`, `version: 0.1.0`, depends on `chess-common` v0.2.0 via `file://../chess-common`.
- `deploy/helm/analyzer/Chart.lock` — dependency lockfile for reproducible chess-common resolution.
- `deploy/helm/analyzer/values.yaml` — `k3d-chess-registry:5050/analyzer:latest`, ClusterIP service on port 8000, cpu/memory requests/limits, liveness `/health` + readiness `/ready` + startup `/health` probes, `ENGINE_LIST` matching matchmaker, `DATABASE_URL` via `chess-db-app` secret, `BACKFILL_INTERVAL_S=60`, `BACKFILL_BATCH_SIZE=50`.
- `deploy/helm/analyzer/templates/deployment.yaml` — `{{- include "chess-common.deployment" . }}`.
- `deploy/helm/analyzer/templates/service.yaml` — `{{- include "chess-common.service" . }}`.

### Modified (9)

- `services/analyzer/src/db/__init__.py` — Was empty; now re-exports `create_db_engine, create_session_factory` and carries the drift-warning docstring explaining why `models.py` is duplicated rather than imported.
- `services/analyzer/tests/integration/test_processor.py` — Wave 0 `pytest.mark.skip` removed, 8 real integration tests added: updates-ratings, idempotent-on-processed, missing-game-returns, writes-eco, draw-counters, black-wins-counters, new-engine-creates-rating, processed_at-set-exactly-once.
- `services/matchmaker/src/config.py` — Added `analyzer_url` field (empty string disables push).
- `services/matchmaker/src/persistence.py` — `persist_game` gains `analyzer_client=None` kwarg; after `session.commit()` and after the ES enqueue block, calls `await analyzer_client.notify(str(game_id))` wrapped in try/except that logs WARN (no re-raise).
- `services/matchmaker/src/main.py` — `from .analyzer_client import AnalyzerClient`; lifespan builds `AnalyzerClient(settings.analyzer_url)` when non-empty; `_matchmaking_loop` and `_run_game` signatures take `analyzer_client: "AnalyzerClient | None" = None` and pass it into `persist_game`; shutdown closes the client before `es_client.close()`.
- `services/matchmaker/tests/unit/test_analyzer_client.py` — Wave 0 skip removed, 5 real tests added: posts-to-ingest, raises-on-timeout, raises-on-5xx, close-releases-client, trailing-slash-stripped. Introduced `_resp()` helper that builds `httpx.Response(..., request=httpx.Request(...))` so `raise_for_status()` can succeed in tests.
- `services/matchmaker/tests/integration/test_phase4_regressions.py` — Wave 0 skip removed, 5 real tests: eval_cp-still-populated, threefold-termination-still-set, still-commits-without-analyzer, notifies-after-commit, swallows-notify-failure.
- `deploy/helm/matchmaker/values.yaml` — Appended `ANALYZER_URL` env var pointing at `http://analyzer.chess-services.svc.cluster.local:8000`.
- `skaffold.yaml` — Added `registry.localhost:5050/analyzer` build artifact with `context: services/analyzer` (single-context, revision 1 clean build) and the analyzer helm release entry in the chess-services namespace group.

## Decisions Made

- **Name-ordered lock acquisition in `process_game`.** `sorted([game.white, game.black])` is used before each `_get_or_create_rating` call. This is the Pitfall 2 deadlock guard from RESEARCH.md: two concurrent games with the same engine pair (e.g., stockfish vs ethereal, one with stockfish as white, one with ethereal as white) would deadlock if locks were acquired in "white then black" order. Sorting by name makes the acquisition order deterministic regardless of color.
- **asyncio.Lock skip-if-running in backfill.** Rather than an `async with` on every tick (which would queue work), the loop checks `_lock.locked()` first and logs-and-skips if a prior tick is still in flight. Keeps catch-up bounded to one concurrent tick and avoids backlogs from growing unboundedly if processing is slower than the interval.
- **Pre-seed + lazy fallback in parallel.** Lifespan `_preseed_engine_ratings` populates known engine names via `pg_insert(...).on_conflict_do_nothing(index_elements=["name"])` so the first game for any engine in `ENGINE_LIST` never races. `_get_or_create_rating` remains as a fallback: if an engine is ever added to `ENGINE_LIST` between restarts or tested in isolation, the processor still creates the row.
- **`202 Accepted` + `asyncio.create_task` for `/ingest`.** The endpoint schedules `_safe_process(game_id, session_factory, classifier)` (wrapper that swallows exceptions with `logger.exception`) and returns `{"status": "accepted"}` immediately. Matchmaker gets a fast reply even if the analyzer is under load; failures in the background path do not propagate back and are instead recovered by the backfill loop on the next tick — D-03/D-05.
- **Additive matchmaker integration.** `persist_game` retains its Phase 3 behavior exactly: build `GameModel`/`MoveModel`, commit, enqueue ES doc. The analyzer hook is appended AFTER the ES enqueue, wrapped in try/except. No existing code moved or reordered. `AnalyzerClient` is passed optionally through the `_matchmaking_loop` -> `_run_game` -> `persist_game` chain as a keyword arg so `analyzer_url=""` cleanly disables the push path.
- **`httpx.Response` test helper `_resp()`.** `httpx.Response.raise_for_status()` requires `self._request` to be set — default construction leaves it as `None` and raises `RuntimeError: Cannot call raise_for_status as the request instance has not been set`. The fix is to construct responses with a bound `httpx.Request` object in tests. Documented here so future httpx version bumps don't silently reintroduce the issue.
- **`analyzer_client` type hint omitted from `persist_game` signature.** Keeping the signature as `analyzer_client=None` (no annotation) avoids a circular import between `persistence.py` and `analyzer_client.py` — the latter does not import persistence, but persistence is imported by main.py which also imports analyzer_client, and keeping persistence loosely typed here is the simplest way to avoid import ordering issues. Runtime duck typing holds: any object exposing `async def notify(game_id: str)` works.

## Deviations from Plan

None — plan executed exactly as written.

No Rule 1 (bug), Rule 2 (missing critical), Rule 3 (blocking), or Rule 4 (architectural) deviations occurred. The only substantive discovery was a test-only infrastructure quirk (httpx.Response requires a bound Request for `raise_for_status`), which was fixed inline in the test file via the `_resp()` helper without changing plan semantics or production code.

## Issues Encountered

- **`httpx.Response.raise_for_status()` `RuntimeError` in first test run.** First pass of `test_notify_posts_to_ingest` failed because the mocked `httpx.Response(202, ...)` had no attached request, so `raise_for_status()` raised `RuntimeError: Cannot call raise_for_status as the request instance has not been set on this response.` Fixed by introducing `_resp(status, **kwargs)` helper that constructs a bound `httpx.Request` alongside the response. Applied to all three test_analyzer_client tests that build a response (posts-to-ingest, 5xx, trailing-slash). Resolution: ~60s, one edit.

## User Setup Required

None - no external service configuration required for local development. The analyzer reuses the same CloudNativePG `chess-db-app` secret that the matchmaker already consumes; DATABASE_URL is injected automatically at deploy time.

## Known Stubs

None. All files created in this plan wire to real data: processor writes real Elo + ECO results to real columns, backfill runs real SQL, AnalyzerClient POSTs to a real HTTP endpoint, Helm chart references a real image and secret. No placeholder components, no hardcoded empty arrays flowing to UI, no "coming soon" text.

## Manual Deploy Verification (Phase Gate Checklist)

Plan 04-04 ends at "code merged, tests green, charts lint, skaffold config valid". The following items are deferred to `/gsd:verify-work` or the phase gate and are NOT required for this plan to be marked complete:

1. `skaffold run` deploys analyzer to `chess-services` namespace without errors.
2. `kubectl logs -n chess-services deploy/analyzer` shows "Analyzer ready (pre-seeded=N engines...)" and "Backfill loop started".
3. `kubectl exec -n chess-infra chess-db-1 -- psql -U app -c "SELECT COUNT(*) FROM engine_ratings"` returns 5 (pre-seeded from ENGINE_LIST).
4. After arena runs ~30 games:
   - `SELECT name, rating, games_played FROM engine_ratings ORDER BY rating DESC` shows rating spread away from 1500.
   - `SELECT opening_eco, COUNT(*) FROM games GROUP BY opening_eco` shows non-NULL ECO codes.
   - `SELECT COUNT(*) FROM games WHERE processed_at IS NULL` trends toward 0 as backfill + push cover misses.
5. `curl http://analyzer.chess-services.svc.cluster.local:8000/ready` returns `{"status":"ready","unprocessed_games":N,"rated_engines":M}`.
6. Matchmaker logs show `"Analyzer push enabled: http://analyzer.chess-services.svc.cluster.local:8000"` at startup.

These items were captured in `.planning/phases/04-analytics-ratings/04-VALIDATION.md` manual-only verifications section and will be exercised at phase gate.

## Next Phase Readiness

**Phase 4 is functionally complete.** All 4 ANLYT requirements are implemented and test-covered:

- **ANLYT-01** (Elo ratings): Plan 04-02 ships the math module; this plan wires it into `process_game` with pre-seed + name-ordered locks. Verified by 28 unit tests + 8 processor integration tests.
- **ANLYT-02** (per-move eval access): Satisfied by Phase 3's `moves.eval_cp` column, which Phase 4 explicitly does NOT touch. Regression-locked by `test_eval_cp_still_populated_after_persist_game`.
- **ANLYT-03** (ECO opening classification): Plan 04-03 ships the classifier; this plan loads it in the analyzer lifespan and writes the result in `process_game`. Verified by 13 classifier unit tests + `test_process_game_writes_eco`.
- **ANLYT-04** (threefold repetition reporting): Satisfied by Phase 2's adjudication writing `termination='threefold_repetition'`, Phase 3's `games.termination` column, and Phase 5's query API (future). Regression-locked by `test_threefold_termination_still_set`.

**Ready for `/gsd:verify-work`** to exercise the manual deploy verification items and close out the phase. Phase 5 (API + dashboard) is unblocked: it can now query `engine_ratings.rating`, `games.opening_eco`, `moves.eval_cp`, and `games.termination` knowing that all writes are idempotent and backfilled. No schema changes required on the Phase 5 path.

**Drift risk watch:** If any future plan touches `services/matchmaker/src/db/models.py` (GameModel, MoveModel, EngineRatingModel), `services/analyzer/src/db/models.py` MUST be updated in the same commit (enforced by the drift-warning docstring in Plan 04-01).

## Self-Check: PASSED

Verified after SUMMARY creation:

- FOUND: services/analyzer/src/config.py
- FOUND: services/analyzer/src/db/engine.py
- FOUND: services/analyzer/src/db/__init__.py (was empty; now re-exports engine helpers)
- FOUND: services/analyzer/src/processor.py
- FOUND: services/analyzer/src/backfill.py
- FOUND: services/analyzer/src/main.py
- FOUND: services/matchmaker/src/analyzer_client.py
- FOUND: deploy/helm/analyzer/Chart.yaml
- FOUND: deploy/helm/analyzer/Chart.lock
- FOUND: deploy/helm/analyzer/values.yaml
- FOUND: deploy/helm/analyzer/templates/deployment.yaml
- FOUND: deploy/helm/analyzer/templates/service.yaml
- FOUND commit `4b14259` test(04-04) RED processor
- FOUND commit `27e74ea` feat(04-04) analyzer core
- FOUND commit `7a05e9d` test(04-04) RED matchmaker integration
- FOUND commit `619d99d` feat(04-04) FastAPI app + push hook
- FOUND commit `058e60f` feat(04-04) Helm chart + skaffold
- Analyzer pytest: 49 passed in 2.23s
- Matchmaker pytest: 46 passed in 12.09s
- Analyzer FastAPI app boots: "Chess Engine Arena - Analyzer | 7 routes"
- helm lint deploy/helm/analyzer: 1 chart(s) linted, 0 chart(s) failed
- helm template renders Deployment + Service with all env vars and /health + /ready probes
- ANLYT-01 spot-check: 29 passed (elo unit tests + updates-ratings integration)
- ANLYT-02 spot-check: test_eval_cp_still_populated_after_persist_game passes
- ANLYT-03 spot-check: 14 passed (eco classifier unit + writes-eco integration)
- ANLYT-04 spot-check: test_threefold_termination_still_set passes
- Forbidden strings absent from services/analyzer/Dockerfile: `COPY ../matchmaker`, `/deps/matchmaker`, `matchmaker_models`, `sed -i` — verified via grep with 0 matches

---
*Phase: 04-analytics-ratings*
*Plan: 04*
*Completed: 2026-04-05*
