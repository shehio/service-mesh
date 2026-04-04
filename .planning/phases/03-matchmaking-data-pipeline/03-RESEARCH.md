# Phase 3: Matchmaking & Data Pipeline - Research

**Researched:** 2026-04-04
**Domain:** Async Python microservice orchestration, PostgreSQL persistence, Elasticsearch indexing, chess domain (opening books, tablebases)
**Confidence:** HIGH

## Summary

Phase 3 transforms the game-manager's single-game sequential loop into a concurrent matchmaker that pairs engines from a pool, persists every game to PostgreSQL (normalized schema with game-level and move-level data), and asynchronously syncs game summaries to Elasticsearch. It also integrates Polyglot opening books and Syzygy 5-piece endgame tablebases.

The existing game-manager code (GameRunner, AdjudicationEngine, Pydantic models) is well-structured and directly reusable as internal modules. The matchmaker service replaces game-manager in Skaffold/Helm, adding SQLAlchemy async + asyncpg for persistence, elasticsearch-py async for indexing, and an engine pool with asyncio concurrency. The chess-common Helm library chart needs volume mount support for Syzygy tablebases, and the k3d bootstrap script needs a `--volume` flag to map host tablebase directory into nodes.

The primary technical challenges are: (1) correctly managing concurrent asyncio game tasks with an engine pool that prevents double-booking, (2) transactional batch persistence of game + moves in a single PG transaction, (3) reliable async ES sync with in-memory queue and retry, and (4) updating the k3d cluster creation to support hostPath volumes for tablebases.

**Primary recommendation:** Build the matchmaker as a new service that imports game-manager modules directly (GameRunner, AdjudicationEngine, models), adds SQLAlchemy async models and Alembic migrations, uses asyncio.Queue for ES sync, and manages engine concurrency via an asyncio-based pool with Lock-protected state.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** Matchmaker is a new service that subsumes game-manager. Game-manager's game loop logic (GameRunner, AdjudicationEngine) becomes an internal library/module. No separate game-manager pod.
- **D-02:** Multiple concurrent games via asyncio tasks. Each engine pod handles one game at a time, but different pairs play simultaneously. Concurrent games = floor(available_engines / 2).
- **D-03:** Engine pool with busy/free tracking. Registry of engine endpoints with current state. Only free engines are paired.
- **D-04:** Round-robin pairing (MATCH-02) with color alternation (MATCH-03). Track pairing history for fairness.
- **D-05:** Normalized schema: `games` table (id UUID PK, white VARCHAR, black VARCHAR, result VARCHAR, termination VARCHAR, pgn TEXT, move_count INT, opening_eco VARCHAR, time_control JSONB, started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ) + `moves` table (id SERIAL PK, game_id UUID FK, move_number INT, color VARCHAR, move_uci VARCHAR, move_san VARCHAR, fen_after TEXT, eval_cp INT, depth INT, pv TEXT, nodes BIGINT, nps BIGINT, time_ms INT).
- **D-06:** Persist on game completion -- batch insert game row + all move rows in single transaction. In-progress state in memory. Lost games on crash acceptable for v1.
- **D-07:** Matchmaker connects to PostgreSQL directly using SQLAlchemy async + asyncpg. No separate game-recorder service. Alembic for migrations.
- **D-08:** Background async worker within matchmaker process for ES sync. After writing to PG, enqueue async task to index in ES. In-memory queue with retry.
- **D-09:** ES index contains game-level fields only (game ID, white/black, result, termination, move count, ECO, date, avg eval). Per-move data stays in PG.
- **D-10:** Polyglot .bin opening book parsed at startup using chess.polyglot.open_reader(). Random opening line (configurable depth 4-8 half-moves). Book mounted as K8s ConfigMap or volume.
- **D-11:** Syzygy 5-piece tablebases (~1GB) on host, mounted into engine pods via K8s hostPath. UCI SyzygyPath set in engine Helm values.

### Claude's Discretion
- SQLAlchemy model class design and relationship definitions
- Alembic migration file structure
- Elasticsearch index mapping specifics (analyzers, field types)
- Async queue implementation details for ES sync
- Polyglot book selection algorithm (weighted random vs uniform)
- Matchmaker REST endpoints (status, stats, config)
- How to download and stage Syzygy tablebases on the host
- Engine pool data structure and concurrency primitives

