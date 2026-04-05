# Roadmap: Chess Engine Arena

## Overview

This roadmap delivers a Kubernetes-native chess engine arena from infrastructure through full observability. The dependency chain is clear: infrastructure enables engines, engines produce games, games need recording, recorded data needs analysis, analysis needs surfacing through API and dashboard, and the full multi-service system enables meaningful service mesh mastery. Each phase delivers a coherent, verifiable capability that builds on the previous.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation & Infrastructure** - Local K8s cluster with Istio mesh, databases, and deployment scaffolding
- [x] **Phase 2: Engine Wrapping & Game Loop** - UCI engines running as microservices, playing complete games with correct adjudication (completed 2026-04-04)
- [ ] **Phase 3: Matchmaking & Data Pipeline** - Continuous automated matchmaking with full game recording and persistence
- [ ] **Phase 4: Analytics & Ratings** - Elo ratings, evaluation analysis, opening statistics, and repetition detection
- [x] **Phase 5: API & Dashboard** - REST API for programmatic access and web dashboard for viewing games, stats, and history (completed 2026-04-05)
- [ ] **Phase 6: Service Mesh Observability** - Distributed tracing, metrics dashboards, circuit breaking, and traffic management

## Phase Details

### Phase 1: Foundation & Infrastructure
**Goal**: A running local Kubernetes cluster with Istio service mesh, PostgreSQL, Elasticsearch, and deployment scaffolding ready for services
**Depends on**: Nothing (first phase)
**Requirements**: INFRA-01, INFRA-02, INFRA-03
**Success Criteria** (what must be TRUE):
  1. A k3d cluster is running locally with Istio ambient mode installed and mTLS enforced between namespaces
  2. PostgreSQL is deployed via CloudNativePG operator and accepting connections from within the cluster
  3. Elasticsearch 8.x is deployed as a single-node instance and responding to health checks
  4. A test pod deployed into the mesh can communicate with both databases through Istio mTLS
  5. Resource usage stays within a documented RAM budget (target: under 6GB for infrastructure alone)
**Plans**: 3 plans

Plans:
- [x] 01-01-PLAN.md — Cluster bootstrap with k3d, Istio ambient mode, namespaces, STRICT mTLS, Gateway API, and Makefile
- [x] 01-02-PLAN.md — CloudNativePG and ECK operators, PostgreSQL 17 and Elasticsearch 8.x deployment
- [x] 01-03-PLAN.md — Helm library chart, test service, Skaffold, full pipeline validation

### Phase 2: Engine Wrapping & Game Loop
**Goal**: UCI chess engines running as containerized microservices that play complete games against each other with correct adjudication of all game-ending conditions
**Depends on**: Phase 1
**Requirements**: ENG-01, ENG-02, ENG-03, ENG-04, GAME-01, GAME-02, GAME-03, GAME-04, GAME-05
**Success Criteria** (what must be TRUE):
  1. At least 3 different UCI engines (Stockfish + 2 others) are deployed as K8s services and respond to move requests via REST API
  2. A game manager can orchestrate a full game between any two engine services, alternating moves until a terminal condition is reached
  3. All game-ending conditions are correctly detected: checkmate, stalemate, threefold/fivefold repetition, fifty/seventy-five move rule, insufficient material, draw adjudication, resignation adjudication
  4. Engine containers handle SIGTERM cleanly with no zombie UCI processes left behind after pod restarts
  5. Games complete under both fixed movetime and classical time controls (wtime/btime with increment)
**Plans**: 5 plans

Plans:
- [x] 02-01-PLAN.md — Shared engine wrapper Python service and 6 engine Dockerfiles (Stockfish, Ethereal, GNU Chess, Arasan, RubiChess, Crafty)
- [x] 02-02-PLAN.md — Game manager service with full adjudication logic (checkmate, stalemate, repetition, move rules, draw/resign adjudication)
- [x] 02-03-PLAN.md — Helm charts for all 6 engine services
- [x] 02-04-PLAN.md — Game manager Helm chart, Skaffold config for all services, Makefile targets
- [x] 02-05-PLAN.md — Deployment verification and human checkpoint for end-to-end game execution

### Phase 3: Matchmaking & Data Pipeline
**Goal**: Engines play continuously through automated matchmaking while every game is recorded in PostgreSQL and synced to Elasticsearch
**Depends on**: Phase 2
**Requirements**: MATCH-01, MATCH-02, MATCH-03, MATCH-04, DATA-01, DATA-02, DATA-03, DATA-04, DATA-05
**Success Criteria** (what must be TRUE):
  1. A matchmaker service continuously pairs engines using round-robin rotation, alternating colors fairly, with no manual intervention needed to start new games
  2. Every completed game is stored in PostgreSQL with valid PGN (Seven Tag Roster), per-move evaluation data (centipawn, depth, PV), and correct metadata
  3. Game data is asynchronously synced from PostgreSQL to Elasticsearch and is queryable in ES within a reasonable delay
  4. Games can start from curated opening book positions (Polyglot .bin format) rather than only the standard starting position
  5. Syzygy 5-piece endgame tablebases are mounted as K8s volumes and configured for engine use via UCI SyzygyPath
**Plans**: 4 plans

