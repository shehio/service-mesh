---
phase: 04-analytics-ratings
plan: 01
subsystem: infra
tags: [python, sqlalchemy, alembic, pytest-asyncio, docker, uv, pydantic, fastapi]

# Dependency graph
requires:
  - phase: 03-matchmaking-data-pipeline
    provides: games/moves tables, async SQLAlchemy ORM, Alembic chain (608bf961ceee), matchmaker FastAPI service shape
provides:
  - Standalone services/analyzer/ Python package scaffold (pyproject, Dockerfile, src/ init tree, tests/ init tree)
  - EngineRatingModel class and GameModel.processed_at column added to matchmaker's Base.metadata (canonical ORM owner)
  - Duplicated services/analyzer/src/db/models.py with drift-warning docstring (Blocker 1 fix)
  - Alembic 0004 migration chaining from 608bf961ceee — creates engine_ratings table, adds games.processed_at, builds partial index ix_games_processed_at_null
  - 7 Wave 0 test stub files (pytest.mark.skip) for Plans 04-02/03/04 to fill in
affects: [04-02, 04-03, 04-04, 05-api-dashboard]

# Tech tracking
tech-stack:
  added:
    - "analyzer-side pyproject with ruff + mypy + pytest-asyncio dev deps (standalone, no matchmaker path dep)"
    - "Alembic partial index pattern (postgresql_where) for backfill-queue-style columns"
  patterns:
    - "Deliberate schema duplication between microservices with drift-warning docstring (trade-off over cross-service imports)"
    - "Single-context Docker build mirroring matchmaker multi-stage + tini + UID 1001 template"
    - "Wave 0 pattern: scaffold + schema deltas + test stubs marked pytest.mark.skip so downstream plans target concrete filenames"

key-files:
  created:
    - services/analyzer/pyproject.toml
    - services/analyzer/Dockerfile
    - services/analyzer/.dockerignore
    - services/analyzer/src/__init__.py
    - services/analyzer/src/db/__init__.py
    - services/analyzer/src/db/models.py
    - services/analyzer/src/eco/__init__.py
    - services/analyzer/src/eco/data/__init__.py
    - services/analyzer/tests/__init__.py
    - services/analyzer/tests/conftest.py
    - services/analyzer/tests/unit/__init__.py
    - services/analyzer/tests/unit/test_elo.py
    - services/analyzer/tests/unit/test_eco_classifier.py
    - services/analyzer/tests/integration/__init__.py
    - services/analyzer/tests/integration/test_processor.py
    - services/matchmaker/alembic/versions/0004_engine_ratings_and_processed_at.py
    - services/matchmaker/tests/unit/__init__.py
    - services/matchmaker/tests/unit/test_analyzer_client.py
    - services/matchmaker/tests/integration/__init__.py
    - services/matchmaker/tests/integration/test_phase4_regressions.py
  modified:
    - services/matchmaker/src/db/models.py

key-decisions:
  - "Analyzer is a fully standalone Python package — no uv path dep on matchmaker, no cross-service Docker COPY, no sed toml-rewriting (Blocker 1 fix, revision 1)"
  - "ORM classes (Base, GameModel, MoveModel, EngineRatingModel) are deliberately duplicated into services/analyzer/src/db/models.py with a prominent drift-warning docstring; matchmaker remains canonical schema owner and Alembic chain owner"
  - "Matchmaker pyproject.toml already contained asyncio_mode=auto and pytest-asyncio (inherited from Phase 3); Task 3 Step A verified rather than edited (Blocker 2 verified clean)"
  - "Alembic 0004 includes a partial index (postgresql_where processed_at IS NULL) so the backfill query stays cheap once backlog clears"

patterns-established:
  - "Microservice scaffold template: standalone pyproject + single-context Dockerfile + ruff/mypy/pytest-asyncio dev deps + src/ + tests/unit|integration/"
  - "Wave 0 test stubs marked pytest.mark.skip with reason='Wave 0 stub — implemented in Plan XX-YY' so downstream plans flip the marker to fill bodies"
  - "Additive ORM extension pattern: new columns appended to end of mapped class, new models appended to end of module, no existing columns renamed/removed"
  - "Drift-warning docstring convention for deliberate code duplication across services"