### Deferred Ideas (OUT OF SCOPE)
None -- discussion stayed within phase scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| MATCH-01 | Continuous matchmaking service that rotates opponents automatically | Engine pool + asyncio task loop pattern; matchmaker lifespan spawns continuous scheduling coroutine |
| MATCH-02 | Round-robin pairing ensuring every engine plays every other engine equally | itertools.combinations generates all pairs; pairing counter dict tracks games per pair for fairness |
| MATCH-03 | Color alternation -- each pairing plays equal white/black games | Pairing history tracks (engineA, engineB) vs (engineB, engineA) separately; alternate colors per encounter |
| MATCH-04 | Opening book support -- start games from curated positions using Polyglot .bin | chess.polyglot.open_reader() + weighted_choice(); apply moves to board before handing to GameRunner |
| DATA-01 | Record all games in PostgreSQL with valid PGN including Seven Tag Roster | SQLAlchemy async models + Alembic migrations; GameRunner already produces PGN with Seven Tag Roster |
| DATA-02 | Store per-move engine evaluation data (centipawn, depth, PV, nodes, NPS) | `moves` table with all eval fields; batch insert from GameRunner.moves list in single transaction |
| DATA-03 | Sync game and analytics data to Elasticsearch for fast aggregation | AsyncElasticsearch client + asyncio.Queue worker; game-level index with search-friendly mapping |
| DATA-04 | PostgreSQL is sole source of truth -- ES populated via async sync | Queue-based pattern: write PG first, enqueue ES task second; retry on ES failure |
| DATA-05 | Syzygy 5-piece tablebase integration mounted as K8s volume, UCI SyzygyPath per engine | k3d --volume flag for host mount; hostPath volume in deployment template; UCI option in engine Helm values |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| SQLAlchemy | 2.0.x (latest 2.0) | Async ORM for PostgreSQL | De facto Python ORM. AsyncSession with asyncpg driver. Already specified in CLAUDE.md. |
| asyncpg | 0.31.x | Async PostgreSQL driver | 5x faster than psycopg3. Designed for asyncio. SQLAlchemy's recommended async driver. |
| Alembic | 1.18.x | Database migrations | By SQLAlchemy's author. Has built-in async template (`alembic init -t async`). |
| elasticsearch[async] | 8.17.x | Async Elasticsearch client | Must match ES server 8.17.0. AsyncElasticsearch class with identical API to sync client. |
| python-chess | 1.11.2 | Board, Polyglot, Syzygy, PGN | Already used in game-manager. Adds chess.polyglot and chess.syzygy modules. |
| FastAPI | 0.135.x | REST API framework | Already used in game-manager. Continues same pattern. |
| httpx | 0.28.x | Async HTTP client for engine calls | Already used by GameRunner for engine communication. |
| pydantic-settings | 2.x | Environment-based configuration | BaseSettings for typed config from env vars. Replaces raw os.environ.get() pattern. |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| uvicorn | 0.34.x | ASGI server | Production server for FastAPI matchmaker |
| aiohttp | 3.x | Required by elasticsearch[async] | Transitive dependency, installed via `elasticsearch[async]` |
| greenlet | latest | Required by SQLAlchemy asyncio | Transitive dependency, installed via `sqlalchemy[asyncio]` |

**Installation (matchmaker pyproject.toml):**
```toml
[project]
name = "matchmaker"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = [
    "fastapi>=0.135.0,<1.0",
    "uvicorn[standard]>=0.34.0",
    "python-chess>=1.11.0,<2.0",
    "httpx>=0.28.0",
    "sqlalchemy[asyncio]>=2.0.40,<2.1",
    "asyncpg>=0.31.0",
    "alembic>=1.18.0",
    "elasticsearch[async]>=8.17.0,<9.0",
    "pydantic-settings>=2.0.0",
]
```

## Architecture Patterns

