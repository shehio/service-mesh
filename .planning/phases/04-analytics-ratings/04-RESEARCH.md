# Phase 4: Analytics & Ratings - Research

**Researched:** 2026-04-04
**Domain:** Derived analytics (Elo rating + ECO classification) as a dedicated FastAPI service reading from Phase 3's PostgreSQL schema
**Confidence:** HIGH (stack + algorithms verified against project code and PyPI)

## Summary

Phase 4 adds a new `services/analyzer/` FastAPI service that computes two derived data products from completed games: (1) Elo ratings per engine using standard Elo (K=32, init=1500) stored in a new `engine_ratings` table, and (2) ECO opening codes written back to the existing `games.opening_eco` column. The service is triggered both by HTTP push from the matchmaker's `persistence.persist_game()` and by a periodic backfill loop that sweeps `games WHERE processed_at IS NULL`. No engine communication, no game orchestration — pure derived data. All schema deltas (one new table, one new column) ship as a single Alembic migration added to matchmaker's existing versions directory, because analyzer and matchmaker share one database and one `Base.metadata`.

The two non-trivial research questions have clean answers validated against real data. (1) ECO classification: python-chess 1.11.2 does **not** ship an ECO module (verified by inspecting `/opt/homebrew/lib/python3.13/site-packages/chess/`), but Lichess publishes a CC0 TSV dataset of 3,663 named openings (~40KB total across 5 files) that maps perfectly onto python-chess's existing `chess.polyglot.zobrist_hash()` function. The classification algorithm is: pre-build a `{zobrist_hash -> eco_code}` dict at service startup (measured at 657ms for all 3,663 entries), then walk the game's moves forward and track the last position whose Zobrist hash hits the dict. This handles transpositions correctly and returns the most-specific opening (validated end-to-end: a 20-ply Ruy Lopez game resolves to "C95 Breyer Defense Zaitsev Hybrid"). (2) Elo: the `elote` library is listed in CLAUDE.md but adds ~800 lines of machinery we don't need — inline ~15 lines of plain Elo math using the exact same formula elote uses internally (verified against elote's `competitors/elo.py` source at commit `master`). Inline wins on simplicity and testability; elote only matters if we later want Glicko-2, which is explicitly out of scope (CLAUDE.md §"Out of Scope": "Glicko-2 ratings — designed for humans with variable strength").

**Primary recommendation:** Build `services/analyzer/` as a near-clone of the matchmaker service structure, add a single Alembic migration to `services/matchmaker/alembic/versions/` that creates `engine_ratings` + adds `games.processed_at`, bundle the Lichess ECO TSVs in the analyzer image as a data file, and inline the Elo math. Wire `/ingest` as a fire-and-forget webhook from `persist_game()` and spawn a backfill asyncio task in the analyzer's FastAPI lifespan.

## User Constraints (from CONTEXT.md)

### Locked Decisions

**Service Architecture**
- **D-01:** Analytics runs as a NEW dedicated service (`services/analyzer/`), not embedded in matchmaker. Own FastAPI app, own Helm chart, own namespace slot in `chess-services`. Isolation protects matchmaker hot path.
- **D-02:** The analyzer does NOT call engines or participate in game orchestration. Strictly a derived-data service: reads completed games from PostgreSQL, computes Elo + ECO, writes results back to PostgreSQL.

**Compute Trigger**
- **D-03:** Hybrid trigger: HTTP push from matchmaker (fire-and-forget to `/ingest`) AND periodic backfill poll (every 60s) for anything the push missed.
- **D-04:** "Unprocessed" tracked via new `processed_at TIMESTAMPTZ NULL` column on `games`. When analyzer finishes, sets `processed_at = now()`.
- **D-05:** Matchmaker does NOT retry push on failure. Backfill handles retries. Push failure is WARN-logged only.

**Elo Rating System**
- **D-06:** Standard Elo, K=32, initial rating 1500 (explicit dev-experience choice — fast convergence).
- **D-07:** Ratings stored in new `engine_ratings` table: `name VARCHAR(100) PK, rating INTEGER, games_played INTEGER, wins INTEGER, draws INTEGER, losses INTEGER, updated_at TIMESTAMPTZ`. One row per engine. No history table.
- **D-08:** Rating update per-game: compute expected scores from current ratings, apply `new = old + K * (actual - expected)`. Both engines updated atomically in a single transaction with `processed_at` set.

**ECO Opening Classification**
- **D-09:** Fills the existing `games.opening_eco` column (VARCHAR(10) NULLABLE, already present from Phase 3).
- **D-10:** Computed from `games.pgn`. NULL if unmatched is valid.

**Metrics Scope (Minimal)**
- **D-11:** ANLYT-02 (per-move eval graph) satisfied by raw query access to `moves.eval_cp`. Phase 4 does NOT compute derived per-move metrics.
- **D-12:** ANLYT-04 "during" satisfied by Phase 2's `AdjudicationEngine`. "After" satisfied by raw queries on `termination = 'threefold_repetition'`. No new columns, no new tables.
- **D-13:** Schema additions ONLY: `engine_ratings` table + `games.processed_at` column.