Plans:
- [x] 03-01-PLAN.md — Matchmaker core modules: config, engine pool, scheduler, opening book, game subpackage (adapted from game-manager)
- [x] 03-02-PLAN.md — Data pipeline: SQLAlchemy ORM models, Alembic migrations, persistence layer, ES sync worker
- [x] 03-03-PLAN.md — Integration: main.py wiring, Dockerfile, Helm chart, chess-common volume support, Syzygy mounts, Skaffold/bootstrap updates
- [x] 03-04-PLAN.md — Deployment verification: deploy to K8s, run migrations, human checkpoint for end-to-end validation

### Phase 4: Analytics & Ratings
**Goal**: Every game contributes to engine Elo ratings, and game data is analyzed for evaluation trends, opening patterns, and repetition occurrences
**Depends on**: Phase 3
**Requirements**: ANLYT-01, ANLYT-02, ANLYT-03, ANLYT-04
**Success Criteria** (what must be TRUE):
  1. Each engine has an Elo rating that updates after every completed game, reflecting relative strength
  2. Per-move evaluation data for any game can be retrieved as a centipawn curve over move number
  3. Opening statistics are available per engine, showing win/draw/loss rates classified by ECO code (A00-E99)
  4. Threefold repetition occurrences are detected and reported both during games (for adjudication) and after games (for analysis)
**Plans**: 4 plans

Plans:
- [x] 04-01-PLAN.md — Analyzer scaffold, shared ORM extension (EngineRatingModel + processed_at), Alembic migration 0004, Wave 0 test stubs
- [x] 04-02-PLAN.md — Elo math module (inline, K=32, initial=1500) with full unit test coverage
- [x] 04-03-PLAN.md — ECO classifier with bundled Lichess CC0 TSV data + Zobrist hash lookup
- [x] 04-04-PLAN.md — Processor, backfill loop, FastAPI app, matchmaker push integration, Helm chart, Skaffold wiring

### Phase 5: API & Dashboard
**Goal**: All arena data is accessible through a REST API and viewable through a web dashboard with live games, replay, standings, and cross-tables
**Depends on**: Phase 4
**Requirements**: API-01, API-02, API-03, API-04, API-05, DASH-01, DASH-02, DASH-03, DASH-04, DASH-05
**Success Criteria** (what must be TRUE):
  1. REST API serves game lists with pagination and filtering by engine, date, opening, and result, plus individual game details with PGN and per-move evaluations
  2. REST API serves engine ratings, standings, rating history, opening statistics, and head-to-head cross-table data
  3. PGN files can be downloaded for individual games and exported in bulk via the API
  4. Web dashboard shows a live game in progress with board visualization, engine names, move list, and eval bar, plus a multi-game view when concurrent games are running
  5. Users can browse completed games and replay them move-by-move with a chessboard, and view Elo standings and head-to-head cross-tables
**Plans**: 5 plans
**UI hint**: yes

Plans:
- [x] 05-01-api-scaffold-pg-endpoints-PLAN.md — Wave 1: services/api/ scaffold cloned from analyzer + Dockerfile + PG-backed routers (game detail, single PGN, standings, cross-table, openings)
- [x] 05-02-games-list-live-games-PLAN.md — Wave 2: matchmaker LiveGameRegistry + /live-games + api ES-backed games list + bulk streaming PGN export + live-games proxy router
- [x] 05-03-dashboard-scaffold-PLAN.md — Wave 1: services/dashboard/ Vite 6 + React 19 + TS 5 + Tailwind 4 + Vitest scaffold + ChessBoardViewer wrapper + router shell + api hook layer
- [x] 05-04-dashboard-pages-PLAN.md — Wave 2: 5 real page components (Live, Games list, Game detail, Standings, Cross-table) + LiveGameTile + ReplayControls + EvalChart
- [x] 05-05-deployment-verification-PLAN.md — Wave 3: dashboard Dockerfile (nginx:alpine) + api/dashboard Helm charts + Skaffold + Istio HTTPRoute replacement + Makefile smoke-phase5 + human checkpoint

### Phase 6: Service Mesh Observability
**Goal**: Full Istio observability stack with distributed tracing per game lifecycle, custom metrics dashboards, and production-grade traffic management
**Depends on**: Phase 5
**Requirements**: INFRA-04, INFRA-05, INFRA-06
**Success Criteria** (what must be TRUE):
  1. Prometheus collects metrics from all services and Grafana dashboards display chess-specific metrics (games/hour, engine latency, Elo trends)
  2. Kiali shows the full service topology with live traffic flow between matchmaker, engines, game manager, and data stores
  3. A complete game lifecycle can be traced end-to-end in Jaeger -- from matchmaker pairing through engine moves to database recording
  4. Circuit breaking and retry policies are active between services via Istio traffic management, preventing cascade failures when a service is unhealthy
**Plans**: TBD

Plans:
- [ ] 06-01: TBD
- [ ] 06-02: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4 -> 5 -> 6

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation & Infrastructure | 3/3 | Complete | 2026-04-03 |
| 2. Engine Wrapping & Game Loop | 5/5 | Complete   | 2026-04-04 |
| 3. Matchmaking & Data Pipeline | 0/4 | Planned | - |
| 4. Analytics & Ratings | 0/4 | Planned | - |
| 5. API & Dashboard | 0/3 | Not started | - |
| 6. Service Mesh Observability | 0/2 | Not started | - |
