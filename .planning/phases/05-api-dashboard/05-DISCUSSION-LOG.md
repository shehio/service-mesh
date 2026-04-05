# Phase 5: API & Dashboard - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-05
**Phase:** 05-api-dashboard
**Areas discussed:** Service topology, Live game mechanism, Rating history scope, Dashboard IA & scope

---

## Gray Area Selection

**Question:** Phase 5 is API + Dashboard. Which of these 4 gray areas do you want to discuss?

| Option | Description | Selected |
|--------|-------------|----------|
| Service topology | New services/api/ vs extending matchmaker/analyzer; where SPA is hosted | ✓ |
| Live game mechanism | How dashboard shows in-progress games (source + transport) | ✓ |
| Rating history scope | Resolve ROADMAP vs Phase 4 D-07 conflict | ✓ |
| Dashboard IA & scope | Pages, routes, nav structure | ✓ |

**User's choice:** All four areas selected.
**Notes:** User wanted full coverage of gray areas rather than deferring any to discretion.

---

## Service Topology

### Q1: Where do the REST API endpoints live for Phase 5?

| Option | Description | Selected |
|--------|-------------|----------|
| New `services/api/` service | Dedicated FastAPI reading PG + ES; mirrors Phase 4 analyzer pattern; adds one pod | ✓ |
| Extend matchmaker + analyzer | No new service; couples public API to orchestration; violates per-service boundary | |
| Gateway-backed split | Matchmaker keeps /live*, api handles rest; Istio path routing; more complex | |

**User's choice:** New `services/api/` service (recommended).
**Notes:** Consistent with the pattern Phase 4 established (analyzer is its own service). Keeps matchmaker's hot path isolated from public query load.

### Q2: Where is the React dashboard SPA served from?

| Option | Description | Selected |
|--------|-------------|----------|
| nginx pod in chess-dashboard | Dedicated nginx:alpine in the namespace Phase 1 reserved for it | ✓ |
| FastAPI StaticFiles in api service | Co-located with api; one less pod but mixes concerns | |
| Istio Gateway + ConfigMap | No pod; loses nginx gzip/caching defaults | |

**User's choice:** nginx pod in `chess-dashboard` namespace (recommended).
**Notes:** Activates the namespace Phase 1 D-02 reserved specifically for the dashboard. Clean asset-serving concern split from Python API.

---

## Live Game Mechanism

### Q1: Where does 'live game' state come from?

| Option | Description | Selected |
|--------|-------------|----------|
| Matchmaker /live-games endpoint | Expose in-memory GameRunner state via new endpoint; no DB write on every move | ✓ |
| Per-move snapshot to DB/ES | Write live_games row/doc after each move; survives restarts; extra write load | |
| No live view | Dashboard shows completed games only; violates DASH-01 and Phase 5 success #4 | |

**User's choice:** Matchmaker exposes `/live-games` (recommended).
**Notes:** Single source of truth, no DB mutation cost, lines up with Phase 3 D-06 (in-progress state stays in memory).

### Q2: How does the dashboard receive live updates?

| Option | Description | Selected |
|--------|-------------|----------|
| HTTP polling | Dashboard polls every 1–2s; simple; no long-lived connections | ✓ |
| Server-Sent Events (SSE) | Streamed move events; more real-time; streaming code path + Istio complications | |
| WebSocket | Bidirectional; overkill for a read-only dashboard | |

**User's choice:** HTTP polling (recommended).
**Notes:** Games tick ~1s/move under default movetime, polling is trivial through Istio ambient, avoids long-lived connection lifecycle.

---

## Rating History Scope

### Q1: How to resolve ROADMAP Phase 5 success #2 ("rating history") vs Phase 4 D-07 (no history table)?

| Option | Description | Selected |
|--------|-------------|----------|
| Narrow to current standings only | No history chart; ROADMAP bullet becomes deferred; ANLYT-05 stays v2 | ✓ |
| Add lightweight history capture | New engine_rating_history table + analyzer snapshots + chart on standings; pulls v2 work forward | |
| Derive history from games | No new table; replay Elo math from games; query cost grows with N; couples API to Elo math | |

**User's choice:** Narrow Phase 5 to current standings only (recommended).
**Notes:** Preserves the minimal-scope pattern established in Phases 3–4. ROADMAP wording reinterpreted as "current standings snapshot". ANLYT-05 stays in v2.

---

## Dashboard IA & Scope

### Q1: Which dashboard pages ship in Phase 5?

| Option | Description | Selected |
|--------|-------------|----------|
| Live view (DASH-01 + DASH-04) | Responsive grid of mini-boards; single route covers live + multi-game | ✓ |
| Games list + replay (DASH-02) | /games list with filters + click-through to full replay with eval graph | ✓ |
| Standings (DASH-03) | Sortable table: rank, rating, W/D/L | ✓ |
| Head-to-head cross-table (DASH-05) | Matrix of engines × engines with W-D-L per pair | ✓ |

**User's choice:** All four pages selected.
**Notes:** Full DASH-01..05 coverage in Phase 5. Live + multi-game view collapsed into one responsive grid route.

### Q2: Navigation structure?

| Option | Description | Selected |
|--------|-------------|----------|
| Persistent top nav bar | Fixed top bar; Live \| Games \| Standings \| Cross-table; default = Live | ✓ |
| Sidebar nav | More dashboard-y; takes horizontal space live-view grid needs | |
| Single-page with sections | No routes; bad for bookmarking; scales poorly | |

**User's choice:** Persistent top nav bar (recommended).
**Notes:** Read-only observation app — clean, predictable, live view as home route because the arena's primary purpose is watching games.

---

## Closing

**Question:** Ready to write context, or explore more gray areas?
**User's choice:** Write context now (recommended).
**Notes:** Remaining items (PG vs ES routing, bulk PGN export shape, cross-table compute, API versioning, Tailwind + React Query) captured under Claude's Discretion in CONTEXT.md.

## Claude's Discretion

- PG vs ES routing rule (baseline: ES for list/filter/pagination, PG for detail/PGN/per-move/ratings)
- API versioning (`/api/v1/*` prefix)
- Pagination style (offset/limit)
- Cross-table computation (on-the-fly SQL aggregation, `GROUP BY white, black`)
- Bulk PGN export shape (streaming concatenated .pgn, filter-bound, hard cap)
- Live-games proxy wiring (api proxies matchmaker via httpx vs dashboard calls matchmaker directly)
- Live polling interval (default 1500ms)
- Frontend state/data lib (TanStack Query)
- Frontend styling (Tailwind)
- Charts (Recharts)
- Eval bar component (CSS gradient driven by eval_cp)
- Dashboard Dockerfile (multi-stage Vite build → nginx:alpine)
- Nginx config (SPA fallback, gzip, no TLS)
- API service Dockerfile / Helm chart (clone matchmaker/analyzer)
- Skaffold / Makefile integration
- Test strategy (follow Phase 3/4 patterns)

## Deferred Ideas

- ANLYT-05 rating history chart → stays v2
- ANLYT-06 blunder/brilliancy flags → stays v2
- SSE / WebSocket streaming → rejected in favor of polling
- Engine ratings ES index → Phase 5 keeps ratings PG-only
- Background job queue for bulk PGN export → synchronous streaming is enough
- Dark/light theme toggle → out of Phase 5 scope
- OpenAPI SDK generation → FastAPI auto-docs sufficient
- Authenticated admin endpoints → conflict with no-auth project stance
- Real-time streaming to external platforms → out of scope per PROJECT.md