### Recommended Project Structure
```
services/matchmaker/
  src/
    __init__.py
    main.py              # FastAPI app, lifespan, endpoints
    config.py            # Pydantic BaseSettings for all config
    engine_pool.py       # EnginePool: busy/free tracking, acquire/release
    scheduler.py         # Round-robin scheduler with color alternation
    opening_book.py      # Polyglot book reader and position selection
    db/
      __init__.py
      engine.py          # create_async_engine, async_sessionmaker factory
      models.py          # SQLAlchemy ORM models (Game, Move)
      session.py         # Session dependency for FastAPI
    es/
      __init__.py
      client.py          # AsyncElasticsearch client singleton
      indexer.py         # ES sync worker (asyncio.Queue consumer)
      mapping.py         # Index mapping definition
    game/
      __init__.py
      runner.py          # GameRunner (imported/adapted from game-manager)
      adjudication.py    # AdjudicationEngine (imported from game-manager)
      models.py          # Pydantic models (GameState, MoveRecord, etc.)
    persistence.py       # persist_game(): PG transaction + ES enqueue
  alembic/
    env.py               # Async Alembic environment
    versions/             # Migration files
  alembic.ini
  pyproject.toml
  Dockerfile
```

### Pattern 1: Engine Pool with Asyncio Lock
**What:** Thread-safe engine pool that tracks busy/free state using asyncio.Lock
**When to use:** Every time the scheduler needs to acquire engines for a new game
**Example:**
```python
# Source: Standard asyncio concurrency pattern
import asyncio
from dataclasses import dataclass, field

@dataclass
class EngineEntry:
    name: str
    url: str
    busy: bool = False

class EnginePool:
    def __init__(self, engines: list[EngineEntry]):
        self._engines = {e.name: e for e in engines}
        self._lock = asyncio.Lock()

    async def acquire_pair(self, white_name: str, black_name: str) -> tuple[EngineEntry, EngineEntry] | None:
        async with self._lock:
            white = self._engines.get(white_name)
            black = self._engines.get(black_name)
            if white and black and not white.busy and not black.busy:
                white.busy = True
                black.busy = True
                return (white, black)
            return None

    async def release(self, *names: str) -> None:
        async with self._lock:
            for name in names:
                if name in self._engines:
                    self._engines[name].busy = False
```

### Pattern 2: Round-Robin Scheduler with Color Alternation
**What:** Generates fair pairings ensuring every engine plays every other engine with equal color distribution
**When to use:** Matchmaker scheduling loop
**Example:**
```python
# Source: Standard combinatorics pattern
from itertools import combinations

class RoundRobinScheduler:
    def __init__(self, engine_names: list[str]):
        self.engine_names = engine_names
        # Track games played per ordered pair (white, black)
        self.history: dict[tuple[str, str], int] = {}
        self._generate_full_round()

    def _generate_full_round(self) -> None:
        """Generate one full round: each pair plays once as white, once as black."""
        self._queue: list[tuple[str, str]] = []
        for a, b in combinations(self.engine_names, 2):
            self._queue.append((a, b))  # a=white, b=black
            self._queue.append((b, a))  # b=white, a=black

    def next_pairing(self) -> tuple[str, str]:
        """Return next (white, black) pairing. Regenerates round when exhausted."""
        if not self._queue:
            self._generate_full_round()
        pairing = self._queue.pop(0)
        self.history[pairing] = self.history.get(pairing, 0) + 1
        return pairing
```

### Pattern 3: Transactional Game Persistence
**What:** Batch insert game + all moves in a single async transaction
**When to use:** After GameRunner.run() completes
**Example:**
```python
# Source: SQLAlchemy 2.0 async docs
from sqlalchemy.ext.asyncio import AsyncSession

async def persist_game(session: AsyncSession, game_state: GameState) -> None:
    game = GameModel(
        id=game_state.id,
        white=game_state.config.white.name,
        black=game_state.config.black.name,
        result=game_state.result.result,
        termination=game_state.result.termination,
        pgn=game_state.pgn,
        move_count=game_state.result.move_count,
        started_at=game_state.started_at,
        completed_at=game_state.completed_at,
    )
    session.add(game)

    for m in game_state.moves:
        move = MoveModel(
            game_id=game_state.id,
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
```

