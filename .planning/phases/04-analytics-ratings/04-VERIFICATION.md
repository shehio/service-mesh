---
phase: 04-analytics-ratings
verified: 2026-04-05T07:45:00Z
uat_resolved: 2026-04-05T08:25:00Z
status: passed
score: 4/4 must-have success criteria verified + 5/5 UAT items PASS on live k3d cluster
re_verification: false
human_verification_resolved: true
human_verification:
  - test: "Deploy to k3d cluster and run arena for ~30 games; check that engine ratings diverge from 1500"
    expected: "SELECT name, rating, games_played FROM engine_ratings ORDER BY rating DESC shows visible spread (strongest engine >1520, weakest <1480)"
    why_human: "Requires live PostgreSQL and running engines; cannot verify rating convergence from unit tests alone"
  - test: "Query games.opening_eco after ~20 games"
    expected: "SELECT opening_eco, COUNT(*) FROM games WHERE opening_eco IS NOT NULL GROUP BY opening_eco shows non-trivial distribution of ECO codes (multiple different codes, not all NULL)"
    why_human: "Requires real PGN data from actual engine games to confirm the classifier covers real diverse openings played by these engines"
  - test: "Force a threefold repetition game and query after the fact"
    expected: "SELECT COUNT(*) FROM games WHERE termination='threefold_repetition' returns >0; analyzer sets processed_at on such games; opening_eco may be NULL (valid per D-10)"
    why_human: "Requires a live arena game that actually reaches threefold repetition; can't manufacture this in unit tests"
  - test: "Check matchmaker logs show Analyzer push enabled"
    expected: "kubectl logs deploy/matchmaker shows 'Analyzer push enabled: http://analyzer.chess-services.svc.cluster.local:8000' at startup"
    why_human: "Requires deployed cluster; confirms the push path is active at runtime"
  - test: "GET /ready on analyzer pod returns unprocessed_games trending toward 0"
    expected: "curl http://analyzer.chess-services.svc.cluster.local:8000/ready returns {status: ready, unprocessed_games: N, rated_engines: 5}"
    why_human: "Requires live cluster with actual traffic flowing"
---

# Phase 4: Analytics & Ratings Verification Report

