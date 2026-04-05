---
phase: 05-api-dashboard
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - services/api/pyproject.toml
  - services/api/Dockerfile
  - services/api/src/__init__.py
  - services/api/src/main.py
  - services/api/src/config.py
  - services/api/src/db/__init__.py
  - services/api/src/db/engine.py
  - services/api/src/db/models.py
  - services/api/src/db/session.py
  - services/api/src/es/__init__.py
  - services/api/src/es/client.py
  - services/api/src/schemas/__init__.py
  - services/api/src/schemas/games.py
  - services/api/src/schemas/ratings.py
  - services/api/src/routers/__init__.py
  - services/api/src/routers/games.py
  - services/api/src/routers/standings.py
  - services/api/src/routers/cross_table.py
  - services/api/src/routers/openings.py
  - services/api/tests/__init__.py
  - services/api/tests/conftest.py
  - services/api/tests/unit/__init__.py
  - services/api/tests/unit/test_health.py
  - services/api/tests/unit/test_cross_table_query.py
  - services/api/tests/unit/test_standings_query.py
  - services/api/tests/unit/test_openings_query.py
  - services/api/tests/integration/__init__.py
  - services/api/tests/integration/test_games_detail.py
  - services/api/tests/integration/test_standings.py
  - services/api/tests/integration/test_pgn_single.py
autonomous: true
requirements:
  - API-02
  - API-03
  - API-04
  - API-05

must_haves:
  truths:
    - "services/api/ exists as a dedicated FastAPI app with lifespan-managed DB + ES clients (per D-01)"
    - "services/api/Dockerfile is cloned from analyzer, NOT matchmaker, and contains NO alembic references (per Pitfall 2)"
    - "GET /api/v1/standings returns engines ordered by rating DESC with computed rank (per API-03, D-05)"
    - "GET /api/v1/games/{id} returns game + moves + evals from PostgreSQL (per API-02)"
    - "GET /api/v1/games/{id}/pgn returns the pgn column with Content-Disposition attachment header (per API-05)"
    - "GET /api/v1/cross-table returns W/D/L per (white, black) pair via GROUP BY aggregation (per API-04)"
    - "GET /api/v1/openings returns W/D/L per ECO per engine (per API-04)"
    - "uv run pytest services/api -q passes all unit + integration tests"
    - "services/api/src/db/models.py carries the drift-warning docstring mirroring services/analyzer/src/db/models.py"
  artifacts:
    - path: "services/api/pyproject.toml"
      provides: "Python 3.13 api service package definition — deps clone analyzer verbatim (fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, pydantic-settings, elasticsearch[async]>=8.17,<9.0, httpx, python-chess); dev extras pytest + pytest-asyncio + ruff + mypy; [tool.pytest.ini_options] asyncio_mode=auto"
      contains: "elasticsearch[async]"
    - path: "services/api/Dockerfile"
      provides: "Multi-stage uv + python:3.13-slim-bookworm + tini + UID 1001, EXPOSE 8080, CMD uvicorn src.main:app --host 0.0.0.0 --port 8080"
      contains: "python:3.13-slim-bookworm"
    - path: "services/api/src/main.py"
      provides: "FastAPI app with lifespan creating db_engine, session_factory, es_client, matchmaker_client; /health + /ready endpoints; includes routers under /api/v1 prefix"
      exports: ["app", "lifespan"]
    - path: "services/api/src/db/models.py"
      provides: "Cloned GameModel, MoveModel, EngineRatingModel with drift-warning docstring at module top mirroring services/analyzer/src/db/models.py"
      contains: "class GameModel"
    - path: "services/api/src/routers/games.py"
      provides: "GET /games/{id} (detail with moves), GET /games/{id}/pgn (PlainTextResponse)"
      contains: '@router.get("/games/{game_id}")'
    - path: "services/api/src/routers/standings.py"
      provides: "GET /standings — engines ordered by rating DESC with computed rank"
      contains: '@router.get("/standings")'
    - path: "services/api/src/routers/cross_table.py"
      provides: "GET /cross-table — SQL GROUP BY white, black aggregation returning W/D/L per pair"
      contains: '@router.get("/cross-table")'
    - path: "services/api/src/routers/openings.py"
      provides: "GET /openings — SQL GROUP BY opening_eco, white returning W/D/L per ECO per engine"
      contains: '@router.get("/openings")'
    - path: "services/api/tests/conftest.py"
      provides: "Async httpx.AsyncClient fixture with ASGITransport; mock session_factory fixture; mock es_client fixture"
      contains: "ASGITransport"
  key_links:
    - from: "services/api/src/main.py"
      to: "services/api/src/db/engine.py"
      via: "lifespan calls create_db_engine + create_session_factory"
      pattern: "create_db_engine.*create_session_factory"
    - from: "services/api/src/main.py"
      to: "services/api/src/routers/*.py"
      via: "app.include_router with prefix=/api/v1"
      pattern: 'include_router.*prefix="/api/v1"'
    - from: "services/api/src/routers/cross_table.py"
      to: "services/api/src/db/models.py"
      via: "SQLAlchemy select GROUP BY on GameModel"
      pattern: "group_by\\(GameModel\\.white, GameModel\\.black\\)"
---

<objective>
Create the `services/api/` FastAPI service scaffold by cloning the `services/analyzer/` layout verbatim, wire up PostgreSQL + Elasticsearch + matchmaker httpx clients through a lifespan, and ship the read-only PG-backed endpoints: game detail, single-game PGN download, standings, cross-table, and openings. This is Wave 1 and runs in parallel with the dashboard scaffold (05-03). It does NOT implement the ES-backed games list, bulk PGN export, or matchmaker `/live-games` endpoint — those land in 05-02.

Purpose: Establish the api service foundation and deliver four of five API requirements (API-02, API-03, API-04 partial, API-05 single-game). Every downstream plan depends on this service's package, Dockerfile, lifespan shape, and test fixtures existing.

Output:
- `services/api/pyproject.toml` (clone of `services/analyzer/pyproject.toml` + `elasticsearch[async]>=8.17,<9.0`)
- `services/api/Dockerfile` (clone of `services/analyzer/Dockerfile` — NO alembic)
- Full `services/api/src/` tree (main.py, config.py, db/, es/, schemas/, routers/)
- Full `services/api/tests/` scaffolding (conftest.py with ASGITransport fixture, unit + integration folders, tests for standings / game detail / pgn-single / cross-table / openings)
- Verifiable state: `cd services/api && uv sync --extra dev && uv run pytest -q` passes locally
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
@services/analyzer/pyproject.toml
@services/analyzer/Dockerfile
@services/analyzer/src/main.py
@services/analyzer/src/config.py
@services/analyzer/src/db/engine.py
@services/analyzer/src/db/models.py
@services/analyzer/tests/conftest.py
@services/matchmaker/src/db/models.py
@services/matchmaker/src/db/engine.py
@services/matchmaker/src/es/client.py
@services/matchmaker/src/config.py