requirements-completed: [ANLYT-01, ANLYT-03]

# Metrics
duration: 5min
completed: 2026-04-05
---

# Phase 04 Plan 01: Wave 0 Scaffold & Schema Deltas Summary

**Standalone analyzer service scaffold, EngineRatingModel + games.processed_at shared-ORM additions, Alembic 0004 migration with partial backfill index, and 7 Wave 0 pytest-skip test stubs ready for Plans 04-02/03/04.**

## Performance

- **Duration:** 4 min 55 s
- **Started:** 2026-04-05T06:45:29Z
- **Completed:** 2026-04-05T06:50:24Z
- **Tasks:** 3 (all autonomous)
- **Files created:** 20
- **Files modified:** 1 (services/matchmaker/src/db/models.py)

## Accomplishments

- **Standalone analyzer package** — services/analyzer/ now exists with a pyproject.toml that has NO matchmaker path dependency, a single-context multi-stage Dockerfile (tini + UID 1001 + uv, straight copy of matchmaker pattern minus the alembic COPY), .dockerignore, and empty init trees under src/ and tests/.
- **Schema deltas in shared ORM** — services/matchmaker/src/db/models.py now defines EngineRatingModel (7 columns per D-07) and GameModel.processed_at (nullable TIMESTAMPTZ per D-04). matchmaker's Base.metadata sees both — verified by running `from src.db.models import Base; 'engine_ratings' in Base.metadata.tables` inside matchmaker's venv (returns True).
- **Analyzer owns a duplicated ORM copy** — services/analyzer/src/db/models.py is a verbatim copy of matchmaker's Base/GameModel/MoveModel/EngineRatingModel with a ~30-line drift-warning docstring explaining why duplication was chosen over a path dep (import-path ambiguity at runtime, Dockerfile sed fragility). Schema authority lives in matchmaker.
- **Alembic 0004 migration** — services/matchmaker/alembic/versions/0004_engine_ratings_and_processed_at.py chains from the Phase 3 initial 608bf961ceee, creates engine_ratings table with server_default zeros, adds games.processed_at column, and builds a partial index (postgresql_where processed_at IS NULL) over completed_at for the Plan 04-04 backfill query. Downgrade is symmetric.
- **Wave 0 test stubs** — 7 pytest files created, all marked `pytestmark = pytest.mark.skip(reason="Wave 0 stub — implemented in Plan 04-XX")`: test_elo.py (7 cases, ANLYT-01), test_eco_classifier.py (6 cases, ANLYT-03), test_processor.py (6 cases, end-to-end), test_analyzer_client.py (4 cases, matchmaker wiring), test_phase4_regressions.py (3 cases, ANLYT-02/04 Phase 3 regression guard), plus conftest.py with SimpleNamespace duck-typed sample_game + mock_session fixtures.
- **Matchmaker pytest config verified** — pytest-asyncio>=0.26.0 and [tool.pytest.ini_options] asyncio_mode="auto" confirmed present from Phase 3 (no edit needed, Blocker 2 clean).
- **Zero regressions** — full matchmaker test suite `uv run pytest tests/ -x -q` still reports 36 passed, 7 skipped (the new stubs) after the GameModel mutation.

## Task Commits

Each task committed atomically:

1. **Task 1: Scaffold services/analyzer package with standalone pyproject.toml, Dockerfile, and empty source/test tree** — `8c27856` (feat)
2. **Task 2: Extend matchmaker ORM + duplicate models into services/analyzer/src/db/models.py** — `6091fe2` (feat)
3. **Task 3: Create Alembic migration, verify matchmaker pytest-asyncio config, create Wave 0 test stubs** — `c9f79b8` (feat)

**Plan metadata commit:** pending (will include this SUMMARY.md, STATE.md, ROADMAP.md, REQUIREMENTS.md)

## Files Created/Modified

### Created (20)