### Pattern 4: Async ES Sync Worker
**What:** Background asyncio task consuming from asyncio.Queue, indexing games to ES with retry
**When to use:** Runs as background task in matchmaker lifespan
**Example:**
```python
# Source: Python asyncio.Queue docs + elasticsearch-py async docs
import asyncio
from elasticsearch import AsyncElasticsearch

class ESSyncWorker:
    def __init__(self, es: AsyncElasticsearch, index: str, max_retries: int = 3):
        self.es = es
        self.index = index
        self.max_retries = max_retries
        self.queue: asyncio.Queue = asyncio.Queue()

    async def enqueue(self, doc_id: str, body: dict) -> None:
        await self.queue.put((doc_id, body, 0))

    async def run(self) -> None:
        while True:
            doc_id, body, attempt = await self.queue.get()
            try:
                await self.es.index(index=self.index, id=doc_id, document=body)
            except Exception:
                if attempt < self.max_retries:
                    await asyncio.sleep(2 ** attempt)
                    await self.queue.put((doc_id, body, attempt + 1))
                # else: log and drop
            self.queue.task_done()
```

### Pattern 5: Polyglot Opening Book Integration
**What:** Load opening book at startup, apply random opening line to board before engine play
**When to use:** Before each game when opening book is configured
**Example:**
```python
# Source: python-chess 1.11.2 polyglot docs
import chess
import chess.polyglot
import random

class OpeningBookReader:
    def __init__(self, book_path: str, max_depth: int = 8, min_depth: int = 4):
        self.reader = chess.polyglot.open_reader(book_path)
        self.max_depth = max_depth
        self.min_depth = min_depth

    def get_opening_moves(self) -> list[chess.Move]:
        """Select a random opening line from the book."""
        board = chess.Board()
        moves: list[chess.Move] = []
        target_depth = random.randint(self.min_depth, self.max_depth)

        for _ in range(target_depth):
            try:
                entry = self.reader.weighted_choice(board)
                moves.append(entry.move)
                board.push(entry.move)
            except IndexError:
                break  # No book moves for this position

        return moves

    def close(self) -> None:
        self.reader.close()
```

### Anti-Patterns to Avoid
- **Dual-write to PG and ES:** Never write to both in the same code path. PG is source of truth; ES is derived via async queue (D-04/D-08).
- **Blocking engine pool operations:** Use asyncio.Lock, not threading.Lock. All pool operations must be non-blocking coroutines.
- **Global mutable state:** Do not use module-level globals for pool/scheduler state (as game-manager does). Use proper instance attributes within a service class.
- **Synchronous Alembic migrations at startup:** Run migrations as a separate CLI step or init container, not inside the FastAPI lifespan. Mixing migration execution with app startup causes issues with async event loops.
- **Opening all tablebases in matchmaker:** Tablebases are only needed by engines (via UCI SyzygyPath). The matchmaker does NOT probe tablebases -- engines do it internally during search.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| DB migrations | Custom SQL scripts | Alembic async template | Alembic handles version tracking, rollback, autogeneration from models |
| ECO code lookup | Custom move-tree parser | Bundled JSON/TSV from lichess-org/chess-openings | 3000+ openings with FEN-based lookup; play moves backward to classify |
| Polyglot book reading | Binary format parser | chess.polyglot.open_reader() | Handles Zobrist hashing, weighted selection, memory-mapped I/O |
| Connection pooling | Manual pool | SQLAlchemy create_async_engine pool_size/max_overflow | Built-in async connection pool with configurable limits |
| ES retry logic | Custom retry framework | Simple asyncio.Queue with exponential backoff | In-memory queue with retry counter is sufficient for v1; no need for Celery/Redis |
| UUID generation | Sequential IDs | PostgreSQL gen_random_uuid() or Python uuid4() | UUIDs already used by GameRunner; continue pattern for PG primary keys |

**Key insight:** The matchmaker's complexity is in orchestration (concurrency, scheduling, fairness), not in any single technology. Each technology component (PG, ES, polyglot) has well-established patterns -- the challenge is wiring them together correctly with async Python.

## Common Pitfalls