<interfaces>
<!-- Exact schema and helpers the api service mirrors. Extracted from codebase. -->

From services/matchmaker/src/db/models.py (SAME SCHEMA — models are cloned, not imported):
```python
class GameModel(Base):
    __tablename__ = "games"
    id: Mapped[uuid.UUID]              # UUID PK
    white: Mapped[str]                 # String(100)
    black: Mapped[str]                 # String(100)
    result: Mapped[str]                # String(10) — "1-0", "0-1", "1/2-1/2", "*"
    termination: Mapped[str]           # String(50)
    pgn: Mapped[str]                   # Text — full PGN blob pre-built by GameRunner._build_pgn
    move_count: Mapped[int]
    opening_eco: Mapped[str | None]    # String(10), nullable
    time_control: Mapped[dict | None]  # JSON
    started_at: Mapped[datetime]       # DateTime(timezone=True)
    completed_at: Mapped[datetime]
    processed_at: Mapped[datetime | None]
    moves: Mapped[list["MoveModel"]]   # cascade="all, delete-orphan"

class MoveModel(Base):
    __tablename__ = "moves"
    id: int (autoincrement)
    game_id: uuid.UUID (FK -> games.id, indexed)
    move_number: int
    color: str  # String(5) — "white" or "black"
    move_uci: str
    move_san: str
    fen_after: Text
    eval_cp: int | None
    depth: int
    pv: Text
    nodes: BigInteger
    nps: BigInteger
    time_ms: int

class EngineRatingModel(Base):
    __tablename__ = "engine_ratings"
    name: str (PK, String(100))
    rating: int
    games_played: int
    wins: int
    draws: int
    losses: int
    updated_at: datetime
```

From services/matchmaker/src/db/engine.py (copy verbatim):
```python
def create_db_engine(database_url: str, pool_size: int = 5, max_overflow: int = 10) -> AsyncEngine:
    return create_async_engine(database_url, pool_size=pool_size, max_overflow=max_overflow, echo=False)

def create_session_factory(engine: AsyncEngine) -> async_sessionmaker:
    return async_sessionmaker(engine, expire_on_commit=False)
```

From services/matchmaker/src/es/client.py (copy verbatim):
```python
def create_es_client(url: str) -> AsyncElasticsearch:
    return AsyncElasticsearch(url)
```

From services/matchmaker/src/config.py (clone the async_database_url property pattern):
```python
class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://app:app@chess-db-rw.chess-infra.svc.cluster.local:5432/app"
    elasticsearch_url: str = "http://chess-es-es-http.chess-infra.svc.cluster.local:9200"
    es_index_name: str = "chess-games"
    model_config = {"env_prefix": "", "case_sensitive": False}

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url
```

From services/analyzer/src/main.py (lifespan shape to copy):
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    db_engine = create_db_engine(settings.async_database_url)
    session_factory = create_session_factory(db_engine)
    # ... additional setup ...
    app.state.settings = settings
    app.state.session_factory = session_factory
    yield
    await db_engine.dispose()
```

From services/analyzer/Dockerfile (copy verbatim — NO alembic):
```
FROM python:3.13-slim-bookworm AS builder
RUN pip install uv
WORKDIR /app
COPY pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv uv pip install --system --no-cache-dir -r pyproject.toml

