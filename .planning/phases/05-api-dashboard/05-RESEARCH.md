# Phase 5: API & Dashboard - Research

**Researched:** 2026-04-05
**Domain:** Read-heavy FastAPI query service (PG + ES) + React 19/Vite 6 SPA dashboard + nginx static serving inside Istio ambient mesh
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Service Topology**
- **D-01:** Phase 5 introduces ONE new backend service: `services/api/` — a dedicated FastAPI app that reads from PG + ES and serves every public REST endpoint for Phase 5. Matchmaker and analyzer are NOT extended with public query endpoints. This mirrors Phase 4 D-01 (analyzer got its own service) and preserves the clean concern-per-service boundary: matchmaker orchestrates games, analyzer computes derived data, api serves queries. Accepts the 5th Python service (engine-wrapper, matchmaker, analyzer, api, + dashboard pod).
- **D-02:** Dashboard SPA is served from a dedicated `nginx:alpine` pod in the `chess-dashboard` namespace (already reserved in Phase 1 D-02). Multi-stage Dockerfile: Vite production build → copy `dist/` into nginx image. NOT served from the api service via FastAPI StaticFiles — keeps Python API free of asset-serving concerns and activates the namespace Phase 1 reserved for this purpose.
- **D-03a (topology follow-on):** Dashboard calls everything through one backend URL prefix (`/api/*`). The api service proxies `/api/live-games` to the matchmaker (see D-03). Istio Gateway routes `/api/*` → api service, `/*` → dashboard nginx pod. Single backend origin for the SPA, matchmaker stays internal-only.

**Live Game Mechanism**
- **D-03:** Matchmaker adds a new `GET /live-games` endpoint that returns the in-memory state of all active `GameRunner` tasks: `[{game_id, white, black, fen, last_move_uci, last_move_san, move_number, last_eval_cp, started_at}]`. Source of truth is matchmaker memory, NOT the database — in-progress games don't touch PG until completion (Phase 3 D-06 preserved). Requires a small registry addition to `_matchmaking_loop` / `_run_game` so active games are discoverable by the endpoint. `GameRunner` must expose current `Board.fen()` + last move without disrupting the run loop.
- **D-04:** Dashboard uses plain HTTP polling to read `/api/live-games` (proxied to matchmaker) every 1–2 seconds (default 1.5s, configurable). No Server-Sent Events, no WebSockets.
- **D-04a (freshness guarantee):** `/live-games` must reflect the latest completed move within one matchmaker game-loop tick. Planner should add a hook point at "move applied to board" so the snapshot exposed to the endpoint is never more than one move stale.

**Rating History Scope**
- **D-05:** Phase 5 serves CURRENT standings ONLY — no rating history chart, no time-series, no history table. `GET /api/standings` returns one row per engine: `{rank, name, rating, games_played, wins, draws, losses, updated_at}` from the existing `engine_ratings` table. ROADMAP Phase 5 "rating history" bullet is reinterpreted as "current standings + rating snapshot". ANLYT-05 remains deferred to v2.

**Dashboard IA & Scope**
- **D-06:** Five routes ship in Phase 5:
  1. `/live` (default landing) — responsive grid of mini-boards, one tile per in-progress game (satisfies DASH-01 + DASH-04 in one component).
  2. `/games` — paginated list with filters (engine, date, opening ECO, result). Click-through to `/games/{id}`.
  3. `/games/{id}` — full replay: chessboard with step-through controls, move list, eval graph, metadata (DASH-02).
  4. `/standings` — sortable table (DASH-03).
  5. `/cross-table` — engines × engines matrix (DASH-05).
- **D-07:** Persistent top navigation bar: `Live | Games | Standings | Cross-table`. Default landing = `/live`.

### Claude's Discretion

- **PG vs ES routing rule** — baseline: ES for list/filter/pagination + opening ECO search; PG for game detail, PGN export, per-move eval data, and ratings.
- **API versioning** — `/api/v1/*` prefix.
- **Pagination style** — offset/limit.
- **Cross-table computation** — on-the-fly SQL `GROUP BY white, black`.
- **Bulk PGN export shape** — streaming concatenated `.pgn`, filter-bound, hard cap (e.g. 10k games).
- **Live-games endpoint wiring** — default: api service proxies to matchmaker (single origin for SPA).
- **Live polling interval** — default 1500ms, pauses when tab hidden.
- **React state / data fetching** — TanStack Query v5.
- **Styling** — Tailwind CSS.
- **Charts** — Recharts.
- **Chessboard** — `react-chessboard` 5.10.0 (CLAUDE.md locked).
- **Eval bar** — CSS gradient driven by `eval_cp`, clamped to ±800cp.
- **Dashboard Dockerfile** — multi-stage Node build → `nginx:alpine` runtime, non-root UID.
- **Nginx config** — SPA fallback `try_files $uri /index.html`, gzip, no TLS (Istio handles mTLS).
- **API service Dockerfile / Helm chart** — clone matchmaker/analyzer pattern.
- **Tests** — follow Phase 3/4 pattern (unit tests with async fixtures).

### Deferred Ideas (OUT OF SCOPE)

- ANLYT-05 rating history chart → stays v2
- ANLYT-06 blunder/brilliancy flags → stays v2
- SSE / WebSocket streaming → rejected in favor of polling
- Engine ratings ES index → Phase 5 keeps ratings PG-only
- Background job queue for bulk PGN export
- Dark/light theme toggle
- OpenAPI SDK generation
- Authenticated admin endpoints
- Real-time streaming to external platforms
- Internationalization
- Mobile app / PWA install
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| API-01 | REST API to list games with pagination + filter by engine, date, opening, result | ES query builder for list/filter (Architecture §Pattern 2), offset/limit pagination via SQLAlchemy async (Pattern 4). Dual-source rule: ES primary for list, PG fallback if ES lag is a concern. |
| API-02 | REST API to get game details including PGN, moves, per-move evals | PG read of `GameModel` + joined `MoveModel` rows via async session (Pattern 4). PGN is already stored on `games.pgn`. |
| API-03 | REST API for engine ratings + standings (history deferred per D-05) | PG read of `EngineRatingModel`, ranked by rating DESC (Pattern 5). |
| API-04 | REST API for opening statistics + cross-table data | Cross-table: PG `GROUP BY white, black` aggregation (Pattern 6). Opening stats: `GROUP BY opening_eco, white` on games table. |
| API-05 | PGN download for individual games + bulk export | Individual: FastAPI `PlainTextResponse` with `Content-Disposition`. Bulk: `StreamingResponse` with async generator yielding concatenated `games.pgn` text, hard-capped at 10k (Pattern 7). |
| DASH-01 | Live game view with board, names, move list, eval bar | `/live` route, `react-chessboard` 5.x in read-only mode, TanStack Query `refetchInterval: 1500`, CSS-gradient eval bar (Pattern 9). Satisfied jointly with DASH-04. |
| DASH-02 | Game replay — browse + step-through moves | `/games` list + `/games/:id` detail with controlled `react-chessboard` driven by a `currentPly` state that selects `moves[ply].fen_after` (Pattern 10). |
| DASH-03 | Elo standings table | `/standings` route, simple sortable table fed by `/api/v1/standings` (Pattern 11). |
| DASH-04 | Multi-game view for concurrent games | Satisfied by `/live` grid in DASH-01 — one `<Chessboard>` per active game from `/live-games` array. |
| DASH-05 | Head-to-head cross-table | `/cross-table` route, matrix grid fed by `/api/v1/cross-table` (Pattern 6). |
</phase_requirements>

## Summary

Phase 5 is a **read-only query + visualization layer** over data the previous four phases already populate. Nothing in the database changes (zero Alembic migrations, per CONTEXT.md D-05 and D-03). The work splits cleanly into four deliverables:

1. **`services/api/`** — a FastAPI app that mirrors `services/analyzer/` structurally (Settings, lifespan, /health, /ready, uv-built Docker image, chess-common Helm chart wrapper) but has no background workers and no writes. Its routers read from PostgreSQL (via the same async SQLAlchemy + asyncpg stack as matchmaker/analyzer) for game detail, PGN, ratings, cross-table, and from Elasticsearch (via `elasticsearch[async]` v8) for list/filter/pagination. It also proxies `/api/v1/live-games` to matchmaker via in-cluster httpx.
2. **Matchmaker `/live-games` endpoint** — a small additive change to `services/matchmaker/src/main.py` and `GameRunner` so a thread-safe in-memory registry of active games is queryable without disrupting the run loop (D-03, D-04a).
3. **`services/dashboard/`** — a Vite 6 + React 19 + TypeScript 5 SPA using `react-chessboard@5.10.0`, `chess.js@1.x`, `@tanstack/react-query@5.x`, `react-router-dom@7.x`, `recharts@3.x`, `tailwindcss@4.x`. Five routes (`/live`, `/games`, `/games/:id`, `/standings`, `/cross-table`) with a persistent top nav. Built into a static `dist/` folder.
4. **Deployment glue** — dashboard multi-stage Dockerfile (Node build → `nginx:alpine` runtime, non-root), new `chess-dashboard` Helm release importing `chess-common` v0.2.0, new `api` Helm release in `chess-services`, Istio `HTTPRoute` updates so the existing `chess-gateway` (already deployed in Phase 1 at `k8s/istio/gateway.yaml`) routes `/api/*` → api service and `/*` → dashboard service, Skaffold + Makefile additions.

**Primary recommendation:** Clone the `services/analyzer/` layout verbatim for `services/api/`. It is the closest existing reference (FastAPI lifespan, Pydantic settings, `/health`/`/ready` pair, async SQLAlchemy session factory, multi-stage Dockerfile, chess-common Helm wrapper, single Skaffold artifact + Helm release). **Do not duplicate the ORM models** — `services/matchmaker/src/db/models.py` is the canonical schema and the api service should `uv pip install` it via a local path dependency, or (simpler) the plan can copy the `db/` subpackage and add the same "keep in sync" warning docstring the analyzer already has. Pick whichever matches the planner's tolerance for duplication; the codebase already tolerates the analyzer copy per Phase 4 D-07.

**Critical gotcha:** `react-chessboard` changed its public API in **v5.x**. All configuration now lives in a single `options` prop object (`<Chessboard options={{...}} />`), not as individual top-level props like v4's `<Chessboard position={fen} onPieceDrop={...} />`. Any AI-generated example or older Stack Overflow answer assuming the v4 API will compile but fail to render. See Pitfall 1.

## Standard Stack