**Analyzer scaffold (Task 1):**
- `services/analyzer/pyproject.toml` — Standalone project metadata, deps (fastapi, uvicorn, python-chess, sqlalchemy[asyncio], asyncpg, pydantic-settings, httpx), dev deps (pytest, pytest-asyncio, ruff, mypy), `asyncio_mode = "auto"`. NO `[tool.uv.sources]`, NO `matchmaker`, NO `alembic`, NO `elasticsearch`.
- `services/analyzer/Dockerfile` — Multi-stage (builder with uv → runtime with tini + UID 1001). Mirrors matchmaker Dockerfile minus `COPY alembic/` and `COPY alembic.ini`. Single build context.
- `services/analyzer/.dockerignore` — Excludes __pycache__, .venv, egg-info, pytest cache, tests/.
- `services/analyzer/src/__init__.py`, `src/db/__init__.py`, `src/eco/__init__.py`, `src/eco/data/__init__.py` — Package init files. `eco/data/__init__.py` is load-bearing per RESEARCH.md Pitfall 7 (importlib.resources needs it next to the TSVs Plan 04-03 will ship).
- `services/analyzer/tests/__init__.py`, `tests/unit/__init__.py`, `tests/integration/__init__.py` — Test package init files.

**Analyzer ORM duplicate (Task 2):**
- `services/analyzer/src/db/models.py` — Verbatim copy of Base, GameModel (with processed_at), MoveModel, EngineRatingModel from matchmaker + 30-line drift-warning docstring. Analyzer imports these at `from src.db.models import ...`.

**Tests and migration (Task 3):**
- `services/matchmaker/alembic/versions/0004_engine_ratings_and_processed_at.py` — Alembic migration, revision="0004_engine_ratings_and_processed_at", down_revision="608bf961ceee".
- `services/analyzer/tests/conftest.py` — sample_game_id, sample_game (SimpleNamespace), mock_session (AsyncMock/MagicMock mix) fixtures.
- `services/analyzer/tests/unit/test_elo.py` — 7 skipped stub tests for ANLYT-01 (Plan 04-02 targets).
- `services/analyzer/tests/unit/test_eco_classifier.py` — 6 skipped stub tests for ANLYT-03 (Plan 04-03 targets).
- `services/analyzer/tests/integration/test_processor.py` — 6 skipped stub tests for end-to-end (Plan 04-04 targets).
- `services/matchmaker/tests/unit/__init__.py`, `tests/integration/__init__.py` — New test subpackages.
- `services/matchmaker/tests/unit/test_analyzer_client.py` — 4 skipped stub tests (Plan 04-04 targets).
- `services/matchmaker/tests/integration/test_phase4_regressions.py` — 3 skipped stub tests guarding Phase 3 behaviors (ANLYT-02/04, Plan 04-04 targets).

### Modified (1)

- `services/matchmaker/src/db/models.py` — Additive edit only. Added EngineRatingModel class at bottom (7 columns per D-07) and `processed_at: Mapped[datetime | None]` column on GameModel between `completed_at` and the `moves` relationship. No existing columns touched.

## Decisions Made

- **Analyzer is standalone, ORM is duplicated (revision 1 over revision 0).** Revision 0 of this plan used a uv path dep (`matchmaker = { path = "../matchmaker" }`) plus a Dockerfile `COPY ../matchmaker` + `sed -i` to rewrite the toml. The checker flagged two fatal flaws: (1) uv path deps install matchmaker as `matchmaker` in site-packages, not `src`, so `from src.db.models import ...` in analyzer code would fail at container runtime; (2) cross-service Docker COPY breaks single-context builds used by skaffold. The revision 1 fix — duplicate ~80 lines of ORM with a drift-warning docstring — is the smallest change that keeps the Docker build single-context AND the import path identical across local `uv run pytest` and in-container runtime.
- **Matchmaker owns the schema and the Alembic chain (D-07).** Analyzer never runs `alembic upgrade`. When Phase 4 Plan 04-04 wires the analyzer service up, matchmaker remains the only service that mutates schema state. Analyzer's copy is a read mirror.
- **Partial index on processed_at.** Rather than a full index over `games.processed_at`, the migration ships a partial index `WHERE processed_at IS NULL`. Once the analyzer catches up on a game, the row leaves the index, so the index stays tiny regardless of total game count. Backfill query `SELECT id FROM games WHERE processed_at IS NULL ORDER BY completed_at ASC` uses it efficiently.
- **Matchmaker pyproject.toml already had the asyncio config.** Phase 3 established `pytest-asyncio>=0.26.0` + `[tool.pytest.ini_options] asyncio_mode = "auto"`. Task 3 Step A grep'd for both and confirmed — no edits required to matchmaker pyproject.
- **Stubs use `pytestmark = pytest.mark.skip(reason=...)`** at module level rather than individual `@pytest.mark.skip` decorators. This means Plans 04-02/03/04 flip one line per file (remove the module-level marker) rather than decorating each test. Collect-only confirms pytest sees all 7 stub tests across matchmaker (`7 tests collected in 0.00s`).