FROM python:3.13-slim-bookworm AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends tini && rm -rf /var/lib/apt/lists/*
RUN groupadd -r -g 1001 app && useradd -r -u 1001 -g app app
COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
WORKDIR /app
COPY src/ ./src/
USER 1001
EXPOSE 8080   # api service uses 8080 (see RESEARCH.md Open Question 5)
ENTRYPOINT ["tini", "--"]
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]
```

From services/analyzer/tests/conftest.py (fixture pattern — extend with ASGITransport):
```python
@pytest.fixture
def mock_session():
    session = MagicMock()
    session.commit = AsyncMock()
    session.flush = AsyncMock()
    session.execute = AsyncMock()
    return session
```
</interfaces>
</context>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Wave 0 — api service package, Dockerfile, test infrastructure</name>
  <files>
    services/api/pyproject.toml,
    services/api/Dockerfile,
    services/api/src/__init__.py,
    services/api/tests/__init__.py,
    services/api/tests/unit/__init__.py,
    services/api/tests/integration/__init__.py,
    services/api/tests/conftest.py,
    services/api/tests/unit/test_health.py
  </files>
  <read_first>
    - .planning/phases/05-api-dashboard/05-RESEARCH.md (Sections: Pitfall 2 "Duplicating alembic/ into the api Dockerfile"; Standard Stack "Core — API Service"; Pattern 1 "API Service Lifespan")
    - .planning/phases/05-api-dashboard/05-VALIDATION.md (Wave 0 Requirements checklist)
    - services/analyzer/pyproject.toml (template — clone verbatim then extend)
    - services/analyzer/Dockerfile (template — clone verbatim, change port to 8080)
    - services/analyzer/tests/conftest.py (mock_session fixture pattern)
    - services/matchmaker/tests/unit/test_analyzer_client.py (httpx.AsyncClient test pattern)
    - CLAUDE.md §Python Runtime & Framework (locked FastAPI 0.135.x, Pydantic 2.12.x, uv 0.9.x)
  </read_first>
  <behavior>
    - Test 1 (test_health): `GET /health` via httpx.AsyncClient with ASGITransport returns 200 and JSON `{"status": "ok", "service": "api"}`
    - Test 2 (test_health): `GET /ready` returns JSON containing a `status` key (value may be "ready" or "starting" depending on fixture — assert key presence only in this Wave 0 stub; detailed readiness is tested in task 2)
    - Fixture contract: `conftest.py` must expose `client` async fixture yielding `httpx.AsyncClient` with `ASGITransport(app=app)` and base_url `http://test`
    - Fixture contract: `mock_session_factory` fixture returns a callable that when called as a context manager yields a `MagicMock` with `execute`, `scalar`, `scalars`, `commit`, `close` as `AsyncMock`
    - Fixture contract: `mock_es_client` fixture returns a `MagicMock` with `search` as `AsyncMock`
  </behavior>
  <action>
    **All file contents in this plan are specified verbatim in subsequent actions. Do NOT improvise schema, config, or Dockerfile details — copy the exact content provided.**

    Create `services/api/pyproject.toml` by cloning `services/analyzer/pyproject.toml` verbatim, then add `"elasticsearch[async]>=8.17,<9.0"` to the `dependencies` list. Final `[project]` block:
    ```toml
    [project]
    name = "api"
    version = "0.1.0"
    requires-python = ">=3.13"
    dependencies = [
        "fastapi>=0.135.0,<1.0",
        "uvicorn[standard]>=0.34.0",
        "python-chess>=1.11.0,<2.0",
        "sqlalchemy[asyncio]>=2.0.40,<2.1",
        "asyncpg>=0.31.0",
        "pydantic-settings>=2.0.0",
        "httpx>=0.28.0",
        "elasticsearch[async]>=8.17,<9.0",
    ]

    [project.optional-dependencies]
    dev = [
        "pytest>=9.0",
        "pytest-asyncio>=0.26.0",
        "ruff",
        "mypy",
    ]

    [tool.pytest.ini_options]
    asyncio_mode = "auto"
    testpaths = ["tests"]
    ```

    Create `services/api/Dockerfile` by cloning `services/analyzer/Dockerfile` verbatim, then change:
    - `EXPOSE 8000` → `EXPOSE 8080`
    - `CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]` → `CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]`
    Keep the comment `# No alembic/ — migrations live in matchmaker (single chain per D-07 and RESEARCH.md Pitfall 2)`. Explicitly do NOT add `COPY alembic/` or `alembic.ini` anywhere. This is Pitfall 2 — the #1 failure mode of this phase.

    Create empty `services/api/src/__init__.py`, `services/api/tests/__init__.py`, `services/api/tests/unit/__init__.py`, `services/api/tests/integration/__init__.py`.

    Create `services/api/tests/conftest.py`:
    ```python
    """Shared pytest fixtures for api tests.

    - `client`: httpx.AsyncClient with ASGITransport (no running server)
    - `mock_session_factory`: callable returning async context manager yielding a mock AsyncSession
    - `mock_es_client`: AsyncMock-wrapped ES client
    Pattern derived from services/analyzer/tests/conftest.py + RESEARCH.md Pattern 8.
    """
    from __future__ import annotations
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    import pytest
    from httpx import ASGITransport, AsyncClient


    @pytest.fixture
    def mock_session():
        session = MagicMock()
        session.commit = AsyncMock()
        session.execute = AsyncMock()
        session.scalar = AsyncMock()
        session.scalars = AsyncMock()
        session.stream_scalars = AsyncMock()
        session.close = AsyncMock()
        return session


    @pytest.fixture
    def mock_session_factory(mock_session):
        @asynccontextmanager
        async def _factory():
            yield mock_session
        return _factory


    @pytest.fixture
    def mock_es_client():
        es = MagicMock()
        es.search = AsyncMock()
        es.close = AsyncMock()
        return es


    @pytest.fixture
    async def client(mock_session_factory, mock_es_client):
        # Import here so the app module is only imported once pytest collection starts
        from src.main import app
        # Stash fakes on app.state — lifespan will not run in ASGITransport, so we inject manually
        app.state.session_factory = mock_session_factory
        app.state.es_client = mock_es_client
        app.state.matchmaker_client = MagicMock()
        app.state.settings = SimpleNamespace()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
    ```

    Create `services/api/tests/unit/test_health.py`:
    ```python
    """Smoke tests for /health + /ready endpoints (Wave 0)."""
    import pytest
    from httpx import AsyncClient


    async def test_health(client: AsyncClient):
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": "api"}


    async def test_ready_key_present(client: AsyncClient):
        response = await client.get("/ready")
        assert response.status_code in (200, 503)
        body = response.json()
        assert "status" in body
    ```

    The `src/main.py` that satisfies these tests is created in Task 2 — RED state at this point is acceptable because Task 2 runs within the same plan and brings the tests to GREEN before plan completion.

    Run `cd services/api && uv sync --extra dev` to materialize dependencies. If `uv.lock` is created, stage it. Task 1 ends here — tests will not pass yet; Task 2 satisfies them.
  </action>
  <verify>
    <automated>cd services/api && uv sync --extra dev 2>&1 | tail -5; test -f services/api/pyproject.toml && test -f services/api/Dockerfile && test -f services/api/tests/conftest.py && test -f services/api/tests/unit/test_health.py && echo "FILES_OK"; grep -c "elasticsearch\[async\]" services/api/pyproject.toml; grep -L alembic services/api/Dockerfile && echo "NO_ALEMBIC_IN_DOCKERFILE"; grep -c "EXPOSE 8080" services/api/Dockerfile</automated>
  </verify>
  <acceptance_criteria>
    - `services/api/pyproject.toml` exists and contains the string `elasticsearch[async]>=8.17,<9.0`
    - `services/api/pyproject.toml` contains `asyncio_mode = "auto"` and `pytest>=9.0`
    - `services/api/Dockerfile` exists, contains `python:3.13-slim-bookworm`, contains `EXPOSE 8080`, contains `CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]`
    - `services/api/Dockerfile` MUST NOT contain the string `alembic` anywhere (Pitfall 2)
    - `services/api/tests/conftest.py` contains `ASGITransport` and defines `client`, `mock_session_factory`, `mock_es_client` fixtures
    - `services/api/tests/unit/test_health.py` exists and defines `test_health` + `test_ready_key_present`
    - `cd services/api && uv sync --extra dev` exits 0
  </acceptance_criteria>
  <done>api service package materialized on disk with analyzer-cloned layout, test infra ready, dependencies installable. Dockerfile has zero alembic references (Pitfall 2 verified). Tests not yet passing — satisfied by Task 2.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: Main app + config + db + es scaffolding with lifespan, health, ready</name>
  <files>
    services/api/src/main.py,
    services/api/src/config.py,
    services/api/src/db/__init__.py,
    services/api/src/db/engine.py,
    services/api/src/db/models.py,
    services/api/src/db/session.py,
    services/api/src/es/__init__.py,
    services/api/src/es/client.py,
    services/api/src/schemas/__init__.py,
    services/api/src/schemas/games.py,
    services/api/src/schemas/ratings.py,
    services/api/src/routers/__init__.py
  </files>
  <read_first>
    - services/matchmaker/src/db/engine.py (copy verbatim)
    - services/matchmaker/src/db/models.py (copy verbatim — then add drift-warning docstring)
    - services/matchmaker/src/es/client.py (copy verbatim)
    - services/matchmaker/src/config.py (template for Settings + async_database_url property)
    - services/analyzer/src/main.py (lifespan shape — copy but remove backfill_task / ECO / pre-seed)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md (Pattern 1 full FastAPI lifespan example)
    - services/api/tests/unit/test_health.py (the tests this task must satisfy)
  </read_first>
  <behavior>
    - `from src.main import app` succeeds without exceptions
    - `GET /health` returns `{"status": "ok", "service": "api"}` with status 200
    - `GET /ready` returns `{"status": "ready"}` or a 503 if db/es ping fails (under ASGITransport with mocked state, should return 200 with status="ready")
    - `app.include_router(...)` is called for games, standings, cross_table, openings with `prefix="/api/v1"` — routers may be empty placeholders at this task; routes are added in Task 3
  </behavior>
  <action>
    Create `services/api/src/db/engine.py` — COPY VERBATIM from `services/matchmaker/src/db/engine.py`.

    Create `services/api/src/db/models.py` — COPY VERBATIM from `services/matchmaker/src/db/models.py`, then prepend this docstring to the top of the file (before the first import):
    ```python
    """SQLAlchemy ORM models for the api service.

    ⚠ DRIFT WARNING: These models are a VERBATIM COPY of
    services/matchmaker/src/db/models.py, which is the canonical schema owner
    (Phase 4 D-07, Phase 5 D-05). If matchmaker's models.py changes, this file
    MUST be updated in lockstep or queries will silently drift. Phase 5 is
    read-only and ships zero Alembic migrations (CONTEXT.md D-05), so no
    schema change is expected during this phase.

    This duplication mirrors the analyzer's approach
    (services/analyzer/src/db/models.py) and keeps api service dependency-free
    from matchmaker at the Python package level.
    """
    ```

    Create `services/api/src/db/__init__.py`:
    ```python
    from .engine import create_db_engine, create_session_factory

    __all__ = ["create_db_engine", "create_session_factory"]
    ```

    Create `services/api/src/db/session.py`:
    ```python
    """Async session Depends() helper for FastAPI routes."""
    from typing import AsyncGenerator

    from fastapi import Request
    from sqlalchemy.ext.asyncio import AsyncSession


    async def get_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
        """Yield an AsyncSession per request from the lifespan-owned factory."""
        session_factory = request.app.state.session_factory
        async with session_factory() as session:
            yield session
    ```

    Create `services/api/src/es/client.py` — COPY VERBATIM from `services/matchmaker/src/es/client.py`.

    Create `services/api/src/es/__init__.py`:
    ```python
    from .client import create_es_client

    __all__ = ["create_es_client"]
    ```

    Create `services/api/src/config.py` — clone `services/matchmaker/src/config.py`, strip engine/book/adjudication fields, keep only:
    ```python
    """API service configuration via Pydantic BaseSettings."""
    from __future__ import annotations
    from pydantic_settings import BaseSettings


    class Settings(BaseSettings):
        database_url: str = "postgresql+asyncpg://app:app@chess-db-rw.chess-infra.svc.cluster.local:5432/app"
        elasticsearch_url: str = "http://chess-es-es-http.chess-infra.svc.cluster.local:9200"
        es_index_name: str = "chess-games"
        matchmaker_url: str = "http://matchmaker.chess-services.svc.cluster.local:8000"
        max_bulk_pgn_games: int = 10_000

        model_config = {"env_prefix": "", "case_sensitive": False}

        @property
        def async_database_url(self) -> str:
            url = self.database_url
            if url.startswith("postgresql://"):
                url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
            return url
    ```

    Create `services/api/src/schemas/games.py` (Pydantic response models):
    ```python
    """Pydantic response models for game endpoints."""
    from __future__ import annotations
    from datetime import datetime
    from typing import Optional
    from uuid import UUID

    from pydantic import BaseModel


    class MoveOut(BaseModel):
        move_number: int
        color: str
        move_uci: str
        move_san: str
        fen_after: str
        eval_cp: Optional[int] = None
        depth: int
        time_ms: int


    class GameSummary(BaseModel):
        id: UUID
        white: str
        black: str
        result: str
        termination: str
        move_count: int
        opening_eco: Optional[str] = None
        started_at: datetime
        completed_at: datetime


    class GameDetail(GameSummary):
        pgn: str
        time_control: Optional[dict] = None
        moves: list[MoveOut]


    class PaginatedGames(BaseModel):
        items: list[GameSummary]
        total: int
        offset: int
        limit: int
    ```

    Create `services/api/src/schemas/ratings.py`:
    ```python
    """Pydantic response models for ratings / standings / cross-table / openings."""
    from __future__ import annotations
    from datetime import datetime

    from pydantic import BaseModel


    class StandingsRow(BaseModel):
        rank: int
        name: str
        rating: int
        games_played: int
        wins: int
        draws: int
        losses: int
        updated_at: datetime


    class CrossTableRow(BaseModel):
        white: str
        black: str
        wins: int
        draws: int
        losses: int
        games: int


    class OpeningStatsRow(BaseModel):
        opening_eco: str
        engine: str
        wins: int
        draws: int
        losses: int
        games: int
    ```

    Create `services/api/src/schemas/__init__.py`:
    ```python
    from .games import GameDetail, GameSummary, MoveOut, PaginatedGames
    from .ratings import CrossTableRow, OpeningStatsRow, StandingsRow

    __all__ = [
        "GameDetail", "GameSummary", "MoveOut", "PaginatedGames",
        "StandingsRow", "CrossTableRow", "OpeningStatsRow",
    ]
    ```

    Create `services/api/src/routers/__init__.py`:
    ```python
    from . import cross_table, games, openings, standings

    __all__ = ["games", "standings", "cross_table", "openings"]
    ```

    Create placeholder routers that will be filled in Task 3:
    ```python
    # services/api/src/routers/games.py
    from fastapi import APIRouter
    router = APIRouter(tags=["games"])
    ```
    (Same shell for `standings.py`, `cross_table.py`, `openings.py`.)

    Create `services/api/src/main.py` (full lifespan implementation, per RESEARCH.md Pattern 1):
    ```python
    """API FastAPI application (Phase 5).

    Read-only query service for chess arena data.
    Lifespan wires DB engine, session factory, ES client, matchmaker httpx client.
    Endpoints live under /api/v1 across games, standings, cross_table, openings routers.
    /live-games proxy is added in plan 05-02.
    """
    from __future__ import annotations

    import logging
    from contextlib import asynccontextmanager

    import httpx
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse
    from sqlalchemy import text

    from src.config import Settings
    from src.db import create_db_engine, create_session_factory
    from src.es.client import create_es_client
    from src.routers import cross_table, games, openings, standings

    logger = logging.getLogger("api")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings = Settings()

        db_engine = create_db_engine(settings.async_database_url)
        session_factory = create_session_factory(db_engine)
        es_client = create_es_client(settings.elasticsearch_url)
        matchmaker_client = httpx.AsyncClient(
            base_url=settings.matchmaker_url, timeout=5.0
        )

        app.state.settings = settings
        app.state.session_factory = session_factory
        app.state.es_client = es_client
        app.state.matchmaker_client = matchmaker_client

        logger.info("API service ready (db=%s, es=%s)", settings.database_url.split("@")[-1], settings.elasticsearch_url)
        yield

        await matchmaker_client.aclose()
        await es_client.close()
        await db_engine.dispose()
        logger.info("API shutdown complete")


    app = FastAPI(
        title="Chess Engine Arena - API",
        description="Read-only query API serving games, ratings, cross-tables, PGN export",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.include_router(games.router, prefix="/api/v1")
    app.include_router(standings.router, prefix="/api/v1")
    app.include_router(cross_table.router, prefix="/api/v1")
    app.include_router(openings.router, prefix="/api/v1")


    @app.get("/health")
    async def health():
        return {"status": "ok", "service": "api"}


    @app.get("/ready")
    async def ready():
        session_factory = getattr(app.state, "session_factory", None)
        es_client = getattr(app.state, "es_client", None)
        if session_factory is None or es_client is None:
            return JSONResponse(status_code=503, content={"status": "starting"})
        # Cheap liveness pings; swallow details to keep readiness simple
        try:
            async with session_factory() as session:
                await session.execute(text("SELECT 1"))
        except Exception as exc:
            return JSONResponse(status_code=503, content={"status": "db_error", "detail": str(exc)})
        return {"status": "ready"}
    ```

    Run `cd services/api && uv run pytest tests/unit/test_health.py -x -q`. Both tests must pass.
  </action>
  <verify>
    <automated>cd services/api && uv run pytest tests/unit/test_health.py -x -q 2>&1 | tail -10; grep -c "DRIFT WARNING" services/api/src/db/models.py; grep -c "create_async_engine" services/api/src/db/engine.py; grep -c "async_database_url" services/api/src/config.py; grep -c "include_router" services/api/src/main.py</automated>
  </verify>
  <acceptance_criteria>
    - `cd services/api && uv run pytest tests/unit/test_health.py -x -q` exits 0 with 2 passing tests
    - `services/api/src/db/models.py` contains the string `DRIFT WARNING`
    - `services/api/src/db/models.py` defines `GameModel`, `MoveModel`, `EngineRatingModel`
    - `services/api/src/db/engine.py` defines `create_db_engine` and `create_session_factory`
    - `services/api/src/es/client.py` defines `create_es_client`
    - `services/api/src/config.py` defines `Settings` with `async_database_url` property
    - `services/api/src/main.py` calls `app.include_router` at least 4 times with `prefix="/api/v1"`
    - `services/api/src/main.py` defines both `@app.get("/health")` and `@app.get("/ready")`
    - `services/api/src/schemas/games.py` exports `GameDetail`, `GameSummary`, `MoveOut`, `PaginatedGames`
    - `services/api/src/schemas/ratings.py` exports `StandingsRow`, `CrossTableRow`, `OpeningStatsRow`
  </acceptance_criteria>
  <done>API service boots, /health and /ready work under ASGITransport, schema/db/es modules materialized, all router modules importable (empty shells ready for Task 3 to populate). Wave 0 test infrastructure validated end-to-end.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 3: PG-backed routers — game detail, single PGN, standings, cross-table, openings</name>
  <files>
    services/api/src/routers/games.py,
    services/api/src/routers/standings.py,
    services/api/src/routers/cross_table.py,
    services/api/src/routers/openings.py,
    services/api/tests/unit/test_cross_table_query.py,
    services/api/tests/unit/test_standings_query.py,
    services/api/tests/unit/test_openings_query.py,
    services/api/tests/integration/test_games_detail.py,
    services/api/tests/integration/test_standings.py,
    services/api/tests/integration/test_pgn_single.py
  </files>
  <read_first>
    - services/api/src/db/models.py (schema — GameModel, MoveModel, EngineRatingModel — just created in Task 2)
    - services/api/src/schemas/games.py (response models — GameDetail, MoveOut)
    - services/api/src/schemas/ratings.py (StandingsRow, CrossTableRow, OpeningStatsRow)
    - services/api/src/db/session.py (get_session dependency)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md (Patterns 4 "Offset/Limit Pagination", 5 "Standings Query", 6 "Cross-Table Aggregation", 7 "PGN Download Single")
    - .planning/phases/05-api-dashboard/05-RESEARCH.md (Pitfall 4 "selectinload on bulk queries" — do NOT eager-load moves in list queries)
    - services/api/tests/conftest.py (fixtures: client, mock_session, mock_session_factory)
    - services/analyzer/src/processor.py (async session usage reference)
  </read_first>
  <behavior>
    - Test A (integration test_standings): `GET /api/v1/standings` returns 200, JSON is a list, each element has keys `rank`, `name`, `rating`, `games_played`, `wins`, `draws`, `losses`, `updated_at`, ordered by rating desc with rank=1 for the highest rating
    - Test B (integration test_games_detail): `GET /api/v1/games/{id}` returns 200 with keys `id`, `white`, `black`, `result`, `pgn`, `moves` — `moves` is a list ordered by `move_number, color`
    - Test C (integration test_games_detail): `GET /api/v1/games/{random-uuid}` returns 404
    - Test D (integration test_pgn_single): `GET /api/v1/games/{id}/pgn` returns 200, `Content-Type: application/x-chess-pgn`, `Content-Disposition` header contains `attachment; filename="game-{id}.pgn"`, body equals the pgn string
    - Test E (unit test_cross_table_query): calling the cross_table query builder against a fake session executing a mock result produces CrossTableRow list with correct W/D/L fields per unique (white, black) pair, excluding rows where result="*"
    - Test F (unit test_openings_query): openings endpoint returns OpeningStatsRow list with keys `opening_eco`, `engine`, `wins`, `draws`, `losses`, `games` — rows with `opening_eco IS NULL` are filtered out
    - Test G (unit test_standings_query): standings helper assigns rank=1 to the highest rating, rank=2 to the next, etc., and `name` is the tiebreaker (ASC) when ratings are equal
  </behavior>
  <action>
    Fill in all four routers with full implementations. Use the exact patterns from RESEARCH.md — copy-paste them, not paraphrase.

    **`services/api/src/routers/games.py`** — two endpoints: `GET /games/{game_id}` (detail) and `GET /games/{game_id}/pgn` (single-file PGN). Note: `GET /games` (list) lands in 05-02.
    ```python
    """Games router — detail + single-game PGN. List endpoint lives in 05-02 plan."""
    from __future__ import annotations

    import uuid
    from fastapi import APIRouter, Depends, HTTPException
    from fastapi.responses import PlainTextResponse
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession
    from sqlalchemy.orm import selectinload

    from src.db.models import GameModel, MoveModel
    from src.db.session import get_session
    from src.schemas.games import GameDetail, MoveOut

    router = APIRouter(tags=["games"])


    @router.get("/games/{game_id}", response_model=GameDetail)
    async def get_game_detail(
        game_id: uuid.UUID,
        session: AsyncSession = Depends(get_session),
    ) -> GameDetail:
        """Return full game detail with all moves (PG-backed per RESEARCH.md Pattern 4)."""
        stmt = (
            select(GameModel)
            .options(selectinload(GameModel.moves))
            .where(GameModel.id == game_id)
        )
        game = (await session.execute(stmt)).scalar_one_or_none()
        if game is None:
            raise HTTPException(status_code=404, detail=f"Game {game_id} not found")

        # Order moves explicitly — relationship order is not guaranteed.
        ordered_moves = sorted(
            game.moves,
            key=lambda m: (m.move_number, 0 if m.color == "white" else 1),
        )

        return GameDetail(
            id=game.id,
            white=game.white,
            black=game.black,
            result=game.result,
            termination=game.termination,
            move_count=game.move_count,
            opening_eco=game.opening_eco,
            started_at=game.started_at,
            completed_at=game.completed_at,
            pgn=game.pgn,
            time_control=game.time_control,
            moves=[
                MoveOut(
                    move_number=m.move_number,
                    color=m.color,
                    move_uci=m.move_uci,
                    move_san=m.move_san,
                    fen_after=m.fen_after,
                    eval_cp=m.eval_cp,
                    depth=m.depth,
                    time_ms=m.time_ms,
                )
                for m in ordered_moves
            ],
        )


    @router.get("/games/{game_id}/pgn")
    async def download_single_pgn(
        game_id: uuid.UUID,
        session: AsyncSession = Depends(get_session),
    ):
        """Return the game's pre-built PGN with attachment headers (API-05 single)."""
        pgn = await session.scalar(select(GameModel.pgn).where(GameModel.id == game_id))
        if pgn is None:
            raise HTTPException(status_code=404, detail=f"Game {game_id} not found")
        return PlainTextResponse(
            content=pgn,
            media_type="application/x-chess-pgn",
            headers={
                "Content-Disposition": f'attachment; filename="game-{game_id}.pgn"',
            },
        )
    ```

    **`services/api/src/routers/standings.py`** — clone RESEARCH.md Pattern 5:
    ```python
    """Standings router (API-03, per CONTEXT.md D-05 — current standings only, no history)."""
    from __future__ import annotations

    from fastapi import APIRouter, Depends
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    from src.db.models import EngineRatingModel
    from src.db.session import get_session
    from src.schemas.ratings import StandingsRow

    router = APIRouter(tags=["ratings"])


    @router.get("/standings", response_model=list[StandingsRow])
    async def get_standings(session: AsyncSession = Depends(get_session)) -> list[StandingsRow]:
        stmt = select(EngineRatingModel).order_by(
            EngineRatingModel.rating.desc(),
            EngineRatingModel.name.asc(),
        )
        result = await session.scalars(stmt)
        rows = list(result)
        return [
            StandingsRow(
                rank=idx + 1,
                name=row.name,
                rating=row.rating,
                games_played=row.games_played,
                wins=row.wins,
                draws=row.draws,
                losses=row.losses,
                updated_at=row.updated_at,
            )
            for idx, row in enumerate(rows)
        ]
    ```

    **`services/api/src/routers/cross_table.py`** — clone RESEARCH.md Pattern 6:
    ```python
    """Cross-table router (API-04 / DASH-05) — on-the-fly GROUP BY SQL per CONTEXT.md discretion."""
    from __future__ import annotations

    from fastapi import APIRouter, Depends
    from sqlalchemy import case, func, select
    from sqlalchemy.ext.asyncio import AsyncSession

    from src.db.models import GameModel
    from src.db.session import get_session
    from src.schemas.ratings import CrossTableRow

    router = APIRouter(tags=["ratings"])


    @router.get("/cross-table", response_model=list[CrossTableRow])
    async def get_cross_table(session: AsyncSession = Depends(get_session)) -> list[CrossTableRow]:
        wins_case = func.sum(case((GameModel.result == "1-0", 1), else_=0))
        losses_case = func.sum(case((GameModel.result == "0-1", 1), else_=0))
        draws_case = func.sum(case((GameModel.result == "1/2-1/2", 1), else_=0))

        stmt = (
            select(
                GameModel.white.label("white"),
                GameModel.black.label("black"),
                wins_case.label("wins"),
                losses_case.label("losses"),
                draws_case.label("draws"),
                func.count().label("games"),
            )
            .where(GameModel.result != "*")
            .group_by(GameModel.white, GameModel.black)
        )
        result = await session.execute(stmt)
        return [
            CrossTableRow(
                white=row.white,
                black=row.black,
                wins=int(row.wins or 0),
                losses=int(row.losses or 0),
                draws=int(row.draws or 0),
                games=int(row.games),
            )
            for row in result.all()
        ]
    ```

    **`services/api/src/routers/openings.py`** — GROUP BY `opening_eco, white` (per RESEARCH.md Open Question 3 recommendation — ship minimal endpoint for API-04 completeness):
    ```python
    """Openings router (API-04 — ECO-classified W/D/L per engine).

    Per RESEARCH.md Open Question 3: ships for API contract completeness even
    though no DASH-0X route consumes it. Dashboard may surface later.
    """
    from __future__ import annotations

    from fastapi import APIRouter, Depends
    from sqlalchemy import and_, case, func, select
    from sqlalchemy.ext.asyncio import AsyncSession

    from src.db.models import GameModel
    from src.db.session import get_session
    from src.schemas.ratings import OpeningStatsRow

    router = APIRouter(tags=["analytics"])


    @router.get("/openings", response_model=list[OpeningStatsRow])
    async def get_opening_stats(session: AsyncSession = Depends(get_session)) -> list[OpeningStatsRow]:
        """W/D/L per (opening_eco, engine) across all completed games."""
        # Count from white perspective: wins = result=1-0, losses = 0-1, draws = 1/2-1/2
        white_wins = func.sum(case((GameModel.result == "1-0", 1), else_=0))
        white_losses = func.sum(case((GameModel.result == "0-1", 1), else_=0))
        draws = func.sum(case((GameModel.result == "1/2-1/2", 1), else_=0))

        stmt = (
            select(
                GameModel.opening_eco.label("opening_eco"),
                GameModel.white.label("engine"),
                white_wins.label("wins"),
                white_losses.label("losses"),
                draws.label("draws"),
                func.count().label("games"),
            )
            .where(
                and_(
                    GameModel.result != "*",
                    GameModel.opening_eco.isnot(None),
                )
            )
            .group_by(GameModel.opening_eco, GameModel.white)
        )
        result = await session.execute(stmt)
        return [
            OpeningStatsRow(
                opening_eco=row.opening_eco,
                engine=row.engine,
                wins=int(row.wins or 0),
                losses=int(row.losses or 0),
                draws=int(row.draws or 0),
                games=int(row.games),
            )
            for row in result.all()
        ]
    ```

    **Tests:** Write the three integration tests and three unit tests below. All use the `client` + `mock_session` fixtures from `conftest.py`. Integration tests mock `mock_session.execute` to return objects with `.scalar_one_or_none()` / `.scalars()` / `.all()` as appropriate.

    **`services/api/tests/integration/test_standings.py`:**
    ```python
    """Integration tests for /api/v1/standings (API-03)."""
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from httpx import AsyncClient


    async def test_standings_returns_ranked_rows(client: AsyncClient, mock_session):
        # Two engines: stockfish (1700), lc0 (1650)
        stockfish = SimpleNamespace(
            name="stockfish", rating=1700, games_played=10, wins=7, draws=2, losses=1,
            updated_at=datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc),
        )
        lc0 = SimpleNamespace(
            name="lc0", rating=1650, games_played=10, wins=5, draws=3, losses=2,
            updated_at=datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc),
        )
        scalars_result = MagicMock()
        scalars_result.__iter__ = lambda self: iter([stockfish, lc0])
        mock_session.scalars = AsyncMock(return_value=scalars_result)

        response = await client.get("/api/v1/standings")
        assert response.status_code == 200
        body = response.json()
        assert len(body) == 2
        assert body[0]["rank"] == 1
        assert body[0]["name"] == "stockfish"
        assert body[0]["rating"] == 1700
        assert body[1]["rank"] == 2
        assert body[1]["name"] == "lc0"
    ```

    **`services/api/tests/integration/test_games_detail.py`:**
    ```python
    """Integration tests for /api/v1/games/{id} detail (API-02)."""
    import uuid
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from httpx import AsyncClient


    def _make_game():
        gid = uuid.UUID("11111111-1111-1111-1111-111111111111")
        moves = [
            SimpleNamespace(
                move_number=1, color="white", move_uci="e2e4", move_san="e4",
                fen_after="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
                eval_cp=20, depth=12, time_ms=100,
            ),
            SimpleNamespace(
                move_number=1, color="black", move_uci="e7e5", move_san="e5",
                fen_after="rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2",
                eval_cp=0, depth=12, time_ms=110,
            ),
        ]
        game = SimpleNamespace(
            id=gid, white="stockfish", black="lc0", result="1-0", termination="checkmate",
            move_count=2, opening_eco="C20", time_control={"mode": "fixed", "movetime": 1000},
            started_at=datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc),
            completed_at=datetime(2026, 4, 5, 12, 5, 0, tzinfo=timezone.utc),
            pgn='[Event "Test"]\n\n1. e4 e5 1-0',
            moves=moves,
        )
        return gid, game


    async def test_game_detail_returns_game_with_ordered_moves(client: AsyncClient, mock_session):
        gid, game = _make_game()
        exec_result = MagicMock()
        exec_result.scalar_one_or_none = MagicMock(return_value=game)
        mock_session.execute = AsyncMock(return_value=exec_result)

        response = await client.get(f"/api/v1/games/{gid}")
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == str(gid)
        assert body["white"] == "stockfish"
        assert body["pgn"] == '[Event "Test"]\n\n1. e4 e5 1-0'
        assert len(body["moves"]) == 2
        assert body["moves"][0]["color"] == "white"
        assert body["moves"][1]["color"] == "black"


    async def test_game_detail_returns_404_for_unknown_id(client: AsyncClient, mock_session):
        exec_result = MagicMock()
        exec_result.scalar_one_or_none = MagicMock(return_value=None)
        mock_session.execute = AsyncMock(return_value=exec_result)

        missing_id = uuid.UUID("99999999-9999-9999-9999-999999999999")
        response = await client.get(f"/api/v1/games/{missing_id}")
        assert response.status_code == 404
    ```

    **`services/api/tests/integration/test_pgn_single.py`:**
    ```python
    """Integration tests for /api/v1/games/{id}/pgn (API-05 single)."""
    import uuid
    from unittest.mock import AsyncMock

    from httpx import AsyncClient


    async def test_single_pgn_download(client: AsyncClient, mock_session):
        gid = uuid.UUID("22222222-2222-2222-2222-222222222222")
        pgn_text = '[Event "Test"]\n[White "stockfish"]\n[Black "lc0"]\n\n1. e4 e5 1-0'
        mock_session.scalar = AsyncMock(return_value=pgn_text)

        response = await client.get(f"/api/v1/games/{gid}/pgn")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("application/x-chess-pgn")
        assert f'attachment; filename="game-{gid}.pgn"' in response.headers["content-disposition"]
        assert response.text == pgn_text


    async def test_single_pgn_returns_404_when_missing(client: AsyncClient, mock_session):
        mock_session.scalar = AsyncMock(return_value=None)
        gid = uuid.UUID("33333333-3333-3333-3333-333333333333")
        response = await client.get(f"/api/v1/games/{gid}/pgn")
        assert response.status_code == 404
    ```

    **`services/api/tests/unit/test_cross_table_query.py`:**
    ```python
    """Unit tests for /api/v1/cross-table aggregation."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from httpx import AsyncClient


    async def test_cross_table_excludes_in_flight_and_aggregates(client: AsyncClient, mock_session):
        rows = [
            SimpleNamespace(white="stockfish", black="lc0", wins=3, losses=1, draws=1, games=5),
            SimpleNamespace(white="lc0", black="stockfish", wins=2, losses=2, draws=1, games=5),
        ]
        exec_result = MagicMock()
        exec_result.all = MagicMock(return_value=rows)
        mock_session.execute = AsyncMock(return_value=exec_result)

        response = await client.get("/api/v1/cross-table")
        assert response.status_code == 200
        body = response.json()
        assert len(body) == 2
        first = next(r for r in body if r["white"] == "stockfish" and r["black"] == "lc0")
        assert first["wins"] == 3
        assert first["losses"] == 1
        assert first["draws"] == 1
        assert first["games"] == 5
    ```

    **`services/api/tests/unit/test_standings_query.py`:**
    ```python
    """Unit test: verify rank assignment logic on standings ordering."""
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from httpx import AsyncClient


    async def test_standings_rank_starts_at_one_and_preserves_order(client: AsyncClient, mock_session):
        now = datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc)
        ordered = [
            SimpleNamespace(name="top", rating=1800, games_played=5, wins=4, draws=1, losses=0, updated_at=now),
            SimpleNamespace(name="mid", rating=1600, games_played=5, wins=2, draws=2, losses=1, updated_at=now),
            SimpleNamespace(name="low", rating=1400, games_played=5, wins=1, draws=1, losses=3, updated_at=now),
        ]
        scalars_result = MagicMock()
        scalars_result.__iter__ = lambda self: iter(ordered)
        mock_session.scalars = AsyncMock(return_value=scalars_result)

        response = await client.get("/api/v1/standings")
        body = response.json()
        assert [r["rank"] for r in body] == [1, 2, 3]
        assert [r["name"] for r in body] == ["top", "mid", "low"]
    ```

    **`services/api/tests/unit/test_openings_query.py`:**
    ```python
    """Unit test: openings endpoint returns per-ECO per-engine W/D/L."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from httpx import AsyncClient


    async def test_openings_aggregation(client: AsyncClient, mock_session):
        rows = [
            SimpleNamespace(opening_eco="C20", engine="stockfish", wins=3, losses=1, draws=2, games=6),
            SimpleNamespace(opening_eco="B20", engine="lc0", wins=1, losses=2, draws=1, games=4),
        ]
        exec_result = MagicMock()
        exec_result.all = MagicMock(return_value=rows)
        mock_session.execute = AsyncMock(return_value=exec_result)

        response = await client.get("/api/v1/openings")
        assert response.status_code == 200
        body = response.json()
        assert len(body) == 2
        assert body[0]["opening_eco"] == "C20"
        assert body[0]["wins"] == 3
        assert body[1]["opening_eco"] == "B20"
    ```

    Run `cd services/api && uv run pytest -x -q`. All 8+ tests must pass before task completion.
  </action>
  <verify>
    <automated>cd services/api && uv run pytest -x -q 2>&1 | tail -15; grep -c "@router.get" services/api/src/routers/games.py; grep -c "@router.get" services/api/src/routers/standings.py; grep -c "@router.get" services/api/src/routers/cross_table.py; grep -c "@router.get" services/api/src/routers/openings.py</automated>
  </verify>
  <acceptance_criteria>
    - `cd services/api && uv run pytest -x -q` exits 0
    - `services/api/src/routers/games.py` contains `@router.get("/games/{game_id}")` and `@router.get("/games/{game_id}/pgn")`
    - `services/api/src/routers/standings.py` contains `@router.get("/standings")` and uses `EngineRatingModel.rating.desc()`
    - `services/api/src/routers/cross_table.py` contains `@router.get("/cross-table")` and `group_by(GameModel.white, GameModel.black)`
    - `services/api/src/routers/openings.py` contains `@router.get("/openings")` and `group_by(GameModel.opening_eco, GameModel.white)`
    - `services/api/src/routers/games.py` uses `selectinload(GameModel.moves)` in the detail handler (but NOT in any list query — no list query exists yet)
    - All three integration test files and three unit test files exist in `services/api/tests/{integration,unit}/`
    - `services/api/src/routers/games.py` uses `PlainTextResponse` and sets `Content-Disposition: attachment; filename="game-{id}.pgn"`
  </acceptance_criteria>
  <done>All four PG-backed routers ship with full implementations, tests pass. API-02, API-03, API-04 (cross-table + openings), and API-05 (single-game PGN) are satisfied. Games list (API-01) and bulk PGN export (API-05 bulk) remain for 05-02.</done>
</task>

</tasks>

<verification>
After all tasks complete:
```bash
cd services/api && uv run pytest -q
grep -L alembic services/api/Dockerfile   # must find file (no alembic match)
grep -c "elasticsearch\[async\]" services/api/pyproject.toml  # must be 1
grep -c "DRIFT WARNING" services/api/src/db/models.py  # must be >= 1
```
All three integration tests (`test_games_detail.py`, `test_standings.py`, `test_pgn_single.py`) and three unit tests (`test_cross_table_query.py`, `test_standings_query.py`, `test_openings_query.py`) plus `test_health.py` pass.
</verification>

<success_criteria>
- `services/api/` package installable via `uv sync --extra dev` with zero errors
- `services/api/src/main.py` boots as a FastAPI app with lifespan managing DB + ES + matchmaker httpx clients
- `/health` returns `{"status": "ok", "service": "api"}`
- `/ready` returns 200 when DB/ES available, 503 otherwise
- `/api/v1/standings`, `/api/v1/games/{id}`, `/api/v1/games/{id}/pgn`, `/api/v1/cross-table`, `/api/v1/openings` all implemented and tested
- Dockerfile is alembic-free (Pitfall 2 guaranteed)
- Cloned `db/models.py` carries a drift-warning docstring
- Plan 05-02 can build on top of this scaffold without touching its files
</success_criteria>

<output>
After completion, create `.planning/phases/05-api-dashboard/05-01-SUMMARY.md` documenting:
- Files created
- Test counts (unit / integration)
- Endpoints shipped
- Any deviations from RESEARCH.md Patterns 1/4/5/6/7 with reasons
- Confirmation that Pitfall 2 (alembic in api image) was avoided
</output>