### Core — API Service (Python 3.13)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| FastAPI | 0.135.3 | REST framework | CLAUDE.md-locked. Matchmaker/analyzer already on 0.135.x. Async routers, auto OpenAPI, Pydantic v2 response models. |
| Uvicorn[standard] | 0.34.x | ASGI server | Same as matchmaker/analyzer. `CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]`. |
| Pydantic | 2.12.x | Request/response models | CLAUDE.md-locked. Use `BaseModel` for response envelopes, `BaseSettings` from `pydantic-settings` for config (same pattern as `services/matchmaker/src/config.py`). |
| pydantic-settings | 2.x | Env-driven config | Already in both service pyproject.toml files. |
| SQLAlchemy[asyncio] | 2.0.49 | ORM + query layer | CLAUDE.md-locked at 2.0.x. Verified latest 2.0.x via PyPI index. Use exactly as `services/matchmaker/src/db/engine.py` does: `create_async_engine(url)` with `expire_on_commit=False` on the session factory. |
| asyncpg | 0.31.x | Async PG driver | Connection URL: `postgresql+asyncpg://...` (transform helper already in matchmaker `Settings.async_database_url`). |
| elasticsearch[async] | 8.17.x | ES 8 client | **Pinned to 8.x** — ES 9 client is incompatible with ES 8 server (CLAUDE.md §What NOT to Use). Reuse `services/matchmaker/src/es/client.py` (`create_es_client(url)`). |
| python-chess | 1.11.2 | PGN helpers + board replay validation | Already a dep of matchmaker/analyzer. API service uses `chess.pgn.read_game()` sparingly (PGN is already stored pre-built on `games.pgn`); mostly only needed if validating user-requested PGN bulk exports or re-parsing moves. |
| httpx | 0.28.x | In-cluster call to matchmaker `/live-games` | Same version matchmaker uses for engine calls. Use `httpx.AsyncClient(timeout=5.0)` in lifespan, close on shutdown (mirror `analyzer_client.py`). |
| uv | 0.9.x | Python package manager | Same Dockerfile pattern as matchmaker/analyzer. |