### Pitfall 1: asyncpg Connection String Format
**What goes wrong:** SQLAlchemy async with asyncpg requires `postgresql+asyncpg://` prefix, not `postgresql://` or `postgres://`.
**Why it happens:** CloudNativePG secret `uri` field uses `postgresql://` format.
**How to avoid:** Transform the URI from the K8s secret before passing to create_async_engine. Replace `postgresql://` with `postgresql+asyncpg://`.
**Warning signs:** `ModuleNotFoundError: No module named 'psycopg2'` at startup.

### Pitfall 2: k3d Volume Mounts Require Cluster Recreation
**What goes wrong:** Cannot add volumes to an existing k3d cluster. The `--volume` flag is only available at `k3d cluster create` time.
**Why it happens:** k3d Docker container bind mounts are set at creation.
**How to avoid:** Update bootstrap.sh to include `--volume /path/to/syzygy:/data/syzygy@all` in the cluster create command. Document that existing clusters need to be recreated (`make down && make up`).
**Warning signs:** hostPath volumes show empty directories inside pods.

### Pitfall 3: SQLAlchemy AsyncSession expire_on_commit
**What goes wrong:** Accessing attributes of ORM objects after commit raises `MissingGreenlet` or `DetachedInstanceError`.
**Why it happens:** Default `expire_on_commit=True` invalidates cached attributes after commit.
**How to avoid:** Use `async_sessionmaker(engine, expire_on_commit=False)` or always access needed attributes before commit.
**Warning signs:** Errors when building ES documents from game data after PG commit.

### Pitfall 4: Elasticsearch Index Creation Timing
**What goes wrong:** First game sync fails because the index does not exist.
**Why it happens:** ES auto-creates indices on first document write, but mapping may not be optimal.
**How to avoid:** Create index with explicit mapping in matchmaker startup (lifespan). Use `await es.indices.create(index=..., mappings=..., ignore=400)` (ignore=400 for already-exists).
**Warning signs:** First few games have incorrect field types in ES.

### Pitfall 5: Polyglot Book File Not Found in Container
**What goes wrong:** chess.polyglot.open_reader() fails with FileNotFoundError.
**Why it happens:** Book file needs to be mounted into the matchmaker container, not just present on the host.
**How to avoid:** Use a ConfigMap (for small books <1MB) or a PersistentVolume. ConfigMap is simpler for a single .bin file. Mount at a known path like `/data/openings/book.bin`.
**Warning signs:** Matchmaker pod crash-loops with file not found error.

### Pitfall 6: Concurrent Game Tasks and Engine Double-Booking
**What goes wrong:** Two scheduler iterations both try to book the same engine before either marks it busy.
**Why it happens:** Race condition without proper locking.
**How to avoid:** Engine pool acquire_pair() must use asyncio.Lock. The lock ensures atomic check-and-set of busy state.
**Warning signs:** Same engine appears in two simultaneous games.

### Pitfall 7: Cross-Namespace PG Access with Istio mTLS
**What goes wrong:** Matchmaker in chess-services cannot connect to PG in chess-infra.
**Why it happens:** Istio STRICT mTLS requires both namespaces in the mesh. CloudNativePG operator pod may not have sidecar/ztunnel.
**How to avoid:** The bootstrap.sh already copies the PG secret to chess-services. Verify the PG service FQDN: `chess-db-rw.chess-infra.svc.cluster.local:5432`. Both namespaces are labeled for Istio ambient mesh.
**Warning signs:** Connection timeout or TLS handshake failures.

### Pitfall 8: Alembic Async env.py Configuration
**What goes wrong:** Alembic migrations fail with event loop errors.
**Why it happens:** Default Alembic template is synchronous. Must use async template.
**How to avoid:** Initialize with `alembic init -t async alembic`. The async template uses `async_engine_from_config()` and `connection.run_sync(do_run_migrations)`.
**Warning signs:** `RuntimeError: This event loop is already running`.

## Code Examples

### SQLAlchemy Async Engine Setup
```python
# Source: SQLAlchemy 2.0 async docs
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

def create_engine(database_url: str):
    """Create async engine. URL must use postgresql+asyncpg:// prefix."""
    engine = create_async_engine(
        database_url,
        pool_size=5,
        max_overflow=10,
        echo=False,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return engine, session_factory
```