**Phase Goal:** Every game contributes to engine Elo ratings, and game data is analyzed for evaluation trends, opening patterns, and repetition occurrences.
**Verified:** 2026-04-05T07:45:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths (Success Criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Each engine has an Elo rating that updates after every completed game, reflecting relative strength | VERIFIED | `engine_ratings` table in Alembic 0004; `process_game` in `processor.py` calls `compute_update` and writes back `white_rating.rating`/`black_rating.rating`; 29 passing tests (28 elo unit + 1 integration) |
| 2 | Per-move evaluation data for any game can be retrieved as a centipawn curve over move number | VERIFIED | `moves.eval_cp` column (Phase 3, `MoveModel`) populated in `persistence.py` line 79; regression test `test_eval_cp_still_populated_after_persist_game` passes; Phase 4 D-11 explicitly defers curve shaping to Phase 5 API |
| 3 | Opening statistics are available per engine, showing win/draw/loss rates classified by ECO code (A00-E99) | VERIFIED | `games.opening_eco` column filled by `process_game` via `ECOClassifier.from_bundled_data()`; 3663-entry Zobrist-hash lookup (verified: Ruy Lopez -> C60, Berlin -> C65, Najdorf -> B90, QGD -> D30); win/draw/loss counters written to `engine_ratings`; 14 passing ECO classifier tests |
| 4 | Threefold repetition occurrences are detected and reported both during games (for adjudication) and after games (for analysis) | VERIFIED | "During": `adjudication.py` line 65 calls `board.can_claim_threefold_repetition()` and sets `termination="threefold_repetition"` (Phase 2); "After": `games.termination` column queryable as `WHERE termination='threefold_repetition'`; `test_threefold_termination_still_set` regression passes |

**Score: 4/4 success criteria verified**

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `services/analyzer/src/elo.py` | K=32, INITIAL_RATING=1500, EloUpdate dataclass, compute_update, expected_score | VERIFIED | 105 lines, frozen dataclass, round() for integers per D-07, ValueError on '*'/invalid result |
| `services/analyzer/src/eco/classifier.py` | ECOClassifier with from_bundled_data() and classify() | VERIFIED | 104 lines, Zobrist-hash lookup, last-match-wins walk, returns None safely for malformed input |
| `services/analyzer/src/eco/data/a.tsv` | Lichess A-section openings, >50 lines | VERIFIED | 789 lines |
| `services/analyzer/src/eco/data/b.tsv` | Lichess B-section openings, >50 lines | VERIFIED | 756 lines |
| `services/analyzer/src/eco/data/c.tsv` | Lichess C-section openings, >100 lines | VERIFIED | 1239 lines |
| `services/analyzer/src/eco/data/d.tsv` | Lichess D-section openings, >100 lines | VERIFIED | 549 lines |
| `services/analyzer/src/eco/data/e.tsv` | Lichess E-section openings, >50 lines | VERIFIED | 335 lines |
| `services/analyzer/src/processor.py` | process_game with idempotency, FOR UPDATE, ECO+Elo | VERIFIED | 154 lines; early-exit on `processed_at IS NOT NULL`; sorted() names for deadlock prevention |
| `services/analyzer/src/backfill.py` | Periodic sweep with asyncio.Lock | VERIFIED | asyncio.Lock; `_lock.locked()` skip check; `completed_at ASC` ordering |
| `services/analyzer/src/main.py` | FastAPI with lifespan, /ingest, /health, /ready | VERIFIED | 7 routes; lifespan pre-seeds via ON CONFLICT DO NOTHING; 202 + create_task |
| `services/analyzer/src/config.py` | Settings with parse_engine_names() | VERIFIED | BaseSettings; `async_database_url` property; `parse_engine_names()` returns names only |
| `services/analyzer/src/db/models.py` | Duplicated ORM (GameModel, MoveModel, EngineRatingModel) | VERIFIED | Verbatim copy of matchmaker models with drift-warning docstring; `processed_at` and `opening_eco` present |
| `services/matchmaker/src/db/models.py` | EngineRatingModel + GameModel.processed_at | VERIFIED | Lines 36-38 `processed_at`; lines 67-84 `EngineRatingModel` |
| `services/matchmaker/alembic/versions/0004_engine_ratings_and_processed_at.py` | Migration: engine_ratings table + games.processed_at + partial index | VERIFIED | `down_revision="608bf961ceee"`; `op.create_table('engine_ratings'...)`; partial index `WHERE processed_at IS NULL` |
| `services/matchmaker/src/analyzer_client.py` | AnalyzerClient with notify() and 2s timeout | VERIFIED | httpx.Timeout(2.0); POST to /ingest; raise_for_status() |
| `deploy/helm/analyzer/Chart.yaml` | Helm chart depending on chess-common v0.2.0 | VERIFIED | `name: analyzer`; `chess-common v0.2.0 file://../chess-common` |
| `deploy/helm/analyzer/values.yaml` | k3d-chess-registry:5050/analyzer; /health, /ready probes | VERIFIED | `k3d-chess-registry:5050/analyzer`; liveness `/health`; readiness `/ready` |
| `deploy/helm/analyzer/templates/deployment.yaml` | chess-common one-liner template | VERIFIED | `{{- include "chess-common.deployment" . }}` |
| `deploy/helm/analyzer/templates/service.yaml` | chess-common one-liner template | VERIFIED | `{{- include "chess-common.service" . }}` |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `services/analyzer/src/main.py` | `services/analyzer/src/processor.py` | `process_game` via `asyncio.create_task` in `/ingest` | WIRED | Line 186: `asyncio.create_task(_safe_process(...))` calls `process_game` |
| `services/analyzer/src/backfill.py` | `services/analyzer/src/processor.py` | `process_game` per unprocessed game | WIRED | Line 71: `await process_game(session, game_id, classifier)` |
| `services/matchmaker/src/persistence.py` | `services/matchmaker/src/analyzer_client.py` | `analyzer_client.notify` after session.commit() | WIRED | Lines 113-121: try/except wrapping `await analyzer_client.notify(str(game_id))` |
| `services/matchmaker/src/main.py` | `services/matchmaker/src/analyzer_client.py` | lifespan creates `AnalyzerClient(settings.analyzer_url)` | WIRED | Lines 182-184: conditional creation; threaded through `_matchmaking_loop` -> `_run_game` -> `persist_game` |
| `skaffold.yaml` | `deploy/helm/analyzer/` | helm release entry in chess-services | WIRED | Lines 42-45: build artifact; lines 93-98: helm release `chartPath: deploy/helm/analyzer` |
| `deploy/helm/matchmaker/values.yaml` | analyzer cluster URL | `ANALYZER_URL` env var | WIRED | Line 73-74: `ANALYZER_URL: http://analyzer.chess-services.svc.cluster.local:8000` |
| `services/analyzer/src/eco/classifier.py` | `services/analyzer/src/eco/data/*.tsv` | `importlib.resources.files("src.eco").joinpath("data")` | WIRED | Lines 48-51: loads a/b/c/d/e.tsv via importlib.resources |
| `services/analyzer/src/processor.py` | `services/analyzer/src/elo.py` | `from src.elo import INITIAL_RATING, compute_update` | WIRED | Line 27: direct import; `compute_update` called at line 85 |
| `services/analyzer/src/processor.py` | `services/analyzer/src/eco/classifier.py` | `classifier.classify(game.pgn)` | WIRED | Lines 66-70: ECO classification called on game PGN |

---

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|-------------------|--------|
| `processor.py` — `engine_ratings.rating` | `white_rating.rating` / `black_rating.rating` | `compute_update()` from `elo.py` + `SELECT FOR UPDATE` DB query | Yes — formula verified (1500,1500,"1-0") -> (1516,1484) | FLOWING |
| `processor.py` — `games.opening_eco` | `eco` from `classifier.classify()` | 3663-entry Zobrist-hash lookup built from real Lichess TSVs | Yes — verified C60/C65/B90/D30 for known openings | FLOWING |
| `processor.py` — `games.processed_at` | `now` from `datetime.now(timezone.utc)` | Real timestamp at commit time | Yes — integration test `test_process_game_sets_processed_at_exactly_once` confirms | FLOWING |
| `moves.eval_cp` (Phase 3, ANLYT-02) | `m.eval_cp` | Engine UCI evaluation via game runner | Yes — passed through from move data in `persistence.py` line 79 | FLOWING |
| `games.termination` (Phase 2, ANLYT-04) | `board.can_claim_threefold_repetition()` | python-chess adjudication in `adjudication.py` line 65 | Yes — regression test locks this in | FLOWING |

---

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Elo formula: equal ratings white wins = +16/-16 | `uv run python -c "from src.elo import compute_update; u=compute_update(1500,1500,'1-0'); assert u.white_new==1516..."` | `EloUpdate(white_new=1516, black_new=1484, white_delta=16, black_delta=-16)` | PASS |
| ECO classifier loads 3663 entries and classifies Ruy Lopez | `uv run python -c "from src.eco.classifier import ECOClassifier; c=ECOClassifier.from_bundled_data()..."` | Entries: 3663, Ruy Lopez: C60, Najdorf: B90, Berlin: C65 | PASS |
| FastAPI app boots with 7 routes | `uv run python -c "from src.main import app; print(len(app.routes))"` | `7` | PASS |
| Analyzer test suite: 49 passed | `uv run pytest tests/ -q` | `49 passed in 2.12s` | PASS |
| Matchmaker test suite: 46 passed | `cd services/matchmaker && uv run pytest tests/ -q` | `46 passed in 12.12s` | PASS |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| ANLYT-01 | 04-02, 04-04 | Elo rating system updating after each game | SATISFIED | `elo.py` + `processor.py` + 28 unit tests + 8 integration tests; `engine_ratings` table in Alembic 0004 |
| ANLYT-02 | 04-04 (D-11) | Per-move eval graph (centipawn curve) | SATISFIED | Phase 3's `moves.eval_cp` column preserved; `persistence.py` line 79 populates it; regression test passes; D-11 explicitly defers curve shaping to Phase 5 API |
| ANLYT-03 | 04-03, 04-04 | Opening statistics per engine by ECO code | SATISFIED | `ECOClassifier` with 3663 Lichess entries; `process_game` writes `games.opening_eco`; wins/draws/losses tracked in `engine_ratings`; 13 classifier unit tests + 1 processor integration test |
| ANLYT-04 | 04-04 (D-12) | Threefold repetition detection and reporting | SATISFIED | "During": Phase 2 `adjudication.py` line 65 (GAME-02, already verified); "After": `games.termination='threefold_repetition'` queryable; regression test `test_threefold_termination_still_set` passes |

**No orphaned requirements.** REQUIREMENTS.md traceability table marks all 4 ANLYT requirements as Phase 4 / Complete.

---

### Decision Compliance Checklist

| Decision | Requirement | Status | Evidence |
|----------|-------------|--------|----------|
| D-06: K=32, initial=1500, standard Elo | Must match constants | COMPLIANT | `elo.py` lines 19-21: `K_FACTOR: int = 32`, `INITIAL_RATING: int = 1500` |
| D-07: engine_ratings as INTEGER, no float leaks | Round integers only | COMPLIANT | `round(white_new_f)` + `round(black_new_f)` in `elo.py`; `test_ratings_are_integers` passes |
| D-08: Per-game update, result strings "1-0"/"0-1"/"1/2-1/2" | ValueError on others | COMPLIANT | `compute_update` raises ValueError for any other value; 6-param test covers `*`, `""`, `foo`, `win`, `1-1`, `1/2` |
| D-09: Fill `games.opening_eco` from PGN | Analyzer writes this column | COMPLIANT | `processor.py` lines 66-70: `game.opening_eco = eco` if classified |
| D-10: NULL opening_eco is valid | No crash on None/unmatched | COMPLIANT | `classify()` returns None for malformed, empty, headers-only PGN; None branch skips assignment |
| D-11: No derived per-move metrics (Phase 4) | No avg_eval, max_swing, etc. | COMPLIANT | No such columns or computations exist anywhere in analyzer src/ |
| D-12: No new columns for ANLYT-04 | Reuse existing termination column | COMPLIANT | Alembic 0004 only adds `engine_ratings` and `games.processed_at` — no repetition flags |
| D-13: Schema additions only: engine_ratings table + processed_at | Strict scope | COMPLIANT | Migration file confirms exactly these two additions plus the partial index |
| No elote dependency | REQUIREMENTS.md §Out of Scope | COMPLIANT | `pyproject.toml` has no elote; formula inlined in `elo.py` |
| No Glicko-2 | REQUIREMENTS.md §Out of Scope | COMPLIANT | Only reference to "Glicko-2" is in `elo.py` docstring explaining why it's excluded |
| No rating history table | Phase 4 scope only current rating | COMPLIANT | No `engine_rating_history` table anywhere |
| No ES index for ratings | Phase 4 writes PG only | COMPLIANT | analyzer has no ES client, no ES imports, no ES in pyproject.toml |
| No `sed -i` in Dockerfile | Revision 1 Blocker 1 fix | COMPLIANT | Dockerfile has no `sed -i` or cross-service COPY |
| No `COPY ../matchmaker` | Single-context Docker build | COMPLIANT | Dockerfile only copies `src/` from its own context |
| No `[tool.uv.sources]` with matchmaker | No cross-service path dep | COMPLIANT | analyzer/pyproject.toml has no `[tool.uv.sources]` |
| No matchmaker_models | No aliased cross-service import | COMPLIANT | grep returns 0 matches |

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `services/matchmaker/src/persistence.py` | 64 | `opening_eco=None` hardcoded in GameModel constructor | INFO | This is the correct pre-Phase-4 state — the analyzer backfills this column. Not a stub; Phase 4's `process_game` fills it via UPDATE. |
| `services/matchmaker/src/persistence.py` | 104 | `"opening_eco": None` in ES doc | INFO | Same as above; the ES doc gets `opening_eco=None` at index time. Phase 5 API can query PG for the filled value. No data lost. |

No blockers or warnings. The two INFO items are intentional pre-population patterns from Phase 3 that Phase 4's analyzer backfills correctly.

---

### Human Verification Required

The following items pass all automated checks but require a live K8s cluster with running engines to verify the full end-to-end behavioral contract.

#### 1. Elo Rating Convergence

**Test:** Deploy analyzer to k3d cluster, run arena for ~30 games, query `SELECT name, rating, games_played FROM engine_ratings ORDER BY rating DESC`.
**Expected:** Visible rating spread from initial 1500 — strongest engine(s) above 1520, weakest below 1480 within 30 games (CONTEXT.md D-06: "engines visibly separate within ~30 games" with K=32).
**Why human:** Rating convergence behavior requires real game outcomes from actual engine play; cannot be synthesized in unit tests without mocking the entire game lifecycle.

#### 2. ECO Coverage on Real Engine Games

**Test:** After ~50 arena games, query `SELECT opening_eco, COUNT(*) FROM games WHERE opening_eco IS NOT NULL GROUP BY opening_eco ORDER BY COUNT(*) DESC LIMIT 20`.
**Expected:** Multiple distinct ECO codes appear; known openings played by strong engines (e.g., Ruy Lopez, Sicilian) appear in expected sections (C/B respectively); at least 60% of games have non-NULL `opening_eco`.
**Why human:** The classifier handles 3663 known positions, but arena engines may play unusual lines (especially with opening book or Lc0's neural-net novelties) that land outside the dataset. Coverage percentage requires real game data.

#### 3. Threefold Repetition End-to-End

**Test:** Observe or engineer a threefold repetition game in the arena; verify `SELECT id, termination, processed_at, opening_eco FROM games WHERE termination='threefold_repetition' LIMIT 5` returns rows with `processed_at IS NOT NULL`.
**Expected:** `termination='threefold_repetition'` set by matchmaker (Phase 2); `processed_at` set by analyzer; `opening_eco` may be NULL (valid per D-10 — short repetition games may exit the opening book).
**Why human:** Threefold repetition is rare and game-dependent; requires real arena run.

#### 4. Analyzer Push Path Active at Startup

**Test:** `kubectl logs -n chess-services deploy/matchmaker | grep -i analyzer`
**Expected:** Line contains "Analyzer push enabled: http://analyzer.chess-services.svc.cluster.local:8000" at startup.
**Why human:** Requires deployed cluster; confirms `settings.analyzer_url` is non-empty and `AnalyzerClient` is instantiated.

#### 5. /ready Endpoint Under Load

**Test:** During active arena play: `curl http://analyzer.chess-services.svc.cluster.local:8000/ready`
**Expected:** `{"status":"ready","unprocessed_games":N,"rated_engines":5}` where N trends toward 0 as push + backfill process games.
**Why human:** Requires live traffic; the unprocessed_games count is the real measure of end-to-end pipeline health.

---

### Gaps Summary

None. All automated checks pass.

The four success criteria are each substantively implemented with real code (not stubs), wired end-to-end, and verified by passing test suites. The two deferred satisfaction paths (ANLYT-02 via Phase 3 schema, ANLYT-04 via Phase 2 adjudication) are correctly scoped per D-11 and D-12 and regression-locked by explicit tests. Decision compliance is clean: no elote, no Glicko-2, no rating history table, no ES ratings index, no cross-service Docker COPY, no forbidden scope creep.

The `human_needed` status reflects that five behavioral properties (rating convergence speed, real-game ECO coverage, threefold repetition flow, push path activation, /ready backlog clearance) require a live K8s cluster with running engines to validate — all five were pre-identified in the VALIDATION.md manual-only section and are expected at phase gate.

---

_Verified: 2026-04-05T07:45:00Z_
_Verifier: Claude (gsd-verifier)_