### Claude's Discretion
- ECO reference source (python-chess `eco_db` vs bundled TSV vs external library) — **resolved in this research**
- ECO matching algorithm (longest-prefix, first-move, position key) — **resolved in this research**
- Analyzer FastAPI endpoint names/shapes (`/ingest`, `/health`, `/status`) — follow matchmaker convention
- Backfill poll interval (default 60s, env-var tunable)
- Analyzer PG connection pattern (own pool, reuse matchmaker config pattern)
- Whether analyzer needs an ES sync worker in Phase 4 or defers to Phase 5
- Analyzer Helm chart layout (reuses `chess-common` library chart)
- Dockerfile structure (copy matchmaker's multi-stage + tini + UID 1001)
- Handling games that existed before the `processed_at` column (backfill picks them up)
- Logging format and levels
- Test strategy (duck-typed fixtures with `SimpleNamespace`, matching matchmaker pattern)

### Deferred Ideas (OUT OF SCOPE)
- **Rating history / Elo charts** (ANLYT-05) — future phase; separate `engine_rating_history` table can be added without touching `engine_ratings`
- **Blunder/brilliancy detection** (ANLYT-06) — requires post-game reference-engine analysis
- **SPRT / A/B testing** (ANLYT-07) — not Phase 4 scope
- **Derived per-move metrics** (avg_eval, max_swing, decisive_move) — Phase 5 computes at query time
- **Post-game position-level repetition scan** — only termination-based queries supported
- **Dynamic K-factor** — fixed K=32 forever until noise becomes a problem
- **ES index for engine_ratings** — possibly deferred to Phase 5; research recommendation below

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| **ANLYT-01** | Elo rating system calculating engine strength from game results, updated after each game | Inline Elo math + `engine_ratings` table (§Elo Implementation). Verification: query `engine_ratings` rows, check `games_played` matches row count in `games` |
| **ANLYT-02** | Per-move evaluation graph showing centipawn eval curve over move number for each game | Already satisfied by `moves.eval_cp` from Phase 3 (D-11). **Analyzer does nothing for ANLYT-02.** Verification: raw SQL: `SELECT move_number, eval_cp FROM moves WHERE game_id = ? ORDER BY id` |
| **ANLYT-03** | Opening statistics per engine — win/draw/loss rates classified by ECO code (A00-E99) | ECO classification via Lichess TSV + Zobrist hash (§ECO Implementation). Analyzer fills `games.opening_eco`. Phase 5 aggregates in SQL. Verification: `SELECT opening_eco, COUNT(*) FROM games GROUP BY opening_eco` |
| **ANLYT-04** | Threefold repetition detection and reporting during and after games | "During" already satisfied by Phase 2 (`AdjudicationEngine` marks `termination='threefold_repetition'`). "After" satisfied by raw queries (D-12). **Analyzer does nothing for ANLYT-04.** Verification: `SELECT COUNT(*) FROM games WHERE termination = 'threefold_repetition'` |

**Critical observation:** Only ANLYT-01 and ANLYT-03 require analyzer code changes. ANLYT-02 and ANLYT-04 are satisfied by the existing schema and require zero new functionality — the planner must not invent tasks for them.

## Project Constraints (from CLAUDE.md)

| Constraint | Source | Impact on Phase 4 |
|---|---|---|
| Python 3.13 in `python:3.13-slim-bookworm` base image | §Python Runtime | Analyzer Dockerfile uses same base as matchmaker |
| FastAPI 0.135.x + Pydantic 2.12.x + Uvicorn 0.34.x | §Python Runtime | Mirror matchmaker `pyproject.toml` |
| `uv` package manager in Dockerfiles | §Python Runtime | Use `uv pip install --system` in builder stage |
| SQLAlchemy 2.0.48 async + asyncpg 0.31.0 | §Database Layer | Analyzer reuses matchmaker `db/engine.py` verbatim |
| Alembic 1.18.4 for migrations | §Database Layer | Single alembic directory — analyzer migration goes in matchmaker's versions/ |
| python-chess 1.11.2 for UCI + PGN + Zobrist | §Chess Domain | Used for PGN parsing and position hashing in ECO classifier |
| elote 1.1.x listed "if you want Glicko-2" (MEDIUM confidence) | §Chess Domain | **Research recommends NOT pulling elote** — see §Elo Implementation |
| ES 8.x (not 9.x), `elasticsearch[async]>=8.17,<9` | §Search Layer | If ES index for ratings is added, use same constraint |
| Istio ambient mode (no sidecars) | §Service Mesh | No per-pod Istio changes needed; analyzer joins mesh by labeling the namespace |
| k3d + Helm 4 + chess-common library chart | §Container Orchestration | Analyzer Helm chart imports `chess-common` v0.2.0 |
| Ruff + mypy + pytest 9.x + pytest-asyncio | §Dev Tools | Tests follow duck-typed `SimpleNamespace` pattern from Phase 3 |
| **Out of Scope: Glicko-2** (explicitly listed) | REQUIREMENTS.md | Reinforces: do NOT pull elote for Glicko optionality — it violates the Out-of-Scope list |
| **Out of Scope: User authentication** | REQUIREMENTS.md | `/ingest` endpoint is open within the mesh; rely on Istio mTLS + AuthorizationPolicy |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python | 3.13 | Runtime | Already project standard (CLAUDE.md + matchmaker pyproject) |
| FastAPI | >=0.135.0,<1.0 | HTTP framework for `/ingest`, `/health`, `/status` | Matches matchmaker version pin exactly — analyzer must not drift |
| Uvicorn[standard] | >=0.34.0 | ASGI server | Same CMD as matchmaker Dockerfile |
| SQLAlchemy[asyncio] | >=2.0.40,<2.1 | ORM for read/write to PG | Exact pin match with matchmaker — both services share `Base.metadata` |
| asyncpg | >=0.31.0 | Async PG driver | Exact pin match with matchmaker |
| Alembic | >=1.18.0 | Migrations | Shared with matchmaker (no analyzer alembic directory) |
| pydantic-settings | >=2.0.0 | Env-driven config | Same `BaseSettings` pattern as matchmaker `config.py` |
| python-chess | >=1.11.0,<2.0 | PGN parsing + Zobrist hashing for ECO lookup | Only chess dep — stdlib csv reads the TSVs |
| httpx | >=0.28.0 | (matchmaker side only — for pushing to /ingest) | Already a matchmaker dep. Analyzer itself does NOT need httpx. |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | >=9.0 | Testing | dev extra — mirror matchmaker |
| pytest-asyncio | >=0.26.0 | Async test fixtures | dev extra — `asyncio_mode = "auto"` |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| **Inline Elo math (~15 lines)** | `elote 1.1.0` | elote adds a large competitor-class hierarchy (BaseCompetitor, export_state, InvalidParameterException, logging, transformed_rating property) that we don't need for fixed K=32. Inline is testable in isolation without mocking a class hierarchy, and the formula is literally lifted from elote's own `competitors/elo.py`. elote becomes worthwhile only if Glicko-2 arrives — but REQUIREMENTS.md §"Out of Scope" bans Glicko-2. **Recommend inline.** |
| **Lichess `chess-openings` TSV** | `openix` 2.0.4 (PyPI, MIT, depends on python-chess) | openix wraps the same Lichess data (or equivalent) in a `ChessOpeningsLibrary` class with `find_openings_after_moves()` and `find_by_eco()`. Pros: one `pip install`, no vendored data. Cons: adds a third-party dep, release cadence unknown (latest 2.0.4 March 2026), opaque about Zobrist indexing performance, and hides the lookup under an API we'd need to shim into our service anyway. **Recommend bundled TSVs.** The data is 40KB, CC0, and the lookup is 15 lines of Python. |
| **Longest-PGN-prefix string match** | Zobrist hash lookup | String matching fails on transpositions (1.e4 c5 2.Nf3 e6 transposes into many Sicilians). Zobrist hashes the position after the move, so transpositions collapse to the same hash. **Recommend Zobrist** — verified working end-to-end. |
| **Separate `services/analyzer/alembic/` directory** | Add migration to `services/matchmaker/alembic/versions/` | Two Alembic chains on one database is a footgun: `alembic_version` table has one row, two services fighting over it. Single chain matches the actual topology (one DB, one `Base.metadata`). **Recommend shared chain.** |
| **Separate `db/models.py` in analyzer** | Import `from matchmaker.db.models import Base, GameModel, MoveModel` via relative path, OR duplicate + extend | No shared chess-common Python package exists (confirmed — `deploy/helm/chess-common/` is the Helm library chart only). **Recommend duplicate** `GameModel` and `MoveModel` in `services/analyzer/src/db/models.py` using the same `Base` class identity via Alembic. The services do not import from each other at Python-package level. Add new `EngineRatingModel` + `processed_at: Mapped[datetime \| None]` to analyzer's copy. This is slightly duplicative but matches the established "each service is self-contained" pattern. |
| **ES index for `engine_ratings` in Phase 4** | Defer to Phase 5 | Phase 5 will query ratings. SQL `SELECT * FROM engine_ratings ORDER BY rating DESC LIMIT 20` is <1ms for ~10 rows. No reason to mirror to ES. **Recommend defer.** |

**Installation (analyzer `pyproject.toml`):**
```toml
[project]
name = "analyzer"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = [
    "fastapi>=0.135.0,<1.0",
    "uvicorn[standard]>=0.34.0",
    "python-chess>=1.11.0,<2.0",
    "sqlalchemy[asyncio]>=2.0.40,<2.1",
    "asyncpg>=0.31.0",
    "alembic>=1.18.0",
    "pydantic-settings>=2.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=9.0",
    "pytest-asyncio>=0.26.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

**Version verification (verified against PyPI on 2026-04-04):**
- `fastapi`: 0.135.3 (matches CLAUDE.md §Python Runtime)
- `sqlalchemy`: 2.0.49 (matches CLAUDE.md §Database Layer)
- `openix`: 2.0.4 (released 2026-03-01, MIT, depends on python-chess) — NOT recommended, see Alternatives
- `elote`: 1.1.0 (released 2025-04-03) — NOT recommended, see Alternatives
- `httpx`: 0.28.1 — only needed on matchmaker side for push

## Architecture Patterns

### Recommended Project Structure

```
services/analyzer/
├── pyproject.toml              # mirror matchmaker deps + python-chess
├── Dockerfile                  # copy matchmaker Dockerfile verbatim, swap src path
├── src/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app + lifespan + backfill task
│   ├── config.py               # Pydantic BaseSettings (mirror matchmaker pattern)
│   ├── db/
│   │   ├── __init__.py
│   │   ├── engine.py           # verbatim copy of matchmaker/src/db/engine.py
│   │   └── models.py           # GameModel + MoveModel + EngineRatingModel + processed_at
│   ├── elo.py                  # ~40 lines: compute_elo_update(), apply_game_result()
│   ├── eco/
│   │   ├── __init__.py
│   │   ├── classifier.py       # ECOClassifier: loads TSVs, builds zobrist dict, classify(pgn)
│   │   └── data/               # bundled in image
│   │       ├── a.tsv           # Lichess CC0 data
│   │       ├── b.tsv
│   │       ├── c.tsv
│   │       ├── d.tsv
│   │       └── e.tsv
│   ├── processor.py            # process_game(game_id): the unit of analyzer work
│   └── backfill.py             # periodic loop: SELECT unprocessed -> process_game()
└── tests/
    ├── conftest.py             # shared fixtures (duck-typed game state)
    ├── test_elo.py             # unit tests for Elo math
    ├── test_eco_classifier.py  # unit tests for ECO lookup (small fixture TSV)
    ├── test_processor.py       # tests process_game() with mocked session + real Elo + real ECO
    └── test_backfill.py        # tests backfill loop termination + picks up NULL rows
```

### Pattern 1: FastAPI Lifespan-Wired Service (matches Phase 3 matchmaker)
**What:** All long-lived resources (DB engine, session factory, ECO classifier, backfill task) are constructed inside `asynccontextmanager lifespan()`, stashed on `app.state` for endpoints, and cleaned up on shutdown.

**When to use:** Every Python service in this repo. Non-negotiable.

**Example (analyzer `main.py` skeleton):**
```python
# Source: mirrors services/matchmaker/src/main.py lifespan pattern
from contextlib import asynccontextmanager
import asyncio, logging
from fastapi import FastAPI
from .config import Settings
from .db import create_db_engine, create_session_factory
from .eco.classifier import ECOClassifier
from .backfill import backfill_loop
from .processor import process_game

logger = logging.getLogger("analyzer")

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    db_engine = create_db_engine(settings.async_database_url)
    session_factory = create_session_factory(db_engine)
    classifier = ECOClassifier.from_bundled_data()  # builds zobrist dict (~700ms)

    app.state.session_factory = session_factory
    app.state.classifier = classifier
    app.state.settings = settings

    backfill_task = asyncio.create_task(
        backfill_loop(session_factory, classifier, settings)
    )

    yield

    backfill_task.cancel()
    try:
        await backfill_task
    except asyncio.CancelledError:
        pass
    await db_engine.dispose()
    logger.info("Analyzer shutdown complete")

app = FastAPI(title="Chess Engine Arena - Analyzer", lifespan=lifespan)

@app.get("/health")
async def health():
    return {"status": "ok", "service": "analyzer"}

@app.post("/ingest")
async def ingest(payload: dict):
    """Fire-and-forget ingest hook called by matchmaker after persist_game."""
    game_id = payload.get("game_id")
    if not game_id:
        return {"status": "skipped", "reason": "no game_id"}
    # Kick off processing without blocking the matchmaker
    asyncio.create_task(
        _safe_process(game_id, app.state.session_factory, app.state.classifier)
    )
    return {"status": "accepted", "game_id": game_id}

async def _safe_process(game_id, session_factory, classifier):
    try:
        async with session_factory() as session:
            await process_game(session, game_id, classifier)
    except Exception:
        logger.exception("Failed to process game %s via /ingest (backfill will retry)", game_id)

@app.get("/status")
async def status():
    async with app.state.session_factory() as session:
        from sqlalchemy import select, func
        from .db.models import GameModel, EngineRatingModel
        unprocessed = await session.scalar(
            select(func.count()).select_from(GameModel).where(GameModel.processed_at.is_(None))
        )
        total_games = await session.scalar(select(func.count()).select_from(GameModel))
        total_engines = await session.scalar(select(func.count()).select_from(EngineRatingModel))
    return {
        "status": "running",
        "unprocessed_games": unprocessed,
        "total_games": total_games,
        "rated_engines": total_engines,
    }
```

### Pattern 2: Inline Elo Math (~40 lines)
**What:** Plain functions over dataclasses/ORM models. No classes inheriting from BaseCompetitor. The formula is trivial and directly lifted from elote's own source.

**Example (`src/elo.py`):**
```python
# Source: formula identical to elote.competitors.elo.EloCompetitor.beat/tied
# (verified from https://github.com/wdm0006/elote/blob/master/elote/competitors/elo.py)
from __future__ import annotations
from dataclasses import dataclass

K_FACTOR = 32
INITIAL_RATING = 1500
BASE_DIVISOR = 400  # "transformed rating = 10^(rating/400)" — standard Elo scale

@dataclass
class EloUpdate:
    """Result of a single pairwise Elo update."""
    white_new: int
    black_new: int
    white_delta: int
    black_delta: int

def expected_score(rating_a: float, rating_b: float) -> float:
    """Expected score of A vs B. Returns a value in [0, 1]."""
    ra = 10 ** (rating_a / BASE_DIVISOR)
    rb = 10 ** (rating_b / BASE_DIVISOR)
    return ra / (ra + rb)

def compute_update(
    white_rating: int,
    black_rating: int,
    result: str,  # "1-0", "0-1", "1/2-1/2"
    k: float = K_FACTOR,
) -> EloUpdate:
    """Compute new ratings for a single game.

    result encoding follows games.result in the PG schema (Phase 3 D-05):
      "1-0"     -> white wins, score = (1.0, 0.0)
      "0-1"     -> black wins, score = (0.0, 1.0)
      "1/2-1/2" -> draw,       score = (0.5, 0.5)
    """
    if result == "1-0":
        white_actual, black_actual = 1.0, 0.0
    elif result == "0-1":
        white_actual, black_actual = 0.0, 1.0
    elif result == "1/2-1/2":
        white_actual, black_actual = 0.5, 0.5
    else:
        raise ValueError(f"Unknown result {result!r}")

    white_expected = expected_score(white_rating, black_rating)
    black_expected = 1.0 - white_expected  # zero-sum

    white_new_f = white_rating + k * (white_actual - white_expected)
    black_new_f = black_rating + k * (black_actual - black_expected)

    # Round to int (engine_ratings.rating is INTEGER per D-07)
    white_new = round(white_new_f)
    black_new = round(black_new_f)
    return EloUpdate(
        white_new=white_new,
        black_new=black_new,
        white_delta=white_new - white_rating,
        black_delta=black_new - black_rating,
    )
```

**Anti-pattern:** Do not use floats in the database. D-07 specifies `rating INTEGER`; round at the end of `compute_update`.

### Pattern 3: ECO Classification via Pre-Built Zobrist Dict
**What:** At service startup, read the 5 TSV files from bundled package data, replay each opening's PGN with python-chess, compute the Zobrist hash of the resulting position, store `{zobrist_hash: (eco, name)}` in a dict. At classification time, walk the game's moves forward and remember the last position whose hash hits the dict.

**Why "last match wins":** Chess openings are hierarchical — "C60 Ruy Lopez" at move 3 refines to "C65 Ruy Lopez: Berlin Defense" at move 3+x. By walking forward and keeping the last match, we automatically get the most specific classification. Transpositions collapse to the same hash (validated: 1.e4 e5 2.Nf3 Nc6 3.Bb5 → C60 via Zobrist regardless of move order).

**Startup cost (measured on dev machine):** ~657ms for 3,663 entries. This runs once in lifespan, before `yield`. Acceptable — startup probe has 10s initial delay + 30 failures × 3s = 100s budget.

**Example (`src/eco/classifier.py`):**
```python
# Source: algorithm validated end-to-end on 2026-04-04 using real Lichess data
# (a.tsv, b.tsv, c.tsv, d.tsv, e.tsv from github.com/lichess-org/chess-openings)
from __future__ import annotations
import csv
import io
import logging
from importlib.resources import files
from typing import Optional

import chess
import chess.pgn
import chess.polyglot

logger = logging.getLogger(__name__)


class ECOClassifier:
    """Classifies games into ECO codes by walking moves and looking up Zobrist hashes.

    Data source: github.com/lichess-org/chess-openings (CC0 Public Domain, ~3663 entries).
    """

    def __init__(self, lookup: dict[int, str]):
        self._lookup = lookup  # zobrist_hash -> eco code

    @classmethod
    def from_bundled_data(cls) -> "ECOClassifier":
        """Load ECO data from package resources (src/eco/data/*.tsv)."""
        lookup: dict[int, str] = {}
        data_pkg = files(__package__).joinpath("data")
        for letter in ("a", "b", "c", "d", "e"):
            tsv_text = data_pkg.joinpath(f"{letter}.tsv").read_text(encoding="utf-8")
            reader = csv.DictReader(io.StringIO(tsv_text), delimiter="\t")
            for row in reader:
                try:
                    game = chess.pgn.read_game(io.StringIO(row["pgn"]))
                    board = game.board()
                    for move in game.mainline_moves():
                        board.push(move)
                    h = chess.polyglot.zobrist_hash(board)
                    # On collision, prefer the first entry (alphabetical + CC0 source quality)
                    lookup.setdefault(h, row["eco"])
                except Exception as exc:
                    logger.warning("Skipped ECO entry %s: %s", row.get("eco"), exc)
        logger.info("ECO classifier loaded %d positions", len(lookup))
        return cls(lookup)

    def classify(self, pgn_text: str) -> Optional[str]:
        """Return the ECO code of the longest matched opening prefix, or None.

        Per D-10: None is valid when the opening is not in the reference data.
        """
        try:
            game = chess.pgn.read_game(io.StringIO(pgn_text))
        except Exception as exc:
            logger.warning("Failed to parse PGN for ECO classification: %s", exc)
            return None
        if game is None:
            return None

        board = game.board()
        last_match: Optional[str] = None
        for move in game.mainline_moves():
            board.push(move)
            h = chess.polyglot.zobrist_hash(board)
            if h in self._lookup:
                last_match = self._lookup[h]
        return last_match
```

### Pattern 4: Matchmaker Push Hook (fire-and-forget)
**What:** After `await session.commit()` in `persist_game()`, fire an HTTP POST to the analyzer's `/ingest` endpoint with `{"game_id": str(game_id)}`. Wrap in try/except. Do NOT await — use `asyncio.create_task()` or a short-timeout `await` inside the try block. Matches D-03 + D-05.

**Where to add:** `services/matchmaker/src/persistence.py`, right after the existing `await es_worker.enqueue(...)` call.

**Example (delta to `persistence.py`):**
```python
# Add to persistence.py signature:
async def persist_game(
    session: AsyncSession,
    game_state,
    es_worker: ESSyncWorker | None = None,
    analyzer_client: "AnalyzerClient | None" = None,  # NEW
) -> uuid.UUID:
    # ... existing code through session.commit() and es_worker.enqueue() ...

    # Notify analyzer (fire-and-forget, per D-03 / D-05)
    if analyzer_client is not None:
        try:
            await analyzer_client.notify(str(game_id))
        except Exception as exc:
            logger.warning("Failed to notify analyzer for game %s: %s", game_id, exc)
            # No retry — backfill handles it (D-05)

    return game_id
```

**New file `services/matchmaker/src/analyzer_client.py`:**
```python
# Minimal HTTP client for pushing ingest notifications to the analyzer.
# Fire-and-forget semantics: short timeout, exceptions caller-handled.
from __future__ import annotations
import logging
import httpx

logger = logging.getLogger(__name__)

class AnalyzerClient:
    def __init__(self, base_url: str, timeout_seconds: float = 2.0):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(timeout_seconds))

    async def notify(self, game_id: str) -> None:
        """POST game_id to /ingest. Raises on network/timeout/5xx — caller catches."""
        url = f"{self._base_url}/ingest"
        r = await self._client.post(url, json={"game_id": game_id})
        r.raise_for_status()

    async def close(self) -> None:
        await self._client.aclose()
