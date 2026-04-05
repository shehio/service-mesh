# Chess Engine Arena

## What This Is

A Kubernetes-native chess engine arena that wraps existing engines (Stockfish, Lc0, Komodo, and others) as microservices behind an Istio/Envoy service mesh. Engines play each other continuously in a rotating matchup system, while a suite of services records games, analyzes positions, tracks Elo ratings, and surfaces patterns — all observable through a web dashboard and REST API.

## Core Value

Engines play each other continuously and every game is recorded, analyzed, and queryable — if the arena is running, data is flowing.

## Requirements

### Validated

<!-- Shipped and confirmed valuable. -->

- [x] Local Kubernetes deployment (k3d) with Istio ambient mode — Validated in Phase 1: Foundation & Infrastructure
- [x] Istio/Envoy service mesh with mTLS between all namespaces — Validated in Phase 1: Foundation & Infrastructure
- [x] PostgreSQL and Elasticsearch deployed and accessible within the mesh — Validated in Phase 1: Foundation & Infrastructure
- [x] Wrap 5 chess engines (Stockfish, Ethereal, GNU Chess, Arasan, Lc0) as containerized microservices — Validated in Phase 2: Engine Wrapping & Game Loop
- [x] Complete game orchestration with all adjudication conditions — Validated in Phase 2: Engine Wrapping & Game Loop
- [x] Continuous matchmaking — engines rotate opponents and play non-stop — Validated in Phase 3: Matchmaking & Data Pipeline
- [x] Record all games (moves, results, metadata) in PostgreSQL — Validated in Phase 3: Matchmaking & Data Pipeline
- [x] Store analytics data in Elasticsearch for fast querying — Validated in Phase 3: Matchmaking & Data Pipeline
- [x] Threefold repetition detection during and after games — Validated in Phase 4: Analytics & Ratings
- [x] Per-move engine evaluation scores (centipawn data retrievable per move) — Validated in Phase 4: Analytics & Ratings
- [x] Elo rating system tracking engine strength over time — Validated in Phase 4: Analytics & Ratings
- [x] Opening statistics — ECO classification per game, win/draw/loss tracking per engine — Validated in Phase 4: Analytics & Ratings
- [x] REST API for programmatic access and automation — Validated in Phase 5: API & Dashboard
- [x] Web dashboard for watching games, viewing stats, and browsing history — Validated in Phase 5: API & Dashboard
- [x] Game replay — browse and replay recorded games move-by-move — Validated in Phase 5: API & Dashboard

### Active

<!-- Current scope. Building toward these. -->
- [ ] Blunder detection (post-game reference-engine analysis — ANLYT-06, deferred from Phase 4)
- [ ] Istio/Envoy service mesh with mTLS, traffic management, and observability
- [ ] Distributed tracing, metrics, and logging across all services
- [ ] Local Kubernetes deployment (minikube/kind/k3s) with path to cloud

### Out of Scope

- Human vs engine play — this is engine-vs-engine only
- Custom chess engine development — wrapping existing engines only
- Cloud deployment in v1 — local-first, cloud later
- Mobile app — web dashboard covers the UI need
- Real-time streaming of games to external platforms

## Context

- **Chess engines** communicate via UCI (Universal Chess Interface) protocol — services will wrap UCI stdin/stdout as gRPC or REST endpoints
- **Python** is the service language — strong chess library ecosystem (python-chess for move validation, PGN parsing, board representation)
- **PostgreSQL** stores game records (PGN, moves, results, player metadata) — structured, relational data
- **Elasticsearch** powers analytics queries (opening trends, Elo history, repetition patterns) — optimized for aggregation and search
- **Cassandra** may be considered later for high-volume time-series analytics if Elasticsearch doesn't scale
- **Istio/Envoy** provides the service mesh layer — part of the goal is learning service mesh patterns (observability, traffic control, circuit breaking)
- **Local K8s first** (minikube, kind, or k3s) — designed to be portable to cloud K8s later

## Constraints

- **Platform**: Kubernetes with Istio — all services must be mesh-compatible
- **Engines**: Must support UCI protocol (standard for chess engines)
- **Language**: Python for all custom services (matchmaker, analyzer, API, dashboard backend)
- **Storage**: PostgreSQL for games, Elasticsearch for analytics
- **Deployment**: Must run on a single developer machine via local K8s

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Wrap existing engines, not build custom | Leverage battle-tested engines; focus effort on infrastructure and analysis | — Pending |
| Python for services | Rich chess library ecosystem (python-chess), fast prototyping | — Pending |
| Postgres + Elasticsearch split | Relational for game records, search/aggregation for analytics | — Pending |
| Istio/Envoy service mesh | Learning goal + production-grade observability and traffic control | — Pending |
| Continuous play (not tournament) | Maximizes data generation; engines always producing games | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd:transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd:complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-04-05 after Phase 4 completion (analytics service deployed, Elo + ECO live on k3d)*