### Core — Dashboard (Node 22 / Browser)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| React | 19.2.x | SPA framework | CLAUDE.md-locked. |
| react-dom | 19.2.x | DOM renderer | Paired with React 19.2. |
| TypeScript | 5.x | Type safety | CLAUDE.md §Web Dashboard locks "TypeScript 5.x". `npm view typescript version` returns a newer major, but the project constraint is 5.x — use the newest 5.x release (`^5.9.0` as floor). HONOR THE LOCKED VERSION. |
| Vite | 6.x | Build tool / dev server | CLAUDE.md-locked. `npm view vite version` returns a newer major, but stay on 6.x per CLAUDE.md. Use `^6.3.0` as floor. |
| `@vitejs/plugin-react` | latest for Vite 6 | React Fast Refresh + JSX transform | Required by Vite for React projects. |
| react-router-dom | 7.x | Client-side routing | 5 routes + persistent nav. `createBrowserRouter` data-router API. Not CLAUDE.md-locked but standard 2026 choice. |
| @tanstack/react-query | 5.x | Data fetching + polling cache | Locked by CONTEXT.md (Claude's Discretion). Polling live games via `refetchInterval: 1500`; `refetchIntervalInBackground: false` (default) auto-pauses in hidden tabs (verified via TanStack Query v5 docs). |
| chess.js | 1.x (1.4.0) | Client-side move validation + PGN parsing | Companion to react-chessboard. Used for replay: parse PGN → walk moves → extract FEN per ply. |
| react-chessboard | **5.10.0** | Chessboard display component | CLAUDE.md-locked. **Uses `options` prop object** — see Pitfall 1. |
| recharts | 3.x (3.8.1) | Eval graph on game detail | CLAUDE.md-recommended. Used only for the centipawn-vs-ply line chart on `/games/:id`. |
| tailwindcss | 4.x (4.2.2) | Styling | CONTEXT.md Claude's Discretion. Tailwind 4 has a new Vite plugin (`@tailwindcss/vite`) — simpler config, no `tailwind.config.js` required in minimal setups. |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `ruff` | latest | Python lint/format | Already CLAUDE.md standard; dev dep of analyzer. Add to api service pyproject.toml dev extras. |
| `mypy` | latest | Python types | Same. |
| `pytest` + `pytest-asyncio` | 9.x / 0.26.x | Python tests | Follow `services/matchmaker/tests/` and `services/analyzer/tests/` layouts. |
| `httpx.AsyncClient` + `ASGITransport` | 0.28.x | In-process FastAPI tests | FastAPI's recommended async test client since `TestClient` sync boundary is awkward for async fixtures. See Pattern 8. |
| `vitest` | 4.x (4.1.2) | Frontend unit tests | Standard pairing with Vite 6. Check compatibility with Vite 6 — Vitest 2.x is the safest floor for Vite 6; Vitest 4.x may require Vite 7+. **VERIFY IN PLAN** by reading vitest peer deps before pinning. |
| `@testing-library/react` | 16.x | Component tests | Used with Vitest + jsdom. |
| `jsdom` | latest | DOM simulation for tests | Vitest environment. |

**Installation (api service):**
```bash
cd services/api
uv init --lib  # or mirror analyzer: manual pyproject.toml
# pyproject.toml dependencies (clone from services/analyzer/pyproject.toml):
#   fastapi>=0.135.0,<1.0
#   uvicorn[standard]>=0.34.0
#   sqlalchemy[asyncio]>=2.0.40,<2.1
#   asyncpg>=0.31.0
#   pydantic-settings>=2.0.0
#   elasticsearch[async]>=8.17.0,<9.0
#   httpx>=0.28.0
#   python-chess>=1.11.0,<2.0
```

**Installation (dashboard):**
```bash
cd services/dashboard
npm create vite@^6 . -- --template react-ts
npm install react-router-dom@^7 @tanstack/react-query@^5 \
  react-chessboard@5.10.0 chess.js@^1 recharts@^3
npm install -D tailwindcss@^4 @tailwindcss/vite@^4 \
  vitest @testing-library/react @testing-library/jest-dom jsdom
```

**Version verification (performed 2026-04-05 via PyPI + npm view):**
- FastAPI: latest 0.135.3 — CLAUDE.md pins 0.135.x ✓
- SQLAlchemy: latest 2.0.49 — CLAUDE.md pins 2.0.x ✓
- elasticsearch-py: latest 9.3.0, 8.x line latest 8.19.3 — use **8.17.x** per CLAUDE.md (matches ES 8 server) ✓
- react-chessboard: 5.10.0 (CLAUDE.md-locked) ✓
- chess.js: 1.4.0 ✓
- @tanstack/react-query: 5.96.2 (v5.x) ✓
- react-router-dom: 7.14.0 ✓
- recharts: 3.8.1 ✓
- vite: registry shows major beyond 6 — **pin to ^6.x per CLAUDE.md** ⚠
- typescript: registry shows major beyond 5 — **pin to ^5.x per CLAUDE.md** ⚠
- vitest: registry shows 4.x — **verify Vite 6 peer compat before pinning** ⚠

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| TanStack Query polling | SWR | Both work; TanStack Query has better invalidation story and is already the dominant 2026 choice in React. No reason to pick SWR here. |
| TanStack Query polling | EventSource (SSE) | CONTEXT.md D-04 explicitly rejects SSE/WebSocket. Polling is fine at 1-game/sec tick rate and keeps Istio routing trivial. |
| react-router-dom v7 data routers | Next.js/Remix | Full meta-framework is massive overkill for a 5-page read-only dashboard. SPA + static nginx is simpler and matches D-02. |
| Tailwind 4 | Plain CSS modules or CSS-in-JS | Tailwind gives us responsive mini-board grids and chart layouts in minutes without writing a stylesheet. No value in picking anything else at this scope. |
| Recharts | Chart.js / Victory / Visx | Recharts is React-native, declarative, and already in CLAUDE.md. Only used for one eval curve — any alternative costs more code. |
| `elasticsearch[async]` client | Raw httpx POSTs to ES REST | The client handles connection pooling, auth, retry. Matchmaker already uses it. Stay consistent. |
| Offset/limit pagination | Cursor pagination | D-11-style discretion: CONTEXT.md prefers offset for dev-arena simplicity. Cursor pagination has no value until tens of thousands of games exist. |
| FastAPI `StaticFiles` hosting | nginx pod | D-02 locked: nginx pod. Don't revisit. |
| In-process PGN build via python-chess | Return `games.pgn` column directly | The `pgn` column is already a fully-formed PGN string written by `GameRunner._build_pgn()` — return it verbatim. Don't re-parse. |

## Architecture Patterns

### Recommended Project Structure

```
services/api/
├── pyproject.toml              # mirrors services/analyzer/pyproject.toml
├── Dockerfile                  # mirrors services/analyzer/Dockerfile (uv + tini + UID 1001)
├── src/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app, lifespan, router includes
│   ├── config.py               # Pydantic Settings (clone matchmaker pattern)
│   ├── db/
│   │   ├── __init__.py
│   │   ├── engine.py           # clone from matchmaker/src/db/engine.py verbatim
│   │   ├── models.py           # clone from matchmaker/src/db/models.py with drift-warning docstring
│   │   └── session.py          # async session Depends() helper
│   ├── es/
│   │   ├── __init__.py
│   │   ├── client.py           # clone from matchmaker/src/es/client.py
│   │   └── queries.py          # list_games_query builder with filters
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── games.py            # /api/v1/games, /api/v1/games/{id}, /api/v1/games/{id}/pgn, /api/v1/games/export
│   │   ├── standings.py        # /api/v1/standings
│   │   ├── cross_table.py      # /api/v1/cross-table
│   │   ├── openings.py         # /api/v1/openings (stats per engine)
│   │   └── live.py             # /api/v1/live-games (proxy to matchmaker)
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── games.py            # Pydantic response models: GameSummary, GameDetail, MoveOut, etc.
│   │   ├── ratings.py          # Standings, CrossTableCell
│   │   └── live.py             # LiveGame envelope
│   └── matchmaker_client.py    # AsyncClient wrapper for /live-games proxy
└── tests/
    ├── conftest.py             # async session fixture backed by sqlite+aiosqlite or mocked AsyncSession
    ├── unit/
    │   ├── test_queries.py     # filter builders, SQL construction
    │   ├── test_schemas.py     # Pydantic response model shape
    │   └── test_cross_table.py # aggregation logic against fixture data
    └── integration/            # optional; skipped in Phase 3/4 pattern

services/dashboard/
├── package.json
├── pnpm-lock.yaml or package-lock.json   # pick one; repo is npm-based elsewhere → package-lock.json
├── tsconfig.json
├── tsconfig.node.json
├── vite.config.ts              # includes @tailwindcss/vite plugin
├── index.html
├── Dockerfile                  # multi-stage Node build → nginx:alpine runtime
├── nginx.conf                  # SPA fallback, gzip, no TLS
├── src/
│   ├── main.tsx                # createRoot, QueryClientProvider, RouterProvider
│   ├── App.tsx                 # layout with top nav + <Outlet />
│   ├── router.tsx              # createBrowserRouter config for 5 routes
│   ├── api/
│   │   ├── client.ts           # fetch wrapper with /api/v1 base + error handling
│   │   ├── games.ts            # hooks: useGames, useGame, useGamePgn
│   │   ├── standings.ts        # hook: useStandings
│   │   ├── crossTable.ts       # hook: useCrossTable
│   │   └── liveGames.ts        # hook: useLiveGames with refetchInterval
│   ├── types/
│   │   └── api.ts              # TS interfaces mirroring Pydantic response models
│   ├── pages/
│   │   ├── LivePage.tsx        # grid of <LiveGameTile />
│   │   ├── GamesListPage.tsx   # filters + paginated table
│   │   ├── GameDetailPage.tsx  # <Chessboard /> + controls + <EvalChart />
│   │   ├── StandingsPage.tsx
│   │   └── CrossTablePage.tsx
│   ├── components/
│   │   ├── TopNav.tsx
│   │   ├── LiveGameTile.tsx    # mini board + names + move # + eval bar
│   │   ├── ChessBoardViewer.tsx  # wraps react-chessboard with v5 options prop
│   │   ├── ReplayControls.tsx  # first/prev/play/next/last
│   │   ├── EvalBar.tsx         # CSS gradient driven by eval_cp
│   │   ├── EvalChart.tsx       # Recharts line chart
│   │   └── Pagination.tsx
│   └── styles/
│       └── index.css           # Tailwind directives
└── tests/
    ├── setup.ts                # vitest + testing-library init
    └── components/
        └── ChessBoardViewer.test.tsx

deploy/helm/api/
├── Chart.yaml                  # depends on chess-common 0.2.0
├── values.yaml                 # clone analyzer/values.yaml, adjust env vars
└── templates/
    ├── deployment.yaml         # {{- include "chess-common.deployment" . }}
    └── service.yaml            # {{- include "chess-common.service" . }}

deploy/helm/dashboard/
├── Chart.yaml                  # depends on chess-common 0.2.0 (same library chart)
├── values.yaml                 # image: registry for dashboard, port 80, /healthz probe
└── templates/
    ├── deployment.yaml         # include chess-common.deployment
    └── service.yaml            # include chess-common.service

k8s/istio/
└── httproute.yaml              # REPLACES current placeholder with real routes
                                #   /api/* → api.chess-services.svc.cluster.local:8000
                                #   /*     → dashboard.chess-dashboard.svc.cluster.local:80
```

### Pattern 1: API Service Lifespan & Router Wiring

**What:** Same shape as `services/analyzer/src/main.py`, but with no background workers. Build Settings, create async engine + session factory, create ES client, create httpx client for matchmaker proxy, stash on `app.state`, yield, cleanly close on shutdown.

**When to use:** This is the `services/api/src/main.py` skeleton.

```python
# Source: clone of services/analyzer/src/main.py pattern (confirmed via Read)
from contextlib import asynccontextmanager
from fastapi import FastAPI
import httpx

from src.config import Settings
from src.db import create_db_engine, create_session_factory
from src.es.client import create_es_client
from src.routers import games, standings, cross_table, openings, live

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()

    db_engine = create_db_engine(settings.async_database_url)
    session_factory = create_session_factory(db_engine)
    es_client = create_es_client(settings.elasticsearch_url)
    matchmaker_client = httpx.AsyncClient(
        base_url=settings.matchmaker_url,
        timeout=5.0,
    )

    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.es_client = es_client
    app.state.matchmaker_client = matchmaker_client

    yield

    await matchmaker_client.aclose()
    await es_client.close()
    await db_engine.dispose()

app = FastAPI(
    title="Chess Engine Arena - API",
    description="Read-only query API serving games, ratings, cross-tables, PGN export",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(games.router, prefix="/api/v1", tags=["games"])
app.include_router(standings.router, prefix="/api/v1", tags=["ratings"])
app.include_router(cross_table.router, prefix="/api/v1", tags=["ratings"])
app.include_router(openings.router, prefix="/api/v1", tags=["analytics"])
app.include_router(live.router, prefix="/api/v1", tags=["live"])

@app.get("/health")
async def health():
    return {"status": "ok", "service": "api"}

@app.get("/ready")
async def ready():
    # DB ping + ES ping for full readiness, like analyzer's pattern
    ...
```

### Pattern 2: ES List/Filter Query Builder (games list endpoint — API-01)

**What:** Build an Elasticsearch query dict from optional filters (engine, date_from, date_to, opening_eco, result) and execute via `es_client.search()`. Return hits + total count. ES index mapping is already defined (`services/matchmaker/src/es/mapping.py`).

**When to use:** `GET /api/v1/games` list endpoint. This is the only hot-path list query that benefits from ES's aggregation + filter speed over raw SQL.

```python
# Source: Elasticsearch Python client 8.x async docs + services/matchmaker/src/es/mapping.py
from typing import Optional

def build_games_query(
    engine: Optional[str] = None,
    date_from: Optional[str] = None,  # ISO8601
    date_to: Optional[str] = None,
    opening_eco: Optional[str] = None,
    result: Optional[str] = None,
    offset: int = 0,
    limit: int = 50,
) -> dict:
    must: list[dict] = []
    if engine:
        # games where engine played either color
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

# Usage in router
async def list_games(request: Request, ...):
    es = request.app.state.es_client
    body = build_games_query(...)
    resp = await es.search(index="chess-games", body=body)
    hits = [h["_source"] for h in resp["hits"]["hits"]]
    total = resp["hits"]["total"]["value"]
    return {"items": hits, "total": total, "offset": offset, "limit": limit}
```

**Anti-pattern:** Do NOT query ES for game detail (`/games/{id}`). ES is a derived, possibly-lagged mirror. Detail always goes to PG (see Pattern 4).

### Pattern 3: Async Session Dependency (PG-backed endpoints)

**What:** FastAPI `Depends()` helper that yields an AsyncSession per request and auto-closes on return. This is the standard 2026 pattern and is what `services/api/src/db/session.py` should expose.

```python
# Source: SQLAlchemy 2.0 async docs (verified) + FastAPI dependency injection idiom
from typing import AsyncGenerator
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

async def get_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session

# In a router:
from fastapi import APIRouter

router = APIRouter()

@router.get("/games/{game_id}")
async def get_game(game_id: str, session: AsyncSession = Depends(get_session)):
    ...
```

### Pattern 4: Offset/Limit Pagination for Game Detail Endpoints (API-02)

**What:** Use SQLAlchemy 2.0 async `select().where().order_by().offset().limit()` for PG-backed queries. For game detail, eagerly load moves via `selectinload` or (simpler) a second query.

```python
# Source: SQLAlchemy 2.0 async documentation (WebFetch verified 2026-04-05)
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from src.db.models import GameModel, MoveModel

async def get_game_detail(session: AsyncSession, game_id: uuid.UUID) -> GameModel | None:
    stmt = (
        select(GameModel)
        .options(selectinload(GameModel.moves))
        .where(GameModel.id == game_id)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()
```

**Note:** `GameModel.moves` relationship is already defined with `cascade="all, delete-orphan"` in `services/matchmaker/src/db/models.py:40`. The order of `moves` is not guaranteed by the ORM — add `.order_by(MoveModel.move_number, MoveModel.color)` when composing the detail response.

### Pattern 5: Standings Query (API-03)

**What:** Single-table read of `engine_ratings`, ranked by `rating DESC`. No joins, no aggregates.

```python
# Source: services/matchmaker/src/db/models.py:67 (EngineRatingModel schema)
from sqlalchemy import select
from src.db.models import EngineRatingModel

async def get_standings(session: AsyncSession) -> list[EngineRatingModel]:
    stmt = select(EngineRatingModel).order_by(
        EngineRatingModel.rating.desc(),
        EngineRatingModel.name.asc(),
    )
    result = await session.scalars(stmt)
    return result.all()

# Router attaches rank in-memory after fetch
rows = await get_standings(session)
return [
    {
        "rank": idx + 1,
        "name": row.name,
        "rating": row.rating,
        "games_played": row.games_played,
        "wins": row.wins,
        "draws": row.draws,
        "losses": row.losses,
        "updated_at": row.updated_at.isoformat(),
    }
    for idx, row in enumerate(rows)
]
```

### Pattern 6: Cross-Table Aggregation (API-04 / DASH-05)

**What:** Single SQL `GROUP BY white, black` aggregating wins/draws/losses into a dict-of-dicts (or symmetric list) the frontend can render as a grid. Phase 3 games table stores white/black as string keys matching `engine_ratings.name`.

```python
# Source: services/matchmaker/src/db/models.py:18 (GameModel.white, .black, .result)
from sqlalchemy import select, func, case
from src.db.models import GameModel

async def get_cross_table(session: AsyncSession) -> list[dict]:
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
        .where(GameModel.result != "*")  # exclude in-flight / errored
        .group_by(GameModel.white, GameModel.black)
    )
    result = await session.execute(stmt)
    return [
        {
            "white": row.white,
            "black": row.black,
            "wins": int(row.wins or 0),
            "losses": int(row.losses or 0),
            "draws": int(row.draws or 0),
            "games": int(row.games),
        }
        for row in result.all()
    ]
```

**Frontend rendering:** Convert to a 2D matrix `cell[whiteName][blackName]` on the client. Display as e.g. `"3–1–1"` (W-D-L). The symmetric cell (`cell[black][white]`) comes from a different group row — always render both directions as separate cells since white-vs-black with fixed color assignment is asymmetric information in chess. Color alternation (MATCH-03) ensures both cells are populated.

### Pattern 7: PGN Download — Single + Bulk Streaming (API-05)

**Single game (`GET /api/v1/games/{game_id}/pgn`):**

```python
# Source: FastAPI custom response docs (verified 2026-04-05)
from fastapi.responses import PlainTextResponse

@router.get("/games/{game_id}/pgn")
async def download_pgn(
    game_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    stmt = select(GameModel.pgn).where(GameModel.id == game_id)
    pgn = (await session.scalar(stmt)) or ""
    return PlainTextResponse(
        content=pgn,
        media_type="application/x-chess-pgn",
        headers={
            "Content-Disposition": f'attachment; filename="game-{game_id}.pgn"'
        },
    )
```

**Bulk export (`GET /api/v1/games/export.pgn`) — streaming with a hard cap:**

```python
# Source: FastAPI StreamingResponse docs (verified 2026-04-05)
from fastapi.responses import StreamingResponse

MAX_BULK_EXPORT = 10_000  # CONTEXT.md Claude's Discretion

async def pgn_iter(session: AsyncSession, filters: dict):
    stmt = (
        select(GameModel.pgn)
        .where(...)  # same filters as list endpoint
        .order_by(GameModel.completed_at.desc())
        .limit(MAX_BULK_EXPORT)
        .execution_options(yield_per=100)  # stream in batches of 100
    )
    result = await session.stream_scalars(stmt)
    async for pgn in result:
        if pgn:
            yield (pgn + "\n\n").encode("utf-8")

@router.get("/games/export.pgn")
async def bulk_export(
    engine: str | None = None,
    result_filter: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    return StreamingResponse(
        pgn_iter(session, {...}),
        media_type="application/x-chess-pgn",
        headers={
            "Content-Disposition": 'attachment; filename="arena-games.pgn"'
        },
    )
```

**Why stream:** 10k games × ~3KB PGN each ≈ 30MB. Streaming avoids loading the whole result set into memory and lets the browser start downloading immediately. `session.stream_scalars()` + `yield_per=100` is the SQLAlchemy 2.0 async pattern for result streaming. **NOTE:** ensure the api service uses PG filter logic here, NOT ES, because the `games.pgn` column lives only in PG and ES doesn't mirror it.

**Anti-pattern:** Do NOT zip the bulk export. Plain `.pgn` concatenation is the standard format chess tools (lichess, chessbase) consume. A single concatenated PGN with multiple `[Event]` headers IS the portable format.

### Pattern 8: Async FastAPI Tests with httpx.AsyncClient + ASGITransport

**What:** The modern way to test async FastAPI routes without a running server. The old `TestClient` is still supported but synchronous; for consistency with the async fixtures in `services/matchmaker/tests/` it's cleaner to use httpx directly.

```python
# Source: FastAPI async test docs pattern, consistent with httpx 0.28 dep already in matchmaker
import pytest
from httpx import AsyncClient, ASGITransport
from src.main import app

@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

async def test_health(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "api"
```

**For DB-backed tests:** Either (a) use a transaction-rollback fixture with a real test Postgres (heavyweight, not used in Phase 3/4) or (b) monkeypatch `app.state.session_factory` to a fixture that returns a mocked `AsyncSession` (Phase 3/4 pattern — see `services/matchmaker/tests/test_persistence.py`).

### Pattern 9: Live Games Polling via TanStack Query v5

**What:** `useQuery` with `refetchInterval: 1500` and default `refetchIntervalInBackground: false` auto-pauses polling when the tab is hidden.

```tsx
// Source: TanStack Query v5 docs (verified 2026-04-05 via WebFetch)
import { useQuery } from '@tanstack/react-query'

type LiveGame = {
  game_id: string
  white: string
  black: string
  fen: string
  last_move_san: string | null
  move_number: number
  last_eval_cp: number | null
  started_at: string
}

export function useLiveGames() {
  return useQuery<LiveGame[]>({
    queryKey: ['live-games'],
    queryFn: async () => {
      const res = await fetch('/api/v1/live-games')
      if (!res.ok) throw new Error('live-games fetch failed')
      return res.json()
    },
    refetchInterval: 1500,
    refetchIntervalInBackground: false, // default; stops when tab hidden
    staleTime: 0,
  })
}
```

**Eval bar component** (simple CSS gradient, no external lib needed):

```tsx
// Source: CONTEXT.md Claude's Discretion (eval bar spec)
export function EvalBar({ evalCp }: { evalCp: number | null }) {
  if (evalCp == null) return <div className="w-full h-2 bg-gray-300" />
  const clamped = Math.max(-800, Math.min(800, evalCp))
  const whitePct = ((clamped + 800) / 1600) * 100  // 0–100
  return (
    <div className="w-full h-2 bg-black">
      <div
        className="h-full bg-white transition-all duration-200"
        style={{ width: `${whitePct}%` }}
      />
    </div>
  )
}
```

### Pattern 10: Chessboard Replay via react-chessboard v5 (`options` prop)

**What:** Drive the board from `currentPly` state. Each move's `fen_after` is already stored in PG (`MoveModel.fen_after`), so no chess.js replay is needed — we just look up `moves[currentPly].fen_after`. `chess.js` is only needed if the planner wants SAN-to-PGN-notation transformations on the client; otherwise it can be dropped from the dashboard deps.

```tsx
// Source: react-chessboard v5 README + GitHub API (WebFetch verified 2026-04-05)
// CRITICAL: v5 takes a single `options` prop. v4-style individual props will
// silently fail to render. See Pitfall 1.
import { Chessboard } from 'react-chessboard'
import { useState } from 'react'

type Move = { move_number: number; color: 'white' | 'black'; move_san: string; fen_after: string; eval_cp: number | null }

export function ReplayBoard({ moves, startFen }: { moves: Move[]; startFen: string }) {
  const [ply, setPly] = useState(moves.length - 1)  // start at end
  const currentFen = ply < 0 ? startFen : moves[ply]?.fen_after ?? startFen

  const chessboardOptions = {
    position: currentFen,
    allowDragging: false,
    showNotation: true,
    // v5 options object — all config lives here
  }

  return (
    <div>
      <Chessboard options={chessboardOptions} />
      <div className="flex gap-2 mt-2">
        <button onClick={() => setPly(-1)}>⏮</button>
        <button onClick={() => setPly(p => Math.max(-1, p - 1))}>◀</button>
        <button onClick={() => setPly(p => Math.min(moves.length - 1, p + 1))}>▶</button>
        <button onClick={() => setPly(moves.length - 1)}>⏭</button>
      </div>
      <div className="text-sm text-gray-600 mt-1">
        Move {ply + 1} / {moves.length} {ply >= 0 && moves[ply] && `— ${moves[ply].move_san}`}
      </div>
    </div>
  )
}
```

**⚠ Exact option field names (`allowDragging`, `showNotation`, etc.) are taken from the react-chessboard v5 storybook. The planner MUST verify field names against the published v5 docs before committing to production — the GitHub README intentionally defers all field-level detail to https://react-chessboard.vercel.app. See Open Question 1.**

### Pattern 11: Standings Table + Cross-Table Rendering

**Standings:** Straight `<table>` with Tailwind styles. Sort client-side on column click — no need for a table library at this scale.

**Cross-table:** 2D matrix. Render `engines` on both axes; for each `cell[row][col]`, look up the `{wins, draws, losses}` from the API response. Format as e.g. `3½–1½` (points) or `3-1-1` (W-D-L). Handle the diagonal (`row === col`) specially — display a dash.

### Pattern 12: Live-Games Proxy (api service → matchmaker)

**What:** The api service's `/api/v1/live-games` is a thin proxy that re-issues an HTTP GET to `matchmaker.chess-services.svc.cluster.local:8000/live-games` via the lifespan-owned `httpx.AsyncClient`. This gives the dashboard a single origin (`/api/*` → api service) and keeps matchmaker internal-only.

```python
# Source: services/matchmaker/src/analyzer_client.py proxy pattern
from fastapi import APIRouter, HTTPException, Request

router = APIRouter()

@router.get("/live-games")
async def live_games(request: Request):
    client = request.app.state.matchmaker_client
    try:
        resp = await client.get("/live-games")
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"matchmaker unavailable: {exc}")
```

### Pattern 13: Matchmaker `/live-games` In-Memory Registry (D-03, D-04a)

**What:** Add a lightweight, lock-protected registry inside `services/matchmaker/src/main.py` that `_run_game` populates when it acquires a pair and removes when the game completes. `GameRunner` gains a `.snapshot()` method returning `{fen, last_move_san, move_number, last_eval_cp}` from its current `Board` state.

**Freshness guarantee (D-04a):** After each `move_record = await self._play_move(...)` call in `GameRunner.run()`, the in-memory snapshot exposed to the registry is one operation stale at most. This meets D-04a's "latest completed move within one matchmaker game-loop tick".

```python
# Source: services/matchmaker/src/main.py (new code to add — reference pattern)
import asyncio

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
            return [runner.snapshot() for runner in self._games.values()]

# In GameRunner (services/matchmaker/src/game/runner.py):
def snapshot(self) -> dict:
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
        "started_at": self.started_at_iso,  # capture in __init__
    }
```

**Wire it in `_run_game`:**

```python
async def _run_game(..., registry: LiveGameRegistry):
    ...
    runner = GameRunner(config, initial_moves=initial_moves)
    await registry.add(runner)
    try:
        game_state = await runner.run()
        ...
    finally:
        await registry.remove(runner.id)
        await pool.release(white_entry.name, black_entry.name)
```

**And expose the endpoint:**

```python
@app.get("/live-games")
async def live_games():
    registry = getattr(app.state, "live_registry", None)
    if registry is None:
        return []
    return await registry.snapshot()
```

### Anti-Patterns to Avoid

- **`/games/{id}` via Elasticsearch.** ES is a derived, lagged projection. Detail must hit PG where the full `pgn` + `moves` join lives.
- **Dual-sourcing the same data.** For any endpoint, pick PG or ES — never read from both and merge. The rule: ES for list/filter/aggregate, PG for detail/export/authoritative-state.
- **Re-parsing PGN on game detail.** `games.pgn` is pre-built by `GameRunner._build_pgn()` during game completion. Return it verbatim.
- **Re-computing Elo in the api service.** `engine_ratings` is maintained by the analyzer (Phase 4). The api service only reads.
- **Loading all games into memory for bulk PGN export.** Use `session.stream_scalars()` + `yield_per=100` + `StreamingResponse`.
- **Schema changes.** CONTEXT.md D-05 freezes schema. Zero Alembic migrations in Phase 5.
- **Running migrations from the api service.** Only matchmaker owns `alembic/` (Phase 4 canonical). The api Dockerfile should NOT copy `alembic/`.
- **FastAPI `StaticFiles` hosting the dashboard.** D-02 locked: nginx pod.
- **Cross-origin fetches from dashboard to api.** D-03a locked: single origin via Istio Gateway path routing.
- **Unbounded bulk export.** Hard-cap at 10k games (CONTEXT.md discretion).
- **Storing `react-chessboard` state in TanStack Query cache.** The cache is for server state. Board play position (`currentPly`) is UI state — plain `useState`.
- **Blocking the matchmaking loop on `/live-games` requests.** The registry uses an `asyncio.Lock` held only for the duration of the snapshot copy (microseconds).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Chessboard rendering | Custom SVG/Canvas board | `react-chessboard@5.10.0` | CLAUDE.md-locked. 5 years of edge cases (drag state, mobile, piece sets, notation overlays). |
| PGN parsing (if needed client-side) | Hand PGN tokenizer | `chess.js@1.x` | Correct SAN/PGN semantics including castling, promotions, en passant disambiguation. |
| PGN generation | String concatenation | `chess.pgn.Game` (python-chess) | Already used by `GameRunner._build_pgn`. Server PGN is pre-built — don't re-parse. |
| Move list with side-by-side layout | Custom PGN formatter | Render from `MoveModel` rows pairwise: group by `move_number`, show white then black | The DB already has structured move rows. No need to parse PGN text. |
| Async SQLAlchemy session management | Manual `AsyncSession()` + try/finally | `async_sessionmaker(engine, expire_on_commit=False)` + `async with` | Exactly matches the matchmaker + analyzer pattern (`services/matchmaker/src/db/engine.py`). |
| Response pagination envelope | Custom DIY | Pydantic `PageResponse[T]` model: `{items, total, offset, limit}` | FastAPI + Pydantic v2 generics handle this cleanly. |
| Polling cache + dedup | `setInterval` + manual state | TanStack Query v5 `useQuery` with `refetchInterval` | Handles in-flight dedup, tab visibility pause, error backoff, cache invalidation for free. |
| Client-side routing | Window.location parsing | `react-router-dom@7` `createBrowserRouter` | Data router API, nested layouts, `<Outlet />`, loader-ready for future. |
| Responsive grid for multi-game live view | Hand CSS | Tailwind `grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4` | One line of markup, mobile-first breakpoints. |
| Centipawn line chart | Manual SVG | `recharts` `<LineChart>` | React-native, declarative, CLAUDE.md-recommended. |
| SPA static hosting | Node server in prod | `nginx:alpine` with `try_files $uri /index.html` | Industry default. ~30MB image. |
| Proxy matchmaker calls from browser | Cross-origin fetch | api service proxies via httpx | Single origin via Istio Gateway = no CORS setup (D-03a). |
| Dashboard Helm chart templates | Hand-written YAML | `chess-common` library chart v0.2.0 `{{- include "chess-common.deployment" . }}` | Phase 1 D-09/D-10 established this exact pattern. Matchmaker + analyzer + all 5 engines use it. |
| Nginx healthcheck endpoint | Custom Lua | Serve `/healthz` as a `location` block returning 200 | nginx built-in. Probe hits this from chess-common deployment template. |

**Key insight:** Phase 5 has no novel problems. Every subsystem has an existing reference implementation in the repo (matchmaker, analyzer, chess-common Helm chart) or a dominant ecosystem choice (react-chessboard, TanStack Query, Recharts, Vite). The plan's job is *composition*, not invention.

## Common Pitfalls

### Pitfall 1: react-chessboard v5 `options` Prop Breaking Change

**What goes wrong:** Writing `<Chessboard position={fen} onPieceDrop={handler} />` (v4 API) in a v5 codebase. The component compiles (TypeScript will warn), but the board renders the default starting position regardless of what you pass, and handlers never fire.

**Why it happens:** v5 consolidated all configuration into a single `options` prop. This is confirmed from the current v5 README and from the release history showing 89 releases ending at 5.10.0 (Feb 2026). The v4→v5 migration is not documented in the README; details live only in the Storybook at https://react-chessboard.vercel.app. Any LLM-generated or Stack Overflow v4 example will be wrong.

**How to avoid:**
- Always: `<Chessboard options={{position: fen, ...}} />`
- Verify each option field name against the v5 Storybook before committing code.
- Pin exactly `react-chessboard@5.10.0` (matches CLAUDE.md; avoids surprise minor bumps).
- Write a Vitest component test that renders the board with a known FEN and asserts the rendered DOM has the right `data-square` or piece markers — catches API drift.

**Warning signs:** Board shows starting position when `fen` is clearly a mid-game FEN; TypeScript shows "Property 'position' does not exist on type..." on the `Chessboard` JSX.

### Pitfall 2: Duplicating `alembic/` into the api Dockerfile

**What goes wrong:** Cloning `services/matchmaker/Dockerfile` verbatim copies `alembic/` into the api image. On startup, a developer mistakenly runs migrations from the api pod and the `alembic_version` table collides with matchmaker's authoritative state.

**Why it happens:** Phase 4 D-07 locked matchmaker as the canonical owner of the Alembic chain. Analyzer keeps a duplicated model file but never runs migrations. The api service should follow analyzer's pattern, not matchmaker's.

**How to avoid:**
- Clone `services/analyzer/Dockerfile` (which does NOT copy `alembic/`), not matchmaker's.
- Explicitly do NOT add `alembic`, `alembic.ini` to the api pyproject.toml or image.
- Assert in a test or in CI: `grep -L alembic services/api/Dockerfile` (the file must not mention alembic).
- Add a drift-warning docstring at the top of `services/api/src/db/models.py` mirroring the one in `services/analyzer/src/db/models.py`.

**Warning signs:** `alembic upgrade head` shows up in api service logs; api pod has `alembic/` in its filesystem.

### Pitfall 3: ES/PG Dual-Source Inconsistency

**What goes wrong:** The games list endpoint reads from ES, but a game was persisted to PG seconds ago and hasn't synced yet (Phase 3 ES indexer runs via async queue). Dashboard shows the game missing from `/games` list even though the game exists in PG and can be loaded at `/games/{id}`.

**Why it happens:** ES is a derived, eventually-consistent projection (Phase 3 D-04, D-08). The matchmaker `ESSyncWorker` retries with exponential backoff, max 3 attempts, then drops. Under backpressure or during a restart, ES lag can reach several seconds.

**How to avoid:**
- Document the ES lag in the api service README and in the OpenAPI description.
- Provide a `?source=pg` query param on `/api/v1/games` that short-circuits to a PG query (no filters needed — just `select(GameModel).order_by(completed_at.desc()).limit(N)`), so the dashboard can fall back if ES is stale. **Default source = ES.**
- For the dashboard: after a user lands on `/games/{id}` successfully but that game doesn't appear in the most recent list fetch, surface a "list may be stale" indicator.
- Add a smoke test in Phase 5 verification: create a game, immediately hit `/api/v1/games` — if it's missing within 5s, the ES sync is broken.

**Warning signs:** `/api/v1/games` count lags `SELECT count(*) FROM games` by dozens of rows for minutes; intermittent test failures where a game is findable by ID but not in lists.

### Pitfall 4: `selectinload(GameModel.moves)` on Bulk Queries

**What goes wrong:** Using `selectinload(GameModel.moves)` in the games LIST endpoint. Fetching 50 games × ~100 moves each = 5000 row join query per page load. Response time spikes to hundreds of ms.

**Why it happens:** `selectinload` does a second query, but it still loads all child rows eagerly. For list endpoints, you don't need the moves — just the game summary.

**How to avoid:**
- List endpoints: return only `GameModel` columns, never eager-load `.moves`. Use ES for list anyway (Pattern 2).
- Detail endpoint: `selectinload(GameModel.moves)` is correct — exactly one game's worth of moves.
- Add `.order_by(MoveModel.move_number, MoveModel.color)` on the moves query so the frontend receives them in play order.

**Warning signs:** `/api/v1/games?limit=50` takes > 200ms; SQL echo shows a single large `moves IN (...)` query with thousands of params.

### Pitfall 5: TanStack Query Stale Cache on Live View

**What goes wrong:** Live games grid shows stale FENs after a navigation round-trip (leave `/live`, return after 30s, first paint shows 30s-old data before the next poll).

**Why it happens:** Default `staleTime` in TanStack Query v5 is 0, so data is considered stale immediately — BUT the previously cached data is still shown during refetch. Combined with `refetchOnMount: 'always'` this is fine. But if the dashboard explicitly sets `staleTime: Infinity` or `refetchOnMount: false` somewhere at the QueryClient level for performance, the live view will show stale state.

**How to avoid:**
- Configure `useLiveGames` explicitly: `staleTime: 0, refetchOnMount: 'always', refetchInterval: 1500`.
- Do NOT set `staleTime: Infinity` as a global QueryClient default. Set per-query as appropriate.
- Consider `placeholderData: (prev) => prev` to avoid flicker during refetch.

**Warning signs:** Live grid shows a game that ended 30+ seconds ago; poll is clearly firing (network tab) but the UI doesn't reflect the response.

### Pitfall 6: Vite 6 + Tailwind 4 Config Mismatch

**What goes wrong:** Using Tailwind 3 setup instructions (`tailwind.config.js` + `content: ['./src/**/*.tsx']` + `postcss.config.js`) in a Tailwind 4 project. Tailwind 4 changed the config story — the dominant recommendation is the new `@tailwindcss/vite` plugin with CSS-native `@import "tailwindcss"`.

**Why it happens:** Tailwind 4 (released throughout 2025) fundamentally rewrote the engine; many tutorials still show the v3 JS config file approach. Mixing v3 config with v4 plugin will either fail at build or produce unstyled output.

**How to avoid:**
- Use `@tailwindcss/vite` plugin in `vite.config.ts` (the v4 way).
- In `src/index.css`: `@import "tailwindcss";` (v4 syntax; no separate `@tailwind base/components/utilities` directives).
- No `tailwind.config.js` unless you need custom theme tokens. Content auto-detection is built in.
- Verify exact setup against Tailwind v4 docs during planning (versions move fast).

**Warning signs:** Build succeeds but no Tailwind classes apply; or build fails with "Unknown at-rule @tailwind".

### Pitfall 7: Istio Gateway HTTPRoute Placeholder Not Replaced

**What goes wrong:** The existing `k8s/istio/httproute.yaml` is a placeholder that only routes `/healthz` to a non-existent `placeholder` service. Phase 5 must replace it with real routes, or the Gateway will return 404 for every dashboard/api request.

**Why it happens:** Phase 1 shipped a placeholder HTTPRoute to prove Gateway API was working, deferring real routing until services existed. Phase 5 is the first phase to actually need public routes.

**How to avoid:**
- Phase 5 plan MUST include a task: "Replace `k8s/istio/httproute.yaml` (or add a second HTTPRoute) with api + dashboard routes."
- Two routes needed:
  - `PathPrefix /api/` → `api.chess-services.svc.cluster.local:8000`
  - `PathPrefix /` (default) → `dashboard.chess-dashboard.svc.cluster.local:80`
- Rule order matters in HTTPRoute — longest-prefix wins per spec, but verify with `kubectl describe httproute`.
- The HTTPRoute must live in the namespace the backend services are in, OR reference them with `namespace:` explicit backendRefs (Gateway API v1 semantics). Since the dashboard lives in `chess-dashboard` and api in `chess-services`, one HTTPRoute in each namespace is the cleanest split.
- Verification: `curl http://$(gateway-ip)/api/v1/health` returns 200; `curl http://$(gateway-ip)/` returns the dashboard HTML.

**Warning signs:** `curl $GATEWAY/api/v1/games` returns 404; `kubectl get httproute -A` shows only the placeholder; Kiali (if deployed) shows no traffic arriving at api or dashboard pods.

### Pitfall 8: `GameRunner.snapshot()` Deadlocks Matchmaking Loop

**What goes wrong:** The `LiveGameRegistry.snapshot()` holds its `asyncio.Lock` while calling `runner.snapshot()` on each game, and `runner.snapshot()` accesses `self.board.fen()` — which mutates internal state on some python-chess paths. If the matchmaking loop is concurrently trying to `await registry.add(...)`, it blocks waiting for the lock.

**Why it happens:** `chess.Board.fen()` is actually read-only in python-chess 1.11.x, so this particular concern is theoretical. But in general, holding a lock across arbitrary method calls (especially across yields) risks subtle deadlocks.

**How to avoid:**
- Keep the lock hold window minimal: copy `list(self._games.values())` into a local variable under the lock, then release, then call `.snapshot()` on each runner outside the lock.
- `GameRunner.snapshot()` must not `await` anything. Make it a plain synchronous method that reads `self.board.fen()`, `self.moves[-1]`, etc. — these are all sync attributes in python-chess.
- Make `GameRunner` safe to read from another task: `self.moves.append(move_record)` is atomic in CPython, so a concurrent read is safe enough for snapshot purposes (we may see N or N+1 moves, never corrupted).

**Warning signs:** Games stop starting when the dashboard is polling; matchmaker CPU drops to zero; `kubectl logs matchmaker` shows no new "Game X started" messages while `/status` endpoint still responds.

```python
# Corrected LiveGameRegistry.snapshot()
async def snapshot(self) -> list[dict]:
    async with self._lock:
        runners = list(self._games.values())
    # Outside lock — each snapshot() is sync
    return [r.snapshot() for r in runners]
```

## Runtime State Inventory

Phase 5 is an additive query/visualization phase with no renames, no refactors, and no migrations. This section is intentionally brief.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None. Phase 5 does not change any PG schema (CONTEXT.md D-05), does not change the ES index mapping (`services/matchmaker/src/es/mapping.py`), and does not touch any existing data. | None |
| Live service config | None. No Istio VirtualServices, no AuthorizationPolicies, no PeerAuthentications are renamed or restructured. One new HTTPRoute is added (Pitfall 7), but it's net-new, not a rename. | None |
| OS-registered state | None. No k3d cluster-level changes, no new namespaces (`chess-dashboard` and `chess-services` already exist per `k8s/namespaces.yaml`), no new secrets. | None |
| Secrets / env vars | API service reuses the existing `chess-db-app` secret (same pattern as analyzer). Dashboard pod has no secrets. Matchmaker gains one new env var (`LIVE_GAMES_ENABLED=true` or similar) if the registry is feature-flagged — planner decides. | None (reuses existing secrets) |
| Build artifacts | Two new Docker images (`api`, `dashboard`), two new Helm charts. No existing artifacts are renamed. Skaffold is extended with two new artifacts and two new helm releases — existing artifacts are untouched. | None |

**Verified by:** Reading `k8s/namespaces.yaml`, `k8s/istio/httproute.yaml`, `skaffold.yaml`, `deploy/helm/analyzer/values.yaml`, `services/matchmaker/src/db/models.py`, and `services/matchmaker/src/es/mapping.py`.

## Environment Availability

Phase 5 adds one new language runtime (Node.js for the dashboard build) to a codebase that previously only needed Python, Docker, kubectl, helm, and skaffold.

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Node.js | `vite build` (dashboard) | VERIFY ON TARGET | ≥ 20 (Vite 6 minimum) | Build inside Docker multi-stage — developer never needs host Node. Recommended. |
| npm | Dashboard dep install | Comes with Node | ≥ 10 | Same — runs inside Dockerfile. |
| Python 3.13 | api service dev | ✓ (Phase 3/4 proven) | 3.13.x | — |
| uv | api service dep install | ✓ (matchmaker/analyzer use it) | 0.9.x | pip fallback if needed |
| Docker | Image builds | ✓ | 27.x | — |
| k3d | Local cluster | ✓ | 5.x | — |
| kubectl, helm, skaffold | Deploy | ✓ | — | — |
| python-chess 1.11.2 | PGN parsing in tests (minimal use) | ✓ (matchmaker already has it) | 1.11.2 | — |

**Missing dependencies with no fallback:** None — host Node is optional because the dashboard Dockerfile can build entirely inside a Node container (`node:22-slim` builder stage). Skaffold will handle the full build chain.

**Missing dependencies with fallback:** Host Node install is not required; multi-stage Docker build is the recommended path (see Pattern 14 below). This keeps the developer environment Python-only and consistent with Phase 1–4.

**Recommendation:** Do NOT require developers to install Node locally. The `services/dashboard/Dockerfile` should use `node:22-slim` (or `node:22-alpine` if size matters — verify native deps compatibility first, noting the `alpine/musl` caveat from 2026-01 containerization guides) as the builder stage and `nginx:alpine` as the runtime. Skaffold rebuilds on file changes via Docker BuildKit. This mirrors how Phase 2 engine images are built without requiring host C++ toolchains.

### Pattern 14: Dashboard Multi-Stage Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
# Stage 1: Vite production build
FROM node:22-slim AS builder

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

COPY tsconfig.json tsconfig.node.json vite.config.ts index.html ./
COPY src ./src
COPY public ./public 2>/dev/null || true

RUN npm run build  # outputs to /app/dist

# Stage 2: nginx runtime (non-root)
FROM nginx:alpine AS runtime

# Copy built SPA
COPY --from=builder /app/dist /usr/share/nginx/html

# SPA fallback + gzip + healthcheck endpoint
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Non-root UID (matches chess-common pattern)
# nginx:alpine ships a non-root `nginx` user already; we just need to fix
# permissions so it can write to the tmp/cache dirs.
RUN chown -R nginx:nginx /var/cache/nginx /var/run /var/log/nginx /usr/share/nginx/html \
    && sed -i 's,listen.*80;,listen 8080;,' /etc/nginx/conf.d/default.conf \
    && sed -i '/user[[:space:]]*nginx/d' /etc/nginx/nginx.conf

USER nginx
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
```

```nginx
# services/dashboard/nginx.conf
server {
    listen 8080;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    # Aggressive caching for hashed assets
    location /assets/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # SPA fallback
    location / {
        try_files $uri $uri/ /index.html;
        add_header Cache-Control "no-store";
    }

    # Kubernetes probe
    location /healthz {
        return 200 "ok\n";
        access_log off;
    }

    # gzip
    gzip on;
    gzip_types text/plain application/json application/javascript text/css text/html;
    gzip_min_length 1024;
}
```

**Why port 8080, not 80:** Running as non-root means we can't bind to privileged ports (<1024). Port 8080 + chess-common `service.port = 8080` keeps the whole chart running as non-root UID matching the Phase 1 baseline. The Kubernetes `Service` can still expose port 80 externally if desired; internal port is 8080.

## Code Examples

The patterns section above contains all relevant code. Summary of the most important snippets (all sources verified):

1. **Pattern 1** — FastAPI lifespan (cloned from `services/analyzer/src/main.py`)
2. **Pattern 2** — ES query builder (Elasticsearch Python client 8.x docs)
3. **Pattern 3** — Async session `Depends()` (SQLAlchemy 2.0 async docs)
4. **Pattern 4** — Paginated query + selectinload (SQLAlchemy 2.0 async docs, verified 2026-04-05)
5. **Pattern 6** — Cross-table `GROUP BY` with `case()` (SQLAlchemy 2.0 core)
6. **Pattern 7** — `StreamingResponse` for bulk PGN (FastAPI docs, verified 2026-04-05)
7. **Pattern 9** — TanStack Query v5 `refetchInterval` polling (TanStack docs, verified 2026-04-05)
8. **Pattern 10** — react-chessboard v5 `options` prop (GitHub README, verified 2026-04-05)
9. **Pattern 13** — Matchmaker `LiveGameRegistry` (new code, structurally similar to matchmaker's `EnginePool` lock pattern)
10. **Pattern 14** — Multi-stage Vite → nginx Dockerfile (dev.to + buildwithmatija 2025–2026 guides)

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| react-chessboard v4 individual props `<Chessboard position={fen} onPieceDrop={fn} />` | v5 single `options` prop `<Chessboard options={{position, ...}} />` | react-chessboard 5.0 (2024) | Any LLM training example or older blog post is wrong. See Pitfall 1. |
| Tailwind 3 `tailwind.config.js` + `postcss.config.js` + `@tailwind base/components/utilities` | Tailwind 4 `@tailwindcss/vite` plugin + `@import "tailwindcss"` | Tailwind 4 (2025) | Simpler config, built-in Vite integration. See Pitfall 6. |
| TanStack Query v4 `isLoading` field | v5 `isPending` field | TanStack Query 5.0 (2023) | Field renamed; `isLoading` now means "pending AND fetching". v5 is 2+ years stable, no controversy. |
| FastAPI `TestClient` (sync, Starlette) for async routes | `httpx.AsyncClient` with `ASGITransport` | FastAPI 0.100+ (2023) | Cleaner for async fixtures; matchmaker/analyzer tests use this. |
| `datetime.utcnow()` | `datetime.now(timezone.utc)` | Python 3.12 deprecated | Matchmaker Phase 3 already enforces this. api service must follow. |
| SQLAlchemy 1.4 `Query` API | SQLAlchemy 2.0 `select()` statements | SQLAlchemy 2.0 (2023) | Already enforced project-wide. |
| Create React App for React SPAs | Vite 6 | CRA deprecated (2023), Vite de facto | Already CLAUDE.md-locked. |
| Istio sidecar injection per pod | Istio ambient mode (L4 ztunnel) | Ambient GA Istio 1.24 (2024) | Phase 1 already adopted ambient. Dashboard namespace is already labeled `istio.io/dataplane-mode: ambient`. |
| Istio `VirtualService` + `DestinationRule` for routing | Gateway API `HTTPRoute` (Kubernetes-standard) | Istio 1.20+ (2024) | Phase 1 uses Gateway API. Phase 5 extends the existing `HTTPRoute`. |
| Offset pagination | Cursor/keyset pagination | ~2020 (Slack, GitHub) | NOT adopted here — CONTEXT.md chose offset for simplicity at dev-arena scale. Revisit if games > 100k. |

**Deprecated / outdated (explicitly not used in Phase 5):**
- `Flask` — never used in this project (CLAUDE.md §What NOT to Use)
- `requests` (sync) — matchmaker/analyzer use httpx; api follows suit
- `elasticsearch-py` 9.x — CLAUDE.md pins 8.x
- `minikube` — k3d-only
- `chess.js` synchronous validation in engine wrappers — python-chess handles it server-side; chess.js is optional in the dashboard and may be dropped entirely if `MoveModel.fen_after` replay is sufficient

## Open Questions

### 1. react-chessboard v5 exact `options` field names

**What we know:** v5 takes an `options` prop. Fields confirmed to exist: `position` (FEN), and drag-and-drop is supported (feature list on README mentions "Drag and drop" and "Event handling"). The Chessboard import path is `import { Chessboard } from 'react-chessboard'`.

**What's unclear:** The exact field name for read-only mode (likely `allowDragging: false` but could be `arePiecesDraggable: false` or `interactive: false`). The exact field name for board orientation (likely `boardOrientation: 'white'` or `orientation`). The exact drop event signature. The README intentionally defers all field-level docs to the Storybook at https://react-chessboard.vercel.app.

**Recommendation:** The Phase 5 plan's first dashboard task should include a "prove the chessboard works" step: scaffold a minimal component, load the Storybook, copy the exact v5 field names for position/read-only/orientation from a working Storybook example. Commit a `ChessBoardViewer.tsx` wrapper that hides the option-prop API behind a friendly interface so the rest of the codebase doesn't depend on react-chessboard internals. A Vitest component test rendering a known mid-game FEN and asserting the DOM contains the right piece markers would catch field-name drift.

### 2. Does the dashboard need `chess.js` at all?

**What we know:** `MoveModel.fen_after` is stored on every move, so replay can step through by indexing an array — no client-side PGN parsing required. `GameModel.pgn` is a fully-formed PGN string we can hand to users.

**What's unclear:** Whether any user-facing feature needs client PGN parsing. DASH-02 (replay) does not — `fen_after` suffices. A "copy PGN" button uses `games.pgn` directly.

**Recommendation:** Start without `chess.js`. Drop it from `package.json`. If later a feature needs it (e.g. highlight last-move squares using SAN→from/to parsing), add it then. CLAUDE.md "recommends" it but doesn't require it.

### 3. Does `/api/v1/openings` need to exist in Phase 5?

**What we know:** API-04 says "REST API to get opening statistics and cross-table data". CONTEXT.md D-06 ships a `/cross-table` route but does NOT list an "openings" page. DASH-05 is cross-table only. No DASH-0X references openings.

**What's unclear:** Whether API-04's "opening statistics" survives into Phase 5 as an endpoint even with no consuming UI.

**Recommendation:** Ship a minimal `/api/v1/openings` endpoint for API contract completeness, grouped by `opening_eco` with per-engine W/D/L counts. It's a ~15-line SQL query (`GROUP BY opening_eco, white`). The dashboard does not render it. Add a TODO comment linking to a future v2 UI. Alternatively: mark API-04 as "partially satisfied" in Phase 5 (cross-table yes, openings deferred) and push an explicit line into the roadmap. **Planner decision.**

### 4. `/games/:id` move list ordering — two rows per ply or one?

**What we know:** Chess move lists conventionally display two plies per numbered row (`1. e4 e5`, `2. Nf3 Nc6`, ...). The DB stores one `MoveModel` row per ply with `move_number` (same across white+black for a pair) and `color`.

**What's unclear:** Whether the UI zips pairs in React or the API pre-zips.

**Recommendation:** Let the API return a flat array of moves ordered by `move_number, color`. Zipping happens in React — it's a trivial `reduce` that only lives in one component. Keeps the API response a clean list matching the DB.

### 5. What is the canonical dashboard service port in chess-common?

**What we know:** `chess-common` library chart exposes `service.port` as a value. Analyzer and matchmaker both use 8000. Engines use 8000.

**What's unclear:** Whether nginx-in-a-pod should also use port 8000 for consistency, or port 80/8080 because that's nginx's native port.

**Recommendation:** Use 8080 (non-root requirement) and set `service.port: 8080` in `deploy/helm/dashboard/values.yaml`. The Kubernetes `Service` still exposes it as a standard `ClusterIP`, and the Istio HTTPRoute references the `Service` port name (`http-web`) not the number. This keeps the chess-common library chart unmodified.

## Project Constraints (from CLAUDE.md)

The following are non-negotiable per CLAUDE.md. Phase 5 plans MUST comply:

**Tech stack (MUST use):**
- Python 3.13 for the api service (CLAUDE.md §Python Runtime & Framework)
- FastAPI 0.135.x + Uvicorn 0.34.x + Pydantic 2.12.x + pydantic-settings for the api service
- uv as Python package manager (not pip directly)
- SQLAlchemy 2.0.x async + asyncpg for PostgreSQL access
- elasticsearch[async] 8.17.x (NOT 9.x — incompatibility with ES 8 server)
- python-chess 1.11.2 where PGN handling is needed
- React 19.2.x + Vite 6.x + TypeScript 5.x for the dashboard
- react-chessboard 5.10.0 (exact pin)
- chess.js 1.x (if used — see Open Question 2)
- Recharts for charts
- Istio ambient mode for mesh
- k3d for local cluster
- Multi-stage Docker builds, target < 150MB per service image
- `python:3.13-slim-bookworm` as Python base image
- Non-root UID + tini for signal handling

**Forbidden (MUST NOT use):**
- Elasticsearch 9.x or elasticsearch-py 9.x (breaking changes against ES 8 server)
- Pydantic v1 (50x slower, deprecated in FastAPI)
- Flask or Django (wrong framework for microservices)
- pip directly in Dockerfiles (use uv)
- Istio sidecar mode (ambient only)
- Create React App (use Vite)
- `requests` Python library (use httpx)
- Docker Compose for production (Kubernetes only)
- `datetime.utcnow()` (deprecated in Python 3.12 — use `datetime.now(timezone.utc)`)

**Architectural principles:**
- REST for external API (api service), internal gRPC recommended but NOT required in v1 (CLAUDE.md accepts REST internally for v1 simplicity)
- PostgreSQL is sole source of truth; Elasticsearch is derived via async sync, never dual-write
- All services must be Istio ambient mesh-compatible (already labeled on namespaces)
- One pod per concern — api and dashboard are separate deployments
- Per-service Helm chart via chess-common library chart

**Conventions (from STATE.md Accumulated Context):**
- `expire_on_commit=False` on all async session factories (Phase 3 gotcha)
- PG-first persistence: commit PG then enqueue ES (never dual-write)
- `datetime.now(timezone.utc)` instead of `utcnow()`
- `asyncio.Lock` for atomic multi-step shared-state updates
- Fire-and-forget httpx calls across services with 2s timeout, WARN on failure, never retry (backfill/polling handles recovery) — **applicable to api → matchmaker `/live-games` proxy**
- ES URL pattern: `chess-es-es-http.chess-infra.svc.cluster.local:9200`
- k3d dual registry: `registry.localhost:5050` (host push), `k3d-chess-registry:5050` (in-cluster pull)
- Matchmaker owns Alembic chain; other services never run migrations (applicable to api service)

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Python framework (api) | pytest 9.x + pytest-asyncio 0.26.x |
| Python config file (api) | `services/api/pyproject.toml` `[tool.pytest.ini_options]` with `asyncio_mode = "auto"` (clone from matchmaker/analyzer) |
| Quick run (api) | `cd services/api && uv run pytest tests/unit -x -q` |
| Full suite (api) | `cd services/api && uv run pytest -q` |
| Frontend framework (dashboard) | Vitest 2.x or 3.x (verify Vite 6 peer) + @testing-library/react 16.x + jsdom |
| Frontend config file | `services/dashboard/vite.config.ts` with `test: { environment: 'jsdom', setupFiles: './tests/setup.ts' }` |
| Quick run (dashboard) | `cd services/dashboard && npm run test -- --run` |
| Full suite (dashboard) | Same (Vitest `--run` flag disables watch mode) |
| Integration / smoke | `make smoke` or dedicated script hitting the live k3d cluster via the Istio Gateway (ad hoc curl) |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| API-01 | `GET /api/v1/games` returns paginated list; filters (engine, date, opening, result) work | unit (query builder) + integration (router) | `uv run pytest services/api/tests/unit/test_queries.py -x` | ❌ Wave 0 |
| API-01 | Offset/limit pagination returns correct total + correct slice | unit | `uv run pytest services/api/tests/unit/test_queries.py::test_pagination -x` | ❌ Wave 0 |
| API-02 | `GET /api/v1/games/{id}` returns game + moves + eval | integration | `uv run pytest services/api/tests/integration/test_games_detail.py -x` | ❌ Wave 0 |
| API-02 | Returns 404 for unknown UUID | integration | same file | ❌ Wave 0 |
| API-03 | `GET /api/v1/standings` returns engines ordered by rating desc with rank | integration | `uv run pytest services/api/tests/integration/test_standings.py -x` | ❌ Wave 0 |
| API-04 | `GET /api/v1/cross-table` returns W/D/L per (white, black) pair | unit (aggregation SQL) | `uv run pytest services/api/tests/unit/test_cross_table.py -x` | ❌ Wave 0 |
| API-04 | `GET /api/v1/openings` returns W/D/L per ECO per engine (if implemented — see Open Question 3) | unit | `uv run pytest services/api/tests/unit/test_openings.py -x` | ❌ Wave 0 |
| API-05 | `GET /api/v1/games/{id}/pgn` returns PGN with Content-Disposition attachment header | integration | `uv run pytest services/api/tests/integration/test_pgn.py::test_single -x` | ❌ Wave 0 |
| API-05 | `GET /api/v1/games/export.pgn` streams concatenated PGNs bound by filter | integration | `uv run pytest services/api/tests/integration/test_pgn.py::test_bulk -x` | ❌ Wave 0 |
| API-05 | Bulk export is hard-capped at 10k games | unit | same file | ❌ Wave 0 |
| DASH-01 | `/live` page renders one tile per live game, board shows correct FEN, eval bar reflects eval_cp | component (vitest + RTL) | `cd services/dashboard && npm run test -- LivePage` | ❌ Wave 0 |
| DASH-01 | `useLiveGames` hook polls at 1500ms | hook test | `cd services/dashboard && npm run test -- useLiveGames` | ❌ Wave 0 |
| DASH-02 | Replay controls (first/prev/next/last) move currentPly correctly | component | `cd services/dashboard && npm run test -- ReplayControls` | ❌ Wave 0 |
| DASH-02 | ChessBoardViewer renders correct FEN from props | component | `cd services/dashboard && npm run test -- ChessBoardViewer` | ❌ Wave 0 |
| DASH-03 | Standings table sorts by rating desc by default, click sorts by other columns | component | `cd services/dashboard && npm run test -- StandingsPage` | ❌ Wave 0 |
| DASH-04 | `/live` grid renders N tiles for N concurrent games (responsive) | component | same as DASH-01 | — |
| DASH-05 | Cross-table matrix renders N×N cells with correct W/D/L per pair | component | `cd services/dashboard && npm run test -- CrossTablePage` | ❌ Wave 0 |
| Matchmaker `/live-games` | Returns snapshot of active games (FEN matches board state, move_number correct) | unit | `cd services/matchmaker && uv run pytest tests/unit/test_live_registry.py -x` | ❌ Wave 0 |
| Matchmaker `/live-games` | Registry adds on game start, removes on game end | unit | same file | ❌ Wave 0 |
| Istio HTTPRoute | `/api/*` routes to api service, `/` routes to dashboard | smoke (cluster) | `make smoke-phase5` (new target) — curls `http://$(gateway-ip)/api/v1/health` + `http://$(gateway-ip)/` | ❌ Wave 0 |
| Phase 5 end-to-end | Open `/live` in browser during active matchmaking, see boards tick | manual | Human checkpoint; documented in `05-VERIFICATION.md` | — |

### Sampling Rate

- **Per task commit:** `uv run pytest services/{touched-service}/tests/unit -x -q` (sub-5s)
- **Per wave merge (api service):** `uv run pytest services/api -q` (full api tests)
- **Per wave merge (dashboard):** `cd services/dashboard && npm run test -- --run` (full vitest suite)
- **Phase gate:** Full python suite across all services (`cd services/matchmaker && uv run pytest -q && cd services/analyzer && uv run pytest -q && cd services/api && uv run pytest -q`) + full vitest + smoke curl against deployed k3d cluster, before `/gsd:verify-work`.

### Wave 0 Gaps

All test infrastructure is net-new for `services/api/` and `services/dashboard/`. Wave 0 of the plan must create:

- [ ] `services/api/tests/__init__.py`
- [ ] `services/api/tests/conftest.py` — async `AsyncClient` fixture with `ASGITransport`; mocked `app.state.session_factory` fixture (clone from analyzer test pattern)
- [ ] `services/api/tests/unit/__init__.py`
- [ ] `services/api/tests/integration/__init__.py`
- [ ] `services/api/pyproject.toml` `[project.optional-dependencies].dev` with pytest + pytest-asyncio + ruff + mypy (clone from analyzer)
- [ ] `services/dashboard/tests/setup.ts` — @testing-library/jest-dom matchers, vitest environment
- [ ] `services/dashboard/vite.config.ts` — add `test` block for Vitest
- [ ] `services/dashboard/package.json` — add `"test": "vitest"` script + devDependencies for vitest + @testing-library/react + @testing-library/jest-dom + jsdom
- [ ] `services/matchmaker/tests/unit/test_live_registry.py` — tests for the new `LiveGameRegistry` added in the matchmaker `/live-games` work
- [ ] `Makefile` target: `smoke-phase5` that curls the Istio Gateway from host

**Framework install:** `uv sync --extra dev` in services/api; `npm install` in services/dashboard. Both run inside Docker multi-stage, so no host install is strictly required except for local test iteration.

## Sources

### Primary (HIGH confidence)

**Internal codebase (direct Read):**
- `services/matchmaker/src/main.py` — FastAPI lifespan + background task pattern
- `services/matchmaker/src/db/models.py` — GameModel, MoveModel, EngineRatingModel canonical schema
- `services/matchmaker/src/db/engine.py` — async engine + session factory
- `services/matchmaker/src/config.py` — Pydantic Settings pattern with `async_database_url` transform
- `services/matchmaker/src/es/{client,mapping,indexer}.py` — async ES client + index mapping
- `services/matchmaker/src/persistence.py` — PG-first persistence pattern
- `services/matchmaker/src/game/{runner,models}.py` — GameRunner internals for `/live-games` hook
- `services/matchmaker/Dockerfile` — multi-stage uv + tini + UID 1001
- `services/matchmaker/pyproject.toml` — locked dep versions
- `services/analyzer/src/main.py` — minimal lifespan without background workers (closest api service model)
- `services/analyzer/src/processor.py` — async session usage + `SELECT FOR UPDATE` patterns
- `services/analyzer/pyproject.toml` — minimal dep set the api service should clone
- `deploy/helm/analyzer/{values.yaml,Chart.yaml,templates/deployment.yaml,templates/service.yaml}` — chart layout to clone
- `deploy/helm/chess-common/Chart.yaml` + `templates/_deployment.tpl` — library chart interface
- `skaffold.yaml` — artifact + release pattern
- `k8s/istio/{gateway,httproute,peer-authentication}.yaml` — current Istio config
- `k8s/namespaces.yaml` — chess-dashboard + chess-services ambient labels
- `.planning/phases/03-matchmaking-data-pipeline/03-CONTEXT.md` — Phase 3 data contract
- `.planning/phases/04-analytics-ratings/04-CONTEXT.md` — Phase 4 ratings contract
- `.planning/phases/05-api-dashboard/05-CONTEXT.md` — authoritative Phase 5 decisions
- `CLAUDE.md` — locked project stack
- `.planning/REQUIREMENTS.md` — API-01..05, DASH-01..05
- `.planning/ROADMAP.md` — Phase 5 goal and success criteria

**External docs (direct WebFetch / pip / npm view, dated 2026-04-05):**
- PyPI `pip index versions fastapi` → 0.135.3 latest
- PyPI `pip index versions sqlalchemy` → 2.0.49 latest in 2.0.x line
- PyPI `pip index versions elasticsearch` → 8.19.3 latest in 8.x line (9.x is separate)
- npm `react-chessboard` → 5.10.0 (matches CLAUDE.md pin)
- npm `chess.js` → 1.4.0
- npm `@tanstack/react-query` → 5.96.2
- npm `react-router-dom` → 7.14.0
- npm `recharts` → 3.8.1
- GitHub `Clariity/react-chessboard` README → confirms v5 `options` prop API, 89 releases
- TanStack Query v5 `useQuery` reference — `refetchInterval` + `refetchIntervalInBackground` semantics verified
- FastAPI advanced custom-response docs — `StreamingResponse` + `Content-Disposition` pattern verified
- SQLAlchemy 2.0 async docs — paginated `select().offset().limit()` + `session.scalars()` + `stream_scalars()` patterns verified

### Secondary (MEDIUM confidence)

- Vite 6 + nginx multi-stage Docker guides from dev.to and buildwithmatija (2025–2026). Verified against the pattern matchmaker/analyzer already use for Python containers. The nginx:alpine runtime base is industry default.
- Tailwind 4 + Vite setup — general ecosystem knowledge; exact field names should be re-verified against Tailwind 4 docs during planning.
- react-chessboard v5 migration — README explicitly defers to Storybook, so exact field names have LOW confidence individually (see Open Question 1) but the `options` prop pattern itself is HIGH confidence.

### Tertiary (LOW confidence)

- Specific Vitest 4.x compatibility with Vite 6 peer range — npm view shows Vitest 4 exists, but Vite 6 may require Vitest 2.x or 3.x. **Plan must verify the peer range before pinning.**
- TypeScript 5.x exact minor to pin (5.6? 5.7? 5.9?). CLAUDE.md says "5.x", no minor.
- react-chessboard v5 option field names for `allowDragging`, `showNotation`, `boardOrientation` — inferred from common v4 patterns, not confirmed against v5 Storybook. **Plan must verify.**

## Metadata

**Confidence breakdown:**
- **API service architecture:** HIGH — exact clone of the analyzer pattern that is already deployed and validated in Phase 4. Every library, dep version, Dockerfile step, Helm chart shape, and Kubernetes config is proven.
- **Data access patterns (PG + ES):** HIGH — Phase 3/4 code directly demonstrates the async session factory, the `expire_on_commit=False` gotcha, the ES 8.x client usage, and the PG-first/ES-derived contract.
- **Matchmaker `/live-games` integration:** HIGH — straightforward additive change with a clear hook point in `_run_game` and `GameRunner`.
- **Dashboard stack composition:** HIGH — every library is CLAUDE.md-locked or near-standard. The only moving parts are config syntax (Tailwind 4) and the react-chessboard v5 options fields.
- **react-chessboard v5 exact API fields:** MEDIUM-LOW — `options` prop pattern confirmed; individual field names defer to Storybook. Mitigated by building a thin `ChessBoardViewer` wrapper and a Vitest smoke test. See Pitfall 1 and Open Question 1.
- **Istio HTTPRoute update:** MEDIUM — Gateway API patterns are well documented, but the exact rule ordering and cross-namespace referencing should be verified during deployment (not a documentation gap — a cluster-behavior confirmation).
- **Validation architecture coverage:** HIGH — every requirement has at least one automated test mapped; manual-only items (end-to-end browser checkpoint) are clearly flagged.

**Research date:** 2026-04-05
**Valid until:** 2026-05-05 (30 days — stable stack, minimal fast-moving components; Tailwind 4 and react-chessboard 5 are both 6+ months stable)