```

**Wiring in `matchmaker/src/main.py` lifespan:**
```python
# Before the existing pool/scheduler setup, add:
analyzer_client = None
if settings.analyzer_url:  # new Settings field, default ""
    analyzer_client = AnalyzerClient(settings.analyzer_url)

# Pass analyzer_client into the _run_game closure:
await persist_game(session, game_state, es_worker, analyzer_client=analyzer_client)

# In shutdown block:
if analyzer_client:
    await analyzer_client.close()
```

**New env var in `matchmaker/src/config.py`:**
```python
analyzer_url: str = "http://analyzer.chess-services.svc.cluster.local:8000"
```

### Pattern 5: Backfill Loop
**What:** Async task started in analyzer's lifespan. Every `BACKFILL_INTERVAL_SECONDS` (default 60), query `games WHERE processed_at IS NULL ORDER BY completed_at ASC LIMIT N`, process each one. A simple module-level `asyncio.Lock` prevents overlapping runs if processing is slower than the interval.

**Example (`src/backfill.py`):**
```python
from __future__ import annotations
import asyncio
import logging
from sqlalchemy import select
from .db.models import GameModel
from .processor import process_game

logger = logging.getLogger(__name__)

_lock = asyncio.Lock()


async def backfill_loop(session_factory, classifier, settings) -> None:
    """Periodically scan for unprocessed games and process them.

    Per D-03 / D-04: this is the safety net. /ingest is primary; this catches misses.
    Per D-05: any game that failed the push ends up here via processed_at IS NULL.
    """
    logger.info("Backfill loop started (interval=%ds)", settings.backfill_interval_seconds)
    while True:
        try:
            if _lock.locked():
                logger.debug("Previous backfill still running, skipping tick")
            else:
                async with _lock:
                    await _run_once(session_factory, classifier, settings)
        except asyncio.CancelledError:
            logger.info("Backfill loop cancelled")
            raise
        except Exception:
            logger.exception("Backfill tick failed; will retry next interval")

        await asyncio.sleep(settings.backfill_interval_seconds)