## Deviations from Plan

None - plan executed exactly as written.

Every file and acceptance-criterion in 04-01-PLAN.md was produced verbatim. No Rule 1 (bug), Rule 2 (critical gap), Rule 3 (blocking), or Rule 4 (architectural) deviations. The matchmaker pyproject.toml verification (Step A of Task 3) completed as the "do nothing — Phase 3 already set this up" branch: both required strings were present, so no edit was necessary.

## Issues Encountered

- **`python` not on PATH during the verification step.** The macOS host has `python3` at `/opt/homebrew/bin/python3` but no `python` symlink. Resolved by calling the matchmaker venv directly (`services/matchmaker/.venv/bin/python ...`) for all ad-hoc import checks and `ast.parse` sanity runs. This is a host-environment quirk, not a project issue — CI/container contexts always have an explicit interpreter path. No code changes required.

## Self-Check: PASSED

Verified after SUMMARY creation:

- ✅ All 20 created files exist on disk (spot-checked with `ls`).
- ✅ `services/matchmaker/src/db/models.py` was modified (`git diff --stat 8c27856^..c9f79b8` shows the +21/-0 delta).
- ✅ Commit `8c27856` present in `git log` (Task 1).
- ✅ Commit `6091fe2` present in `git log` (Task 2).
- ✅ Commit `c9f79b8` present in `git log` (Task 3).
- ✅ All 9 plan-level verification block checks passed (V1 through V9 above).
- ✅ All forbidden strings absent from generated files: `[tool.uv.sources]`, `COPY ../matchmaker`, `sed -i`, `/deps/matchmaker`, `matchmaker_models`.
- ✅ Matchmaker full test suite regresses clean: 36 passed, 7 skipped (the new Wave 0 stubs).
- ✅ Matchmaker Base.metadata sees both `engine_ratings` table and `games.processed_at` column.
- ✅ Analyzer `src/` contains zero `.py` files beyond `__init__.py` and the duplicated `db/models.py`.

## Next Phase Readiness

Wave 1 unblocked. Specifically:

- **Plan 04-02 (Elo math TDD)** can drop real assertions into `services/analyzer/tests/unit/test_elo.py` (flip the skip marker + fill each `pass`), create `services/analyzer/src/elo.py`, and run `uv run pytest tests/unit/test_elo.py -x -q`. The import path `from src.elo import ...` will resolve identically local and in-container.
- **Plan 04-03 (ECO classifier)** can ship the ECO TSV data files under `services/analyzer/src/eco/data/` (the `__init__.py` there already exists for importlib.resources), create `src/eco/classifier.py`, and fill `tests/unit/test_eco_classifier.py`.
- **Plan 04-04 (processor + matchmaker wiring + Helm + skaffold)** can import `EngineRatingModel`, `GameModel`, and `processed_at` from analyzer's own `src.db.models`, write `processor.py`, create the AnalyzerClient in matchmaker, build the Helm chart, and register the analyzer build in skaffold. The Alembic 0004 migration is already in place, so `alembic upgrade head` in the PG pod will pick it up.
- **Nothing is blocked.** No user action required. No auth gates hit. No architectural questions pending.

Drift risk acknowledged: if any future Phase 4+ plan changes the matchmaker schema touching Base/GameModel/MoveModel/EngineRatingModel, `services/analyzer/src/db/models.py` MUST be updated in the same commit — enforced by the docstring warning.

---
*Phase: 04-analytics-ratings*
*Plan: 01*
*Completed: 2026-04-05*