### SQLAlchemy ORM Models
```python
# Source: SQLAlchemy 2.0 ORM docs
import uuid
from datetime import datetime
from sqlalchemy import String, Integer, BigInteger, Text, ForeignKey, DateTime, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass

class GameModel(Base):
    __tablename__ = "games"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    white: Mapped[str] = mapped_column(String(100))
    black: Mapped[str] = mapped_column(String(100))
    result: Mapped[str] = mapped_column(String(10))
    termination: Mapped[str] = mapped_column(String(50))
    pgn: Mapped[str] = mapped_column(Text)
    move_count: Mapped[int] = mapped_column(Integer)
    opening_eco: Mapped[str | None] = mapped_column(String(10), nullable=True)
    time_control: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    moves: Mapped[list["MoveModel"]] = relationship(back_populates="game", cascade="all, delete-orphan")

class MoveModel(Base):
    __tablename__ = "moves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("games.id"), index=True)
    move_number: Mapped[int] = mapped_column(Integer)
    color: Mapped[str] = mapped_column(String(5))
    move_uci: Mapped[str] = mapped_column(String(10))
    move_san: Mapped[str] = mapped_column(String(10))
    fen_after: Mapped[str] = mapped_column(Text)
    eval_cp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    depth: Mapped[int] = mapped_column(Integer, default=0)
    pv: Mapped[str] = mapped_column(Text, default="")
    nodes: Mapped[int] = mapped_column(BigInteger, default=0)
    nps: Mapped[int] = mapped_column(BigInteger, default=0)
    time_ms: Mapped[int] = mapped_column(Integer, default=0)

    game: Mapped["GameModel"] = relationship(back_populates="moves")
```

### Elasticsearch Index Mapping
```python
# Source: elasticsearch-py 8.x docs
GAMES_INDEX_MAPPING = {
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

### Alembic Async env.py Core Pattern
```python
# Source: Alembic async template (github.com/sqlalchemy/alembic)
import asyncio
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()

async def run_async_migrations():
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()

def run_migrations_online():
    asyncio.run(run_async_migrations())
```

### Matchmaker Lifespan Pattern
```python
# Source: FastAPI lifespan docs + project patterns
from contextlib import asynccontextmanager
from fastapi import FastAPI

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    engine, session_factory = create_engine(settings.database_url)
    es_client = AsyncElasticsearch(settings.elasticsearch_url)
    es_worker = ESSyncWorker(es_client, "chess-games")

    pool = EnginePool(engines)
    scheduler = RoundRobinScheduler([e.name for e in engines])
    book = OpeningBookReader(settings.opening_book_path) if settings.opening_book_path else None

    # Create ES index if needed
    await es_client.indices.create(index="chess-games", mappings=GAMES_INDEX_MAPPING, ignore=400)

    # Start background tasks
    es_task = asyncio.create_task(es_worker.run())
    match_task = asyncio.create_task(matchmaking_loop(pool, scheduler, session_factory, es_worker, book))

    yield

    # Shutdown
    match_task.cancel()
    es_task.cancel()
    if book:
        book.close()
    await es_client.close()
    await engine.dispose()
```

### k3d Volume Mount for Syzygy Tablebases
```bash
# Source: k3d docs, must be set at cluster creation time
k3d cluster create "$CLUSTER_NAME" \
    --servers 1 \
    --agents 2 \
    --registry-use "$K3D_REGISTRY_REF" \
    --port "8080:80@loadbalancer" \
    --port "8443:443@loadbalancer" \
    --k3s-arg "--disable=traefik@server:0" \
    --volume "$HOME/chess-data/syzygy:/data/syzygy@all" \
    --wait
```

### Engine Helm Values with SyzygyPath
```yaml
# Added to engine Helm values.yaml
env:
  - name: ENGINE_NAME
    value: "stockfish"
  - name: ENGINE_OPTIONS
    value: '{"Threads": "1", "Hash": "128", "SyzygyPath": "/data/syzygy"}'

# Volume mount added to deployment
volumes:
  - name: syzygy-tables
    hostPath:
      path: /data/syzygy
      type: DirectoryOrCreate