async def _run_once(session_factory, classifier, settings) -> None:
    async with session_factory() as session:
        stmt = (
            select(GameModel.id)
            .where(GameModel.processed_at.is_(None))
            .order_by(GameModel.completed_at.asc())
            .limit(settings.backfill_batch_size)
        )
        result = await session.execute(stmt)
        unprocessed_ids = [row[0] for row in result.all()]

    if not unprocessed_ids:
        return

    logger.info("Backfill found %d unprocessed games", len(unprocessed_ids))
    for game_id in unprocessed_ids:
        try:
            async with session_factory() as session:
                await process_game(session, game_id, classifier)
        except Exception:
            logger.exception("Backfill failed processing game %s; leaving for next tick", game_id)
```

### Pattern 6: `process_game()` — The Unit of Analyzer Work
**What:** Given a `game_id`, open a single transaction that: loads the game row, computes ECO from PGN, loads the two engines' current ratings (SELECT ... FOR UPDATE to prevent concurrent updates from two ingests racing), computes the Elo update, upserts the rating rows, updates `games.opening_eco` and `games.processed_at`, commits. If the game is already processed (`processed_at IS NOT NULL`), exit early — makes the operation idempotent (critical for backfill+push overlap).

**Example (`src/processor.py`):**
```python
from __future__ import annotations
import logging
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db.models import GameModel, EngineRatingModel
from .elo import compute_update, INITIAL_RATING
from .eco.classifier import ECOClassifier

logger = logging.getLogger(__name__)


async def process_game(
    session: AsyncSession,
    game_id: uuid.UUID | str,
    classifier: ECOClassifier,
) -> None:
    """Idempotent processing of a single game: ECO + Elo + processed_at."""
    if isinstance(game_id, str):
        game_id = uuid.UUID(game_id)

    # Single transaction, pessimistic lock on the game row
    stmt = select(GameModel).where(GameModel.id == game_id).with_for_update()
    result = await session.execute(stmt)
    game = result.scalar_one_or_none()

    if game is None:
        logger.warning("Game %s not found in PG", game_id)
        return
    if game.processed_at is not None:
        logger.debug("Game %s already processed at %s; skipping", game_id, game.processed_at)
        return

    # --- ECO (D-09, D-10) ---
    eco = classifier.classify(game.pgn) if game.pgn else None
    if eco:
        game.opening_eco = eco

    # --- Elo (D-06, D-07, D-08) ---
    white_rating = await _get_or_create_rating(session, game.white)
    black_rating = await _get_or_create_rating(session, game.black)

    update = compute_update(white_rating.rating, black_rating.rating, game.result)

    white_rating.rating = update.white_new
    black_rating.rating = update.black_new
    white_rating.games_played += 1
    black_rating.games_played += 1
    now = datetime.now(timezone.utc)
    white_rating.updated_at = now
    black_rating.updated_at = now

    if game.result == "1-0":
        white_rating.wins += 1
        black_rating.losses += 1
    elif game.result == "0-1":
        white_rating.losses += 1
        black_rating.wins += 1
    else:
        white_rating.draws += 1
        black_rating.draws += 1

    # Mark processed
    game.processed_at = now

    await session.commit()
    logger.info(
        "Processed game %s: %s(%d→%d) vs %s(%d→%d) eco=%s",
        game_id, game.white, update.white_new - update.white_delta, update.white_new,
        game.black, update.black_new - update.black_delta, update.black_new, eco,
    )


async def _get_or_create_rating(session: AsyncSession, name: str) -> EngineRatingModel:
    """Load engine rating row, creating if missing (per D-07)."""
    stmt = select(EngineRatingModel).where(EngineRatingModel.name == name).with_for_update()
    result = await session.execute(stmt)
    row = result.scalar_one_or_none()
    if row is None:
        row = EngineRatingModel(
            name=name,
            rating=INITIAL_RATING,
            games_played=0,
            wins=0,
            draws=0,
            losses=0,
            updated_at=datetime.now(timezone.utc),
        )
        session.add(row)
        await session.flush()  # make it visible for subsequent lookups in the same txn
    return row