volumeMounts:
  - name: syzygy-tables
    mountPath: /data/syzygy
    readOnly: true
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| SQLAlchemy 1.x sync | SQLAlchemy 2.0 async with AsyncSession | 2023 | Full async support, no blocking in FastAPI coroutines |
| psycopg2 | asyncpg | Stable since 2020 | 5x performance, native asyncio support |
| elasticsearch-py sync | elasticsearch[async] with AsyncElasticsearch | ES 8.x (2022+) | All APIs available async, same interface |
| Alembic sync-only | Alembic async template | Alembic 1.9+ (2023) | `alembic init -t async` generates correct boilerplate |
| game-manager global state | Instance-based service class | Phase 3 | Testable, no mutable module globals |

## Open Questions

1. **ECO Code Classification Source**
   - What we know: python-chess does NOT have built-in ECO lookup. External data needed.
   - What's unclear: Best source for ECO data to bundle. Options: lichess-org/chess-openings (TSV), eco.json (JSON), custom FEN lookup table.
   - Recommendation: Download lichess-org/chess-openings TSV files at build time. Bundle into Docker image. Build a simple FEN-to-ECO lookup dict at matchmaker startup. Assign ECO after game completion by replaying opening moves backward until a match is found.

2. **Polyglot Book Selection: Weighted vs Uniform**
   - What we know: chess.polyglot supports both `choice()` (uniform random) and `weighted_choice()` (by book weights). Weights reflect how frequently GMs play the move.
   - What's unclear: Which produces more interesting/varied games.
   - Recommendation: Use `weighted_choice()` by default -- it produces more natural opening play. Add config toggle for uniform if variety is desired later.

3. **chess-common Deployment Template Volume Support**
   - What we know: Current `_deployment.tpl` does not support volumes/volumeMounts.
   - What's unclear: Whether to add generic volume support to chess-common or use per-chart templates.
   - Recommendation: Add optional volume support to chess-common. When `.Values.volumes` is set, render volume and volumeMount blocks. This keeps engine charts DRY (all need Syzygy mounts).

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.13 | Matchmaker runtime | Yes | 3.13.5 | -- |
| pytest | Test validation | Yes | 9.0.2 | -- |
| kubectl | K8s deployment | Yes | (installed) | -- |
| Helm | Chart deployment | Yes | 4.1.3 | -- |
| Skaffold | Dev workflow | Yes | 2.18.2 | -- |
| Docker | Container builds | Yes | 28.2.2 | -- |
| k3d | Local K8s | Yes | 5.8.3 | -- |
| PostgreSQL 17 | Data persistence | Yes (in-cluster via CloudNativePG) | 17.x | -- |
| Elasticsearch 8.17 | Search/analytics | Yes (in-cluster via ECK) | 8.17.0 | -- |
| Syzygy 5-piece tablebases | Endgame play | Not present on host | -- | Download ~1GB; games work without tablebases but miss endgame optimization |

**Missing dependencies with no fallback:**
- None -- all blocking dependencies are available.

**Missing dependencies with fallback:**
- Syzygy tablebases: Need to be downloaded (~1GB) to host machine before mounting. Games function normally without them; tablebases improve engine endgame play but are not blocking. Include download script in plan.
- Polyglot opening book (.bin file): Needs to be downloaded or generated. Games can start from standard position without a book. Include download step.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.2 + pytest-asyncio |
| Config file | None -- see Wave 0 |
| Quick run command | `pytest services/matchmaker/tests/ -x -q` |
| Full suite command | `pytest services/matchmaker/tests/ -v` |

### Phase Requirements to Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| MATCH-01 | Continuous matchmaking runs without manual intervention | integration | `pytest services/matchmaker/tests/test_scheduler.py::test_continuous_loop -x` | Wave 0 |
| MATCH-02 | Round-robin pairing covers all engine pairs equally | unit | `pytest services/matchmaker/tests/test_scheduler.py::test_round_robin_fairness -x` | Wave 0 |
| MATCH-03 | Color alternation per pairing | unit | `pytest services/matchmaker/tests/test_scheduler.py::test_color_alternation -x` | Wave 0 |
| MATCH-04 | Opening book loads and produces valid opening moves | unit | `pytest services/matchmaker/tests/test_opening_book.py -x` | Wave 0 |
| DATA-01 | Game persisted to PG with valid PGN and Seven Tag Roster | unit | `pytest services/matchmaker/tests/test_persistence.py::test_game_persistence -x` | Wave 0 |
| DATA-02 | Per-move eval data stored in moves table | unit | `pytest services/matchmaker/tests/test_persistence.py::test_move_persistence -x` | Wave 0 |
| DATA-03 | Game data synced to Elasticsearch | integration | `pytest services/matchmaker/tests/test_es_sync.py -x` | Wave 0 |
| DATA-04 | PG is source of truth, ES derived | integration | Manual verification -- ES sync fires only after PG commit | N/A |
| DATA-05 | Syzygy tablebases mounted and configurable per engine | integration | `kubectl exec -n chess-engines deploy/stockfish -- ls /data/syzygy` | Manual |

### Sampling Rate
- **Per task commit:** `pytest services/matchmaker/tests/ -x -q`
- **Per wave merge:** `pytest services/matchmaker/tests/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `services/matchmaker/tests/conftest.py` -- shared fixtures (async session, mock engine pool)
- [ ] `services/matchmaker/tests/test_scheduler.py` -- MATCH-01, MATCH-02, MATCH-03
- [ ] `services/matchmaker/tests/test_opening_book.py` -- MATCH-04
- [ ] `services/matchmaker/tests/test_persistence.py` -- DATA-01, DATA-02
- [ ] `services/matchmaker/tests/test_es_sync.py` -- DATA-03
- [ ] `services/matchmaker/tests/test_engine_pool.py` -- engine pool acquire/release logic
- [ ] pytest-asyncio installation: `pip install pytest-asyncio`
- [ ] pytest.ini or pyproject.toml `[tool.pytest.ini_options]` with `asyncio_mode = "auto"`

## Sources

### Primary (HIGH confidence)
- [SQLAlchemy 2.0 Async Docs](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html) -- AsyncSession, create_async_engine, async_sessionmaker patterns
- [Alembic Async Template](https://github.com/sqlalchemy/alembic/blob/main/alembic/templates/async/env.py) -- Official async env.py template
- [elasticsearch-py Async Docs](https://www.elastic.co/guide/en/elasticsearch/client/python-api/8.19/async.html) -- AsyncElasticsearch client usage
- [python-chess Polyglot Docs](https://python-chess.readthedocs.io/en/latest/polyglot.html) -- open_reader, weighted_choice, Entry class
- [python-chess Syzygy Docs](https://python-chess.readthedocs.io/en/latest/syzygy.html) -- open_tablebase, probe_wdl, probe_dtz
- [Python asyncio.Queue Docs](https://docs.python.org/3/library/asyncio-queue.html) -- Queue producer-consumer pattern
- [CloudNativePG Application Connectivity](https://cloudnative-pg.io/documentation/current/applications/) -- Secret format, URI field, service naming
- [Kubernetes hostPath Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) -- Volume mount patterns

### Secondary (MEDIUM confidence)
- [k3d Volume Mount Docs](https://k3d.io/v5.4.1/usage/configfile/) -- `--volume` flag syntax and node filters
- [lichess-org/chess-openings](https://github.com/lichess-org/chess-openings) -- ECO code dataset
- [Syzygy Bases - Chessprogramming wiki](https://www.chessprogramming.org/Syzygy_Bases) -- 5-piece set ~1GB size
- [Massimiliano Goi Tablebases](https://chess.massimilianogoi.com/download/tablebases/) -- Download source for Syzygy files

### Tertiary (LOW confidence)
- ECO lookup implementation specifics -- no standard Python library; requires custom FEN-based lookup against bundled data

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- All libraries specified in CLAUDE.md, versions verified against PyPI, APIs verified against official docs
- Architecture: HIGH -- Patterns follow standard async Python conventions, well-documented by SQLAlchemy/FastAPI/elasticsearch-py
- Pitfalls: HIGH -- Based on documented issues (asyncpg URL format, k3d volume timing, SQLAlchemy expire_on_commit) from official sources
- Chess domain (Polyglot/Syzygy): HIGH -- python-chess APIs verified against official docs
- ECO classification: MEDIUM -- No built-in solution; requires external dataset + custom lookup

**Research date:** 2026-04-04
**Valid until:** 2026-05-04 (30 days -- stable ecosystem, no expected breaking changes)