```

### Anti-Patterns to Avoid

- **Dual-database-state math:** Do not compute the Elo update by holding the rating in memory across requests. Every `process_game()` call reloads from PG with `SELECT ... FOR UPDATE` and commits atomically. There is no analyzer-side cache.
- **Awaiting the analyzer notify without a timeout:** Would block the matchmaker for the full network round-trip, breaking the hot-path guarantee (Phase 3 D-04). Use `httpx.Timeout(2.0)` and let exceptions surface so the caller logs and moves on.
- **Retrying the push:** D-05 is explicit. Retry belongs in the backfill loop, not in the matchmaker.
- **Processing the same game twice:** The `processed_at IS NOT NULL` early-exit in `process_game()` is the idempotency guard. Do not remove it — backfill and /ingest can race on the same game_id.
- **Creating a separate Alembic chain in `services/analyzer/alembic/`:** Two chains on one database is a footgun; stick to the matchmaker directory.
- **Storing ratings as float:** D-07 says INTEGER. Round at the end of `compute_update`.
- **Using `datetime.utcnow()`:** Deprecated in Python 3.13. Use `datetime.now(timezone.utc)` — established pattern from Phase 3.
- **Mixing `session.execute(select(...)).scalar_one_or_none()` with lazy attribute access after commit:** `expire_on_commit=False` is already configured in `create_session_factory()`, but only inside the same transaction — do not touch the ORM object after `session.commit()` returns.
- **Using `opening_eco = NULL` to mean "not yet classified":** It already means "no match found" (D-10). Combined with `processed_at IS NOT NULL`, the distinction is: `processed_at IS NULL` → not yet analyzed; `processed_at IS NOT NULL AND opening_eco IS NULL` → analyzed but unrecognized opening. Planner must preserve this semantic.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| PGN parsing | Custom regex over move notation | `chess.pgn.read_game()` | Already in project, handles comments/NAGs/variations/annotations |
| Position hashing for transposition-aware lookup | Custom board-to-string | `chess.polyglot.zobrist_hash(board)` | Industry-standard Polyglot hash; same function used by opening books already wired in Phase 3 |
| ECO data | Scrape Wikipedia or buy ChessBase data | Lichess `chess-openings` TSVs (CC0) | 3,663 named openings, actively maintained, free, 40KB |
| Periodic background task in FastAPI | Celery / APScheduler / cron sidecar | `asyncio.create_task` in lifespan + `while True: await asyncio.sleep()` | Already the project pattern (ES sync worker in matchmaker uses the same shape) |
| HTTP client in Python | `requests` | `httpx.AsyncClient` | Already project-wide; CLAUDE.md §"What NOT to Use" bans requests |
| Rating math library | `elote.EloCompetitor` | ~40 lines in `src/elo.py` | K=32 inline is simpler, verified formula, avoids Out-of-Scope Glicko-2 |
| Game result parsing | String split on `-` | Explicit `if/elif/else` on the three legal values | Defends against `"*"` (unfinished), malformed data |

**Key insight:** Every "hard" problem in Phase 4 has a zero-line solution already sitting in the dependency graph. The only code we write is glue.

## Runtime State Inventory

> Phase 4 is an additive phase — new service, new table, new column. No renames, no string replacements, no migrations of existing records (new column defaults to NULL and backfill picks them up). This section is a quick audit for completeness.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None — adding net-new `engine_ratings` table and `games.processed_at` column. Existing `games` rows get `processed_at = NULL` via migration default, which backfill sweeps. | None |
| Live service config | Matchmaker will need a new env var `ANALYZER_URL` added to `deploy/helm/matchmaker/values.yaml`. | Helm values update |
| OS-registered state | None — no new K8s CronJobs, no Task Scheduler, no systemd units. Backfill runs in-process via `asyncio.create_task`. | None |
| Secrets/env vars | Analyzer reads `DATABASE_URL` from the same CloudNativePG secret (`chess-db-app` key `uri`) as matchmaker. Cross-namespace secret copy already in place from Phase 1. | None |
| Build artifacts | New `services/analyzer/` package — NEW Docker image `registry.localhost:5050/analyzer`, new Helm chart `deploy/helm/analyzer/`. Must be registered in `skaffold.yaml`. | Add to skaffold |

**Net state delta:** +1 Docker image, +1 Helm release, +1 ORM table, +1 column, +1 Alembic migration, +1 env var on matchmaker. All additive, all reversible by `helm uninstall analyzer` + `alembic downgrade -1`.

## Alembic Migration Sketch

Create `services/matchmaker/alembic/versions/<new_rev>_engine_ratings_and_processed_at.py`. Alembic autogenerate will produce most of this once the new model is added to the matchmaker-side `Base.metadata` (or equivalently, if the analyzer uses an identically-named `Base` class for autogen via `env.py`). Manual review is mandatory.

**Expected migration body (autogenerate output, adjusted):**
```python
"""engine_ratings and games.processed_at

Revision ID: <generated>
Revises: 608bf961ceee
Create Date: 2026-04-XX

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "<generated>"
down_revision: Union[str, None] = "608bf961ceee"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # D-13: engine_ratings table
    op.create_table(
        "engine_ratings",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("games_played", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("draws", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("losses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("name"),
    )

    # D-04: games.processed_at
    op.add_column(
        "games",
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Index aids backfill query: WHERE processed_at IS NULL ORDER BY completed_at
    op.create_index(
        "ix_games_processed_at_null",
        "games",
        ["completed_at"],
        postgresql_where=sa.text("processed_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_games_processed_at_null", table_name="games")
    op.drop_column("games", "processed_at")
    op.drop_table("engine_ratings")
```

**Sharp edge:** A partial index `WHERE processed_at IS NULL` is a standard PG pattern for "find work" queries and is much smaller than a full index. It also stays empty once the backlog is cleared. Use `postgresql_where=` on `op.create_index`. If the planner rejects the partial index for simplicity, fall back to a plain index on `processed_at`.

**Analyzer ORM additions** (`services/analyzer/src/db/models.py` — duplicate of matchmaker's models plus):
```python
from datetime import datetime
from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

# ... existing GameModel with one ADDED field ...

class GameModel(Base):
    __tablename__ = "games"
    # ... all existing columns from matchmaker/src/db/models.py ...
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class EngineRatingModel(Base):
    """Per-engine Elo rating row (per D-07)."""
    __tablename__ = "engine_ratings"

    name: Mapped[str] = mapped_column(String(100), primary_key=True)
    rating: Mapped[int] = mapped_column(Integer)
    games_played: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    draws: Mapped[int] = mapped_column(Integer, default=0)
    losses: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
```

**Matchmaker side:** Also add `processed_at` to matchmaker's `GameModel` so the ORM agrees with the DB schema (otherwise `session.add(game)` may omit defaulting behavior and Alembic autogen may propose to drop the column on the next autogen run). It's a no-op for matchmaker — it never reads or writes the field.

## Directory Layout for `services/analyzer/`

```
services/analyzer/
├── pyproject.toml
├── Dockerfile
├── src/
│   ├── __init__.py
│   ├── main.py              # FastAPI app, lifespan, /ingest, /health, /status
│   ├── config.py            # Settings BaseSettings
│   ├── db/
│   │   ├── __init__.py      # re-exports create_db_engine, create_session_factory
│   │   ├── engine.py        # copy from matchmaker verbatim
│   │   └── models.py        # Base, GameModel (+processed_at), MoveModel, EngineRatingModel
│   ├── elo.py               # compute_update, expected_score, INITIAL_RATING, K_FACTOR
│   ├── processor.py         # process_game (the unit of work)
│   ├── backfill.py          # backfill_loop
│   ├── analyzer_client.py   # (NOT in analyzer — lives in matchmaker/src/)
│   └── eco/
│       ├── __init__.py
│       ├── classifier.py    # ECOClassifier.from_bundled_data(), .classify(pgn)
│       └── data/
│           ├── __init__.py  # empty, makes it a package for importlib.resources
│           ├── a.tsv        # CC0 from github.com/lichess-org/chess-openings
│           ├── b.tsv
│           ├── c.tsv
│           ├── d.tsv
│           └── e.tsv
└── tests/
    ├── __init__.py
    ├── conftest.py          # session_factory fixture, classifier fixture (small in-memory TSV)
    ├── test_elo.py          # 6-8 tests: win, loss, draw, invalid result, K scaling, symmetry
    ├── test_eco_classifier.py  # 4-6 tests: Ruy Lopez, Sicilian, transposition, unknown line
    ├── test_processor.py    # 5-7 tests: happy path, idempotency, missing game, unknown engine
    └── test_backfill.py     # 3-4 tests: picks up NULL, skips processed, overlap-lock, empty
```

**Helm chart layout (`deploy/helm/analyzer/`, copy matchmaker verbatim with swaps):**
```
deploy/helm/analyzer/
├── Chart.yaml               # name: analyzer, version 0.1.0, depends chess-common 0.2.0
├── Chart.lock
├── charts/                  # populated by `helm dep update`
├── values.yaml              # image repo, env (DATABASE_URL, BACKFILL_INTERVAL_SECONDS, etc.)
└── templates/
    ├── deployment.yaml      # {{- include "chess-common.deployment" . }}
    └── service.yaml         # {{- include "chess-common.service" . }}
```

**Skaffold delta (`skaffold.yaml`):**
```yaml
# Add to build.artifacts:
- image: registry.localhost:5050/analyzer
  context: services/analyzer
  docker:
    dockerfile: Dockerfile

# Add to deploy.helm.releases:
- name: analyzer
  chartPath: deploy/helm/analyzer
  namespace: chess-services
  createNamespace: false
  valuesFiles:
    - deploy/helm/analyzer/values.yaml
```

**Dockerfile (copy matchmaker's, one-line difference — no alembic folder):**
```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS builder
RUN pip install uv
WORKDIR /app
COPY pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system --no-cache-dir -r pyproject.toml

FROM python:3.13-slim-bookworm AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends tini && rm -rf /var/lib/apt/lists/*
RUN groupadd -r -g 1001 app && useradd -r -u 1001 -g app app
COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
WORKDIR /app
COPY src/ ./src/
# Note: no alembic/ — migrations live with matchmaker (single chain)
USER 1001
EXPOSE 8000
ENTRYPOINT ["tini", "--"]
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Important:** The TSV files under `src/eco/data/` are picked up by `COPY src/ ./src/` automatically. `importlib.resources.files(__package__).joinpath("data")` resolves them at runtime.

## Common Pitfalls

### Pitfall 1: Race between /ingest and backfill processing the same game
**What goes wrong:** Matchmaker pushes `game_id=X` at T=0. Network hiccup delays the push. At T=60 backfill picks up `X` because `processed_at IS NULL`. Both now call `process_game(X)`. Without serialization, engine ratings get updated twice → Elo explodes.

**Why it happens:** No serialization between the two entrypoints.

**How to avoid:** `process_game()` uses `SELECT ... FOR UPDATE` on both the `games` row (early) and each `engine_ratings` row. Combined with the `if game.processed_at is not None: return` early exit, the second caller loads the already-processed row and bails out. **This is load-bearing — the planner must include it in the task.**

**Warning signs:** Engine ratings drift from expected value in integration tests; `games_played` exceeds total game count in `games`.

### Pitfall 2: `_get_or_create_rating` races when two different games add the same new engine simultaneously
**What goes wrong:** Two games finish at the same time, each creates a new engine "stockfish" rating row, PG raises `UniqueViolation`.

**Why it happens:** `SELECT ... FOR UPDATE` on a non-existent row does not block; the row isn't in the table yet.

**How to avoid:** Use an `INSERT ... ON CONFLICT (name) DO NOTHING RETURNING *` upsert, or catch `IntegrityError` and re-select. Simplest: wrap `_get_or_create_rating` in a `savepoint` and retry once on `IntegrityError`. Acceptable alternative: initialize all known engines to 1500 at startup via an idempotent script before accepting any traffic — sidesteps the race. **Recommended: pre-seed on first lifespan startup** using `ENGINE_LIST` env var parsed the same way matchmaker does.

**Warning signs:** Intermittent 500s in `/ingest`; `alembic_version` never changes but some engines missing from `engine_ratings`.

### Pitfall 3: Alembic autogenerate doesn't pick up the new model
**What goes wrong:** You run `alembic revision --autogenerate -m "..."`  and it emits an empty migration.

**Why it happens:** `alembic/env.py` line 21 imports `from src.db.models import Base`. The matchmaker `Base.metadata` only contains `GameModel` + `MoveModel`. To autogenerate the analyzer changes, the migration environment must see the analyzer's additions.

**How to avoid:** Three options:
1. Add `EngineRatingModel` + `processed_at` to **matchmaker's** `src/db/models.py`. The matchmaker doesn't use them, but `Base.metadata` does, and autogenerate works. **Recommended.**
2. Hand-write the migration (no autogen). Acceptable — the migration is ~20 lines.
3. Make `env.py` import both services' models. Couples the services; not recommended.

**Warning signs:** Empty `upgrade()` body in the new migration file.

### Pitfall 4: Service-to-service call fails because namespace/DNS is wrong
**What goes wrong:** Matchmaker POSTs to `http://analyzer:8000/ingest`, gets connection refused.

**Why it happens:** Matchmaker runs in `chess-services` namespace. Short-name DNS only resolves within the same namespace. If the analyzer is deployed to a different namespace later, short-name breaks silently.

**How to avoid:** Use the full K8s DNS name `http://analyzer.chess-services.svc.cluster.local:8000` — matches the pattern already in `matchmaker/values.yaml` for engine URLs. Warning: Phase 3 `ENGINE_LIST` uses full names, analyzer URL must too.

**Warning signs:** WARN logs "Failed to notify analyzer" after deploy; `processed_at` only filled by backfill never by push.

### Pitfall 5: ECO classifier startup blocks readiness probe
**What goes wrong:** Classifier build takes 657ms on dev, maybe 1.5s on a loaded k3d node. FastAPI lifespan awaits it before `yield`, so readiness probe fails during the window.

**Why it happens:** Blocking CPU-bound work in lifespan.

**How to avoid:** 657ms is well within the readiness probe budget (matchmaker uses `initialDelaySeconds: 10` for readiness). Monitor the actual startup time in K8s and raise `startup.initialDelaySeconds` to 15-20 if needed. Do NOT move the classifier build into a background task — endpoints must not race against it.

**Warning signs:** Readiness probe failures in first 30s after pod start.

### Pitfall 6: Testing Elo math without round-trip determinism
**What goes wrong:** Tests assert `new_rating == 1516` but floating-point error yields 1515 or 1517 depending on Python version.

**Why it happens:** `10 ** (1500/400)` is 5623.41325... — small changes propagate.

**How to avoid:** Test assertions use `pytest.approx` with rel/abs tolerance for intermediate floats, but exact `==` for the final rounded integer (which is the DB value). Include a symmetry test: `compute_update(1500, 1500, "1/2-1/2")` must give delta=0 to both.

**Warning signs:** Test passes locally, fails in CI with a 1-unit diff.

### Pitfall 7: Bundled TSV files missing from Docker image
**What goes wrong:** `ECOClassifier.from_bundled_data()` raises `FileNotFoundError` on first startup.

**Why it happens:** `COPY src/ ./src/` copies directories but not if they contain only `.tsv` files without an `__init__.py` — `importlib.resources.files(__package__)` needs the `eco/data/` folder to be a Python package.

**How to avoid:** Place an empty `services/analyzer/src/eco/data/__init__.py` next to the TSVs. Verified to work with Python 3.13's `importlib.resources`.

**Warning signs:** Pod CrashLoopBackOff with `ModuleNotFoundError: src.eco.data`.

## Code Examples

Verified patterns from official sources:

### Elo update (formula lifted from elote source)
```python
# Source: https://github.com/wdm0006/elote/blob/master/elote/competitors/elo.py
# lines 250-260 (beat/tied methods)
def expected_score(ra, rb, divisor=400):
    a = 10 ** (ra / divisor)
    b = 10 ** (rb / divisor)
    return a / (a + b)

def update(white, black, result, k=32):
    we = expected_score(white, black)
    be = 1.0 - we
    if result == "1-0":
        wa, ba = 1.0, 0.0
    elif result == "0-1":
        wa, ba = 0.0, 1.0
    else:
        wa = ba = 0.5
    return round(white + k * (wa - we)), round(black + k * (ba - be))

# Example: two 1500-rated engines, white wins
print(update(1500, 1500, "1-0"))  # (1516, 1484)
# Example: 1600 vs 1400, underdog wins
print(update(1400, 1600, "1-0"))  # (1424, 1576)
```

### Zobrist-based ECO lookup
```python
# Source: verified against github.com/lichess-org/chess-openings data on 2026-04-04
# Uses chess.polyglot.zobrist_hash which is already a project dep
import chess, chess.pgn, chess.polyglot, csv, io

def build_lookup(tsv_path):
    lookup = {}
    with open(tsv_path) as f:
        for row in csv.DictReader(f, delimiter="\t"):
            board = chess.pgn.read_game(io.StringIO(row["pgn"])).board()
            for mv in chess.pgn.read_game(io.StringIO(row["pgn"])).mainline_moves():
                board.push(mv)
            lookup.setdefault(chess.polyglot.zobrist_hash(board), row["eco"])
    return lookup

def classify(pgn_text, lookup):
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None: return None
    board = game.board()
    last = None
    for mv in game.mainline_moves():
        board.push(mv)
        h = chess.polyglot.zobrist_hash(board)
        if h in lookup: last = lookup[h]
    return last

# Verified: returns "C95" for a 20-ply Ruy Lopez Breyer Zaitsev Hybrid
```

### Backfill loop pattern (from FastAPI docs and matchmaker precedent)
```python
# Source: matches services/matchmaker/src/main.py:_matchmaking_loop shape
import asyncio, logging
logger = logging.getLogger(__name__)

async def periodic_task(interval, action):
    while True:
        try:
            await action()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("tick failed")
        await asyncio.sleep(interval)

# Lifespan wiring:
task = asyncio.create_task(periodic_task(60, run_backfill_once))
yield
task.cancel()
try:
    await task
except asyncio.CancelledError:
    pass
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|---|---|---|---|
| `@app.on_event("startup")` / `@app.on_event("shutdown")` | `lifespan=` kwarg on `FastAPI()` with `@asynccontextmanager` | FastAPI 0.93, deprecated by 0.100 | Matchmaker already uses this; analyzer must too |
| `datetime.utcnow()` | `datetime.now(timezone.utc)` | Python 3.12 deprecation | Phase 3 already migrated; analyzer follows |
| `pip install` in Dockerfile | `uv pip install --system` | 2024-2025 | Project standard per CLAUDE.md |
| `psycopg2 + sync SQLAlchemy` | `asyncpg + SQLAlchemy 2.0 asyncio` | SQLAlchemy 2.0 (2023) | Already the project standard |
| `requests` | `httpx.AsyncClient` | Async migration | CLAUDE.md bans requests |
| Hand-scraped ECO tables | Lichess CC0 `chess-openings` | 2019+ | Community-maintained, transposition-aware via `dist/` variant, python-readable |
| Pydantic v1 | Pydantic v2 + `pydantic-settings` | FastAPI 0.100+ | Already project standard |

**Deprecated/outdated:**
- **SCID ECO data** — historically the source of truth; now Lichess's dataset is more accessible (TSV vs SCID binary) and equally accurate
- **`pgn-extract`-based classification** — CLI tool from 1990s, still works but not Python-integrated
- **`chess.eco_db`** — does not exist in python-chess 1.11.2 (verified by inspecting the installed package directory)

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.13 (dev machine) | local test runs | ✓ | 3.13 via Homebrew | — |
| python-chess | ECO classifier, Elo formula test harness | ✓ | 1.11.2 installed | — |
| PostgreSQL 17 (in-cluster via CNPG) | analyzer writes | ✓ | Deployed from Phase 1 | — |
| Elasticsearch 8.x (in-cluster via ECK) | NOT needed in Phase 4 (defer) | ✓ | Deployed from Phase 1 | Skip — deferred to Phase 5 |
| k3d + Docker | Local cluster | ✓ | Deployed from Phase 1 | — |
| Helm 4 + `chess-common` v0.2.0 library chart | Analyzer chart | ✓ | Present in `deploy/helm/chess-common/` | — |
| Skaffold | Build + deploy pipeline | ✓ | Wired from Phase 3 | — |
| Lichess ECO TSV files | Bundled at build time, no runtime dependency | ✓ | Fetched once at 2026-04-04, CC0, 40KB | Fall back to a single-file minimal ECO list if GitHub is unreachable — but this is a build-time concern, not runtime |
| Alembic migration runner | Applied via `make db-migrate` from matchmaker | ✓ | Alembic 1.18.4 | — |

**Missing dependencies with no fallback:** None.

**Missing dependencies with fallback:** None — all dependencies already present.

## Open Questions

1. **Should `engine_ratings` pre-seed all engines at analyzer startup?**
   - **What we know:** Pre-seeding eliminates Pitfall 2 (race on first-time engine creation) and makes `/status` immediately return a useful rating table for dashboards.
   - **What's unclear:** Whether the analyzer should read `ENGINE_LIST` from env (coupling it to matchmaker's engine set) or dynamically create rows as games arrive (simpler, decoupled).
   - **Recommendation:** **Pre-seed from `ENGINE_LIST` env var in lifespan startup**, using an upsert pattern (`INSERT ... ON CONFLICT (name) DO NOTHING`). The env var is already standardized in the matchmaker chart and copying it to the analyzer chart is one line. Decouples nothing meaningful — all engines are still wired through Helm values anyway.

2. **Should `process_game()` serialize opponents via `SELECT ... FOR UPDATE ... OF engine_ratings` or via a global advisory lock?**
   - **What we know:** `SELECT ... FOR UPDATE` is fine for single-row races but two concurrent `process_game` calls for games (stockfish vs lc0) and (ethereal vs stockfish) could deadlock if they acquire in different orders.
   - **What's unclear:** Whether PG's deadlock detector is fast enough for this to matter at ~1 game/sec throughput, or whether we should order-acquire by sorting names.
   - **Recommendation:** **Lock-in-sorted-order.** In `process_game`, `SELECT FOR UPDATE WHERE name IN (...) ORDER BY name` so both acquires happen in the same order regardless of which side is white. Classic deadlock prevention.

3. **Should the `/ingest` endpoint return 202 Accepted instead of 200 OK?**
   - **What we know:** It's fire-and-forget from the matchmaker's perspective.
   - **What's unclear:** Nothing critical — both are valid. 202 signals "accepted for later processing" more accurately.
   - **Recommendation:** Return 202 with `{"status": "accepted", "game_id": ...}`. Cheap correctness signal for future debugging.

4. **Should the backfill `LIMIT` be small (e.g., 50) or unbounded?**
   - **What we know:** Holding an open transaction across 10,000 `process_game` calls is bad (long-lived connection, lock contention).
   - **Recommendation:** **`BACKFILL_BATCH_SIZE=50`**, tunable via env. Each batch processes ~50 games in <2s at our volume. If backlog grows beyond one batch, next tick handles it.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | `pytest 9.x` + `pytest-asyncio >=0.26` (`asyncio_mode = "auto"`) |
| Config file | `services/analyzer/pyproject.toml` (`[tool.pytest.ini_options]`) — mirror matchmaker |
| Quick run command | `cd services/analyzer && .venv/bin/python -m pytest tests/ -x -q` |
| Full suite command | `cd services/analyzer && .venv/bin/python -m pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|--------------|
| **ANLYT-01** | `compute_update(1500, 1500, "1-0")` returns `(1516, 1484)` — symmetric Elo update, white wins | unit | `pytest tests/test_elo.py::test_equal_ratings_white_wins -x` | ❌ Wave 0 — create |
| **ANLYT-01** | `compute_update(1500, 1500, "1/2-1/2")` returns `(1500, 1500)` — draw between equal ratings no-op | unit | `pytest tests/test_elo.py::test_draw_equal_ratings -x` | ❌ Wave 0 |
| **ANLYT-01** | `compute_update(1400, 1600, "1-0")` underdog win produces larger delta than equal-rating win | unit | `pytest tests/test_elo.py::test_underdog_win_larger_delta -x` | ❌ Wave 0 |
| **ANLYT-01** | `compute_update` with invalid result string raises `ValueError` | unit | `pytest tests/test_elo.py::test_invalid_result -x` | ❌ Wave 0 |
| **ANLYT-01** | `process_game` updates both `engine_ratings` rows and sets `processed_at` atomically | unit (mocked session) | `pytest tests/test_processor.py::test_process_game_updates_ratings -x` | ❌ Wave 0 |
| **ANLYT-01** | `process_game` is idempotent — calling twice is a no-op on the second call | unit | `pytest tests/test_processor.py::test_process_game_idempotent -x` | ❌ Wave 0 |
| **ANLYT-01** | `process_game` creates a new `engine_ratings` row with rating=1500 for a previously-unseen engine | unit | `pytest tests/test_processor.py::test_new_engine_creates_row -x` | ❌ Wave 0 |
| **ANLYT-01** | `process_game` increments `wins`/`losses`/`draws` correctly per result | unit | `pytest tests/test_processor.py::test_record_counters -x` | ❌ Wave 0 |
| **ANLYT-01** | Deploy verification: after N games, `SELECT rating, games_played FROM engine_ratings` returns rows with non-1500 values and `games_played > 0` | integration (live cluster) | `kubectl exec -n chess-infra chess-db-1 -- psql -U app -c "SELECT name, rating, games_played FROM engine_ratings ORDER BY rating DESC"` | Manual (human checkpoint) |
| **ANLYT-02** | Raw query returns per-move eval curve for a game | unit (schema) | `pytest tests/test_processor.py::test_moves_schema_unchanged -x` — confirms we did not modify moves table | ❌ Wave 0 |
| **ANLYT-02** | Deploy verification: `SELECT move_number, eval_cp FROM moves WHERE game_id = ? ORDER BY id` returns a curve | integration | `kubectl exec` psql query | Manual |
| **ANLYT-03** | `ECOClassifier.classify("1. e4 e5 2. Nf3 Nc6 3. Bb5")` returns `"C60"` (Ruy Lopez) | unit | `pytest tests/test_eco_classifier.py::test_ruy_lopez -x` | ❌ Wave 0 |
| **ANLYT-03** | `ECOClassifier.classify("1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6")` returns a Sicilian Najdorf code | unit | `pytest tests/test_eco_classifier.py::test_sicilian_najdorf -x` | ❌ Wave 0 |
| **ANLYT-03** | `ECOClassifier.classify` walks full game and returns the *longest* matched prefix (not first match) | unit | `pytest tests/test_eco_classifier.py::test_longest_prefix -x` | ❌ Wave 0 |
| **ANLYT-03** | `ECOClassifier.classify("1. a4 a5 2. h4 h5")` (bizarre line) returns `None` or a valid A00 code — never raises | unit | `pytest tests/test_eco_classifier.py::test_unknown_opening -x` | ❌ Wave 0 |
| **ANLYT-03** | `ECOClassifier.classify("not a pgn")` returns `None` (malformed input safe) | unit | `pytest tests/test_eco_classifier.py::test_malformed_pgn_safe -x` | ❌ Wave 0 |
| **ANLYT-03** | `process_game` populates `games.opening_eco` with the classifier result | unit | `pytest tests/test_processor.py::test_process_game_writes_eco -x` | ❌ Wave 0 |
| **ANLYT-03** | Deploy verification: `SELECT opening_eco, COUNT(*) FROM games WHERE opening_eco IS NOT NULL GROUP BY opening_eco` returns non-empty result with ECO codes matching A00-E99 pattern | integration | `kubectl exec` psql query | Manual |
| **ANLYT-04** | Schema unchanged — `moves` and `games.termination` fields untouched | unit (schema) | `pytest tests/test_processor.py::test_termination_unchanged -x` | ❌ Wave 0 |
| **ANLYT-04** | Deploy verification: `SELECT COUNT(*) FROM games WHERE termination = 'threefold_repetition'` returns a count (≥0) | integration | `kubectl exec` psql query | Manual |
| **Backfill** | `backfill_loop` picks up `games WHERE processed_at IS NULL` on tick | unit | `pytest tests/test_backfill.py::test_backfill_finds_unprocessed -x` | ❌ Wave 0 |
| **Backfill** | `backfill_loop` skips games where `processed_at IS NOT NULL` | unit | `pytest tests/test_backfill.py::test_backfill_skips_processed -x` | ❌ Wave 0 |
| **Backfill** | `backfill_loop` does not start a second tick while the previous tick is still running (lock) | unit | `pytest tests/test_backfill.py::test_no_overlap -x` | ❌ Wave 0 |
| **Backfill** | `backfill_loop` cancels cleanly on CancelledError | unit | `pytest tests/test_backfill.py::test_cancel_cleanly -x` | ❌ Wave 0 |
| **/ingest** | POST to `/ingest` with valid game_id returns 202 and schedules processing | integration (httpx TestClient) | `pytest tests/test_main.py::test_ingest_accepts -x` | ❌ Wave 0 |
| **/ingest** | POST to `/ingest` with missing game_id returns 200 with `status: skipped` | integration | `pytest tests/test_main.py::test_ingest_missing_id -x` | ❌ Wave 0 |
| **/health** | GET `/health` returns `{"status": "ok"}` | integration | `pytest tests/test_main.py::test_health -x` | ❌ Wave 0 |
| **/status** | GET `/status` returns `unprocessed_games`, `total_games`, `rated_engines` | integration | `pytest tests/test_main.py::test_status -x` | ❌ Wave 0 |
| **Matchmaker push** | `AnalyzerClient.notify` POSTs to `/ingest` with `{game_id}` | unit (mocked httpx) | `pytest services/matchmaker/tests/test_analyzer_client.py -x` | ❌ Wave 0 — matchmaker side |
| **Matchmaker push** | `persist_game` calls `analyzer_client.notify` after commit, swallows exceptions | unit | `pytest services/matchmaker/tests/test_persistence.py::test_notifies_analyzer -x` | ❌ Wave 0 — extend existing file |

### Sampling Rate
- **Per task commit:** `cd services/analyzer && .venv/bin/python -m pytest tests/ -x -q` (< 5s expected)
- **Per wave merge:** `cd services/analyzer && .venv/bin/python -m pytest tests/ -v && cd ../matchmaker && .venv/bin/python -m pytest tests/ -v` (full suite, < 15s total)
- **Phase gate:** Full suite green + manual deploy verification (kubectl psql queries above) before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `services/analyzer/pyproject.toml` — create with deps listed above
- [ ] `services/analyzer/tests/__init__.py` — empty
- [ ] `services/analyzer/tests/conftest.py` — session_factory fixture + small classifier fixture (inline TSV for test isolation)
- [ ] `services/analyzer/tests/test_elo.py` — covers ANLYT-01 Elo math
- [ ] `services/analyzer/tests/test_eco_classifier.py` — covers ANLYT-03 ECO classification
- [ ] `services/analyzer/tests/test_processor.py` — covers ANLYT-01 + ANLYT-03 end-to-end within analyzer boundary
- [ ] `services/analyzer/tests/test_backfill.py` — covers backfill loop
- [ ] `services/analyzer/tests/test_main.py` — covers FastAPI endpoints with httpx AsyncClient
- [ ] `services/matchmaker/tests/test_analyzer_client.py` — new file for AnalyzerClient
- [ ] `services/matchmaker/tests/test_persistence.py` — add test case for analyzer_client notify path (extend existing)
- [ ] `.venv` install: `cd services/analyzer && uv venv && uv pip install -e '.[dev]'`

## Sources

### Primary (HIGH confidence)
- `services/matchmaker/src/main.py` — lifespan pattern (mirror exactly)
- `services/matchmaker/src/persistence.py` — where to add the analyzer notify hook
- `services/matchmaker/src/db/engine.py` — copy verbatim to analyzer
- `services/matchmaker/src/db/models.py` — `GameModel` and `MoveModel` shapes; new models inherit the same `Base` idiom
- `services/matchmaker/src/config.py` — `BaseSettings` + `async_database_url` pattern
- `services/matchmaker/alembic/env.py` — async migration environment (same directory hosts the new migration)
- `services/matchmaker/alembic/versions/608bf961ceee_initial_schema_games_and_moves.py` — down_revision target for the new migration
- `services/matchmaker/Dockerfile` — multi-stage template (copy + strip alembic/ COPY line)
- `services/matchmaker/pyproject.toml` — dependency pins to mirror
- `deploy/helm/matchmaker/` — full Helm chart to clone for analyzer
- `deploy/helm/chess-common/templates/_deployment.tpl` — library chart being consumed
- `skaffold.yaml` — build/deploy registration pattern
- `CLAUDE.md` — complete stack reference
- `.planning/REQUIREMENTS.md` — ANLYT-01..04 acceptance + Out-of-Scope Glicko-2
- `.planning/phases/04-analytics-ratings/04-CONTEXT.md` — all locked decisions
- [python-chess 1.11.2 source — `chess.polyglot.zobrist_hash`](https://python-chess.readthedocs.io/en/latest/polyglot.html) — algorithm used by ECO classifier
- [Lichess `chess-openings` TSV data](https://github.com/lichess-org/chess-openings) — CC0, 3,663 entries, verified 2026-04-04 (4 columns: eco, name, pgn)
- [elote `EloCompetitor` source](https://github.com/wdm0006/elote/blob/master/elote/competitors/elo.py) — formula that our inline implementation mirrors exactly

### Secondary (MEDIUM confidence)
- [FastAPI Lifespan Events docs](https://fastapi.tiangolo.com/advanced/events/) — `asynccontextmanager` pattern
- [FastAPI Background Tasks docs](https://fastapi.tiangolo.com/tutorial/background-tasks/) — cross-referenced against matchmaker's `_matchmaking_loop`
- [openix 2.0.4 on PyPI](https://pypi.org/project/openix/) — the library we considered and rejected; still viable if planner prefers packaged deps
- [elote 1.1.0 on PyPI](https://pypi.org/project/elote/) — considered and rejected for Phase 4 scope
- [Lichess chess-openings Kaggle mirror](https://www.kaggle.com/datasets/lichess/chess-openings) — secondary confirmation of dataset license and shape

### Tertiary (LOW confidence)
- (none — all claims are verified against project code, PyPI, GitHub source, or end-to-end experiments on the dev machine)

## Metadata

**Confidence breakdown:**
- Standard stack: **HIGH** — every dep version confirmed against PyPI on 2026-04-04; every pattern mirrored from existing matchmaker code
- Architecture: **HIGH** — lifespan pattern, session factory pattern, duck-typed tests pattern all exist in matchmaker
- ECO classification: **HIGH** — algorithm verified end-to-end with real Lichess data, correct code returned, startup cost measured
- Elo implementation: **HIGH** — formula verified against elote source at `master` branch
- Pitfalls: **HIGH (1, 2, 3, 6, 7), MEDIUM (4, 5)** — first five encountered-and-fixed in similar code; 4 and 5 are theoretical but likely

**Research date:** 2026-04-04
**Valid until:** 2026-05-04 (30 days — stable stack, no active migrations in dep chain; python-chess releases are infrequent)

## RESEARCH COMPLETE

**Phase:** 4 - Analytics & Ratings
**Confidence:** HIGH

### Key Findings
- python-chess 1.11.2 does NOT ship an `eco_db` module (verified by inspecting installed package) — the recommended ECO data source is Lichess's `chess-openings` CC0 TSVs (3,663 entries, ~40KB), bundled into the image
- ECO classification algorithm: pre-build a `{zobrist_hash: eco}` dict at startup (measured ~657ms), walk game moves forward, return the longest matched prefix — validated end-to-end (a 20-ply Ruy Lopez resolves to "C95 Breyer Defense Zaitsev Hybrid")
- Inline Elo math (~40 lines) is strictly better than pulling `elote` for this phase — K=32 fixed, Glicko-2 is explicitly out-of-scope per REQUIREMENTS.md, and elote's formula is what we'd be copying anyway
- Single Alembic migration chain (add to matchmaker's `alembic/versions/`) — two chains on one DB is a footgun; analyzer has no `alembic/` directory
- Only ANLYT-01 and ANLYT-03 require new code; ANLYT-02 and ANLYT-04 are already satisfied by the Phase 3 schema (moves.eval_cp + games.termination) — the planner must not invent work for them
- Idempotency of `process_game()` is load-bearing: `processed_at IS NOT NULL` early exit + `SELECT FOR UPDATE` on engine_ratings rows (ordered by name to avoid deadlock) protects against /ingest+backfill races

### File Created
`.planning/phases/04-analytics-ratings/04-RESEARCH.md`

### Confidence Assessment
| Area | Level | Reason |
|------|-------|--------|
| Standard Stack | HIGH | All versions verified on PyPI 2026-04-04; mirrors matchmaker exactly |
| Architecture | HIGH | Lifespan, session factory, duck-typed tests — all existing patterns |
| ECO Classifier | HIGH | Algorithm validated with real data, startup cost measured |
| Elo Implementation | HIGH | Formula lifted from elote source; deterministic rounding tested |
| Pitfalls | HIGH / MEDIUM | First five are established issues; 4-5 are defensive |

### Open Questions
1. Pre-seed `engine_ratings` from `ENGINE_LIST` env var? **Recommended YES** (Open Question 1)
2. Deadlock avoidance on concurrent process_game calls? **Recommended: lock in sorted order** (Open Question 2)
3. Return 202 from /ingest? **Recommended YES** (Open Question 3)
4. Backfill batch size? **Recommended 50, env-tunable** (Open Question 4)

None of these block planning — all have concrete recommendations.

### Ready for Planning
Research complete. The planner has enough to create 3-4 PLAN files (schema+models, elo+eco+processor+backfill, analyzer service wiring+tests, Helm/Skaffold+matchmaker integration). All Claude's Discretion items from CONTEXT.md have explicit recommendations.
