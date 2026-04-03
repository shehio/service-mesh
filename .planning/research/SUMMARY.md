# Project Research Summary

**Project:** Chess Engine Arena
**Domain:** Chess Engine Arena / Kubernetes Service Mesh
**Researched:** 2026-04-03
**Confidence:** HIGH

## Executive Summary

The Chess Engine Arena is a Kubernetes-native platform that wraps existing UCI chess engines (Stockfish, Ethereal, GNU Chess, and others) as microservices behind an Istio service mesh, playing them against each other continuously while recording, analyzing, and surfacing game data through a web dashboard and REST API. Both the computer chess domain (UCI protocol, python-chess, established engines) and the cloud-native infrastructure domain (Kubernetes, Istio, PostgreSQL, Elasticsearch) are individually mature and well-documented. The novel engineering challenge is bridging them: turning UCI stdin/stdout text-protocol processes into mesh-aware, observable microservices. No established reference architecture exists for this specific combination, but the individual components compose cleanly.

The recommended approach is a Python 3.13 + FastAPI microservice stack, using python-chess as the undisputed chess domain library. Each engine runs in a single container with a Python wrapper translating HTTP requests into UCI commands. A central Game Manager orchestrates move-by-move play between engine services, while a Result Writer persists completed games to PostgreSQL (source of truth) and syncs analytics data to Elasticsearch 8.x (read-optimized store). Istio provides mTLS, traffic management, and observability across all services. The local Kubernetes environment should use k3d (lightest overhead, official Istio support) with Istio in ambient mode (GA since 1.24, eliminates ~600MB of sidecar RAM overhead -- essential for running 10+ pods locally). REST is recommended over gRPC for all internal communication in v1: the payloads are tiny (FEN strings, UCI moves), REST is simpler to debug, and Istio has better out-of-the-box HTTP observability. gRPC can be introduced later as a learning exercise.

The top risks are local resource exhaustion (full stack needs 12-16GB RAM), Lc0's GPU dependency making it impractical for CPU-only local development, UCI subprocess lifecycle management (zombie processes when containers restart), and the dual-write consistency problem between PostgreSQL and Elasticsearch. All are well-understood with documented mitigations. The project should start with 2-3 CPU-only engines, defer Lc0, use standard Elo over Glicko-2 for engine rating (engines have fixed strength, making Glicko-2's rating deviation concept meaningless), and treat Elasticsearch as a derived store that can be rebuilt from PostgreSQL at any time.

## Key Findings

### Recommended Stack

The stack is centered on Python 3.13 with FastAPI for all backend services, deployed on k3d (Kubernetes via k3s in Docker) with Istio 1.29.x in ambient mode. The python-chess library (1.11.2) is the definitive Python chess library with no serious alternative -- it handles UCI engine communication, board representation, move validation, PGN generation, and threefold repetition detection. Package management uses uv (10-100x faster than pip, the 2026 community consensus). Docker images use multi-stage builds with python:3.13-slim-bookworm as the base.

**Core technologies:**
- **k3d + Istio 1.29 ambient mode**: Lightest local K8s with production-grade service mesh. Ambient eliminates per-pod sidecar overhead.
- **Python 3.13 + FastAPI**: Async-native microservice framework with auto-generated OpenAPI docs and Pydantic v2 validation.
- **python-chess 1.11.2**: UCI engine communication, board logic, PGN, FEN. The single most critical library.
- **PostgreSQL 17 (CloudNativePG operator)**: Source of truth for games, moves, ratings. Managed declaratively on K8s.
- **Elasticsearch 8.x (ECK 2.x operator)**: Analytics aggregations, opening trends, search. Must use 8.x, not 9.x (breaking Python client incompatibility).
- **SQLAlchemy 2.0 + asyncpg**: Async ORM layer. asyncpg is 5x faster than psycopg3 for async PostgreSQL.
- **React 19 + Vite + TypeScript**: Dashboard SPA with react-chessboard for board display and Recharts for data visualization.
- **OpenTelemetry + Prometheus + Grafana + Kiali**: Full observability stack, integrating with Istio's native telemetry.
- **Helm 4**: K8s package management. Use a library chart for shared microservice templates across engine deployments.

**Critical version constraints:** Elasticsearch Python client version must match server major version (8.x client for 8.x server). Istio 1.29 requires Kubernetes 1.31-1.35. CloudNativePG 1.29 supports PostgreSQL 17.

### Expected Features

Feature research was mapped against TCEC (gold standard for engine tournaments), cutechess-cli (de facto automated testing tool), CCRL (community rating methodology), and Lichess (analysis UX benchmark). The critical path is: UCI communication -> game adjudication -> time control -> matchmaking -> game recording -> everything else.

**Must have (table stakes):**
- UCI protocol communication wrapping engines as microservices (T1)
- Correct game adjudication: checkmate, stalemate, threefold/fivefold repetition, fifty/seventy-five move rule (T2)
- Time control management, starting with fixed movetime, graduating to classical wtime/btime (T3)
- PGN game recording with Seven Tag Roster and engine eval comments (T4)
- Elo rating system tracking engine strength over time (T5)
- Continuous matchmaking with round-robin rotation and color alternation (T6)
- Game replay with move-by-move navigation in browser (T7)
- Live dashboard showing current game in progress (T8)
- REST API for programmatic access (T9)
- Per-move engine evaluation capture from UCI info lines (T10)

**Should have (differentiators):**
- Per-move evaluation graph with blunder/mistake/inaccuracy classification (D1)
- Head-to-head cross table with W-D-L records (D3)
- Elo rating history over time (D4)
- Draw and resignation adjudication to prevent 200-move shuffling games (D7, D8)
- Service mesh observability dashboard -- unique to this project (D6)
- Distributed tracing showing a game's lifecycle across services (D10)

**Defer (v2+):**
- Opening statistics per engine (D2) -- needs ECO lookup table and substantial game volume
- Full blunder detection via post-game re-analysis (D5) -- computationally expensive
- Opening book control (D9) -- standard starting position is fine for v1
- Endgame tablebase integration (D12) -- nice-to-have, 5-piece tables are ~1GB
- Multi-game view (D11) -- only relevant at scale
- Lc0 engine -- deferred until GPU-capable environment is available

### Architecture Approach

The system follows a microservice-per-engine pattern with a central Game Manager mediating all moves. Engines are stateless move-generators that know nothing about their opponents. The Game Manager holds per-game state, alternates requests between engine services, checks termination conditions, and hands completed games to a Result Writer for persistence. A CQRS-style data split routes writes to PostgreSQL and analytics queries to Elasticsearch, with a simple polling sync (not Kafka/Debezium -- overkill at this scale) keeping ES in sync. A single `engine-wrapper` codebase is deployed N times with different engine binaries and UCI configurations via environment variables, avoiding code duplication.

**Major components:**
1. **Engine Wrapper (x3-5)** -- Wraps a UCI engine binary as an HTTP endpoint via python-chess async API. One container per engine, one game at a time per container.
2. **Game Manager** -- Orchestrates a single game: alternates move requests between engines, validates moves, detects game termination, captures per-move evaluations.
3. **Matchmaker** -- Selects next engine pair via round-robin rotation, ensures fair color alternation, tracks games-played per pairing.
4. **Result Writer** -- Persists completed games to PostgreSQL (INSERT) and syncs to Elasticsearch (INDEX). Single point of write coordination.
5. **Rating Service** -- Calculates Elo updates after each game, maintains historical rating snapshots.
6. **REST API** -- FastAPI external API serving game data, ratings, and analytics to the dashboard and external consumers.
7. **Web Dashboard** -- React 19 SPA for live game viewing, game replay, eval graphs, standings, and cross-tables.
8. **Istio Gateway** -- Ingress, TLS termination, external routing via Kubernetes Gateway API.

### Critical Pitfalls

Research identified 6 critical pitfalls, 3 integration gotchas, 3 performance traps, and 3 security mistakes. The top 5 that must shape the roadmap:

1. **Local K8s resource exhaustion (P6)** -- Full stack needs 12-16GB RAM. Mitigate: use k3d (not minikube), Istio ambient mode (not sidecar), start with 2-3 engines, run ES as single-node with 512MB heap. Calculate RAM budget before writing the first manifest.
2. **UCI subprocess zombie processes (P2)** -- Engine subprocesses leak when Python wrappers crash or K8s kills pods. Mitigate: use python-chess async context managers, register SIGTERM handlers, use tini/dumb-init as container entrypoint, set preStop hooks.
3. **Lc0 GPU dependency (P1)** -- Lc0 is 1000x slower on CPU than GPU, producing meaningless matchup data. Mitigate: exclude Lc0 from v1, use only CPU-only engines (Stockfish, Ethereal, GNU Chess, etc.).
4. **Dual-write inconsistency between PostgreSQL and Elasticsearch (P4)** -- If one write fails, stores diverge. Mitigate: PostgreSQL is always source of truth, ES is derived. Use a background polling sync, not synchronous dual writes. ES can be rebuilt from PostgreSQL at any time.
5. **Unfair time controls (P5)** -- Fixed movetime benefits engines with higher nodes/sec. Mitigate: use realistic wtime/btime/winc/binc time controls, standardize CPU/memory allocation per engine via K8s resource limits, document time control alongside all Elo data.

## Implications for Roadmap

Based on combined research across all four documents, the project has a clear dependency chain: infrastructure -> engines -> game loop -> data pipeline -> UI -> mesh mastery -> advanced features. The architecture research and features research independently arrived at nearly identical phase structures, validating this ordering.

### Phase 1: Foundation and Infrastructure

**Rationale:** Everything depends on a running Kubernetes cluster with databases. This phase also forces the critical RAM budget calculation that prevents P6 (resource exhaustion) from derailing later phases.

**Delivers:** Working k3d cluster with Istio ambient mode, PostgreSQL (via CloudNativePG), Elasticsearch 8.x (single-node, 512MB heap), namespace configuration, mTLS enabled, basic Helm chart structure.

**Addresses features:** None directly -- this is pure infrastructure. But it unblocks every subsequent phase.

**Avoids pitfalls:** P6 (resource exhaustion) by choosing k3d + ambient mode and calculating resource budgets upfront. SM-3 (credentials in plain text) by setting up K8s Secrets from day one.

### Phase 2: Engine Wrapping and Core Game Loop

**Rationale:** This is the core novel engineering and the highest-risk phase. UCI subprocess lifecycle management (P2) is the hardest integration problem in the project. Getting engines playing and recording games is the project's core value: "if the arena is running, data is flowing."

**Delivers:** 2-3 engine wrapper services (Stockfish + 1-2 CPU-only alternatives), Game Manager, Matchmaker with round-robin rotation, basic game completion flow. Engines play continuous games against each other.

**Addresses features:** T1 (UCI communication), T2 (game adjudication), T3 (time control -- start with fixed movetime), T6 (continuous matchmaking), T10 (eval capture during play).

**Avoids pitfalls:** P1 (Lc0 GPU) by starting with CPU-only engines. P2 (zombies) with async context managers, tini, SIGTERM handlers. PT-1 (hash vs memory) by calculating container memory limits from UCI Hash settings. PT-3 (CPU throttling) by setting appropriate resource requests. IG-2 (async/sync confusion) by using python-chess async API exclusively. SM-1 (root containers) by configuring non-root users in Dockerfiles. TD-1 (hardcoded config) by externalizing engine settings to ConfigMaps.

### Phase 3: Data Pipeline and Persistence

**Rationale:** Once games are being played, they must be recorded and rated. This phase establishes PostgreSQL as source of truth and Elasticsearch as derived analytics store -- the CQRS split that prevents the dual-write problem (P4).

**Delivers:** Result Writer service, PostgreSQL schema (games, moves, engines, ratings, rating_history), Elasticsearch indices, background ES sync, Elo rating calculations, PGN generation and storage.

**Addresses features:** T4 (PGN recording), T5 (Elo ratings), D4 (Elo history -- comes nearly free with rating snapshots), D7/D8 (draw/resignation adjudication -- improves game throughput).

**Avoids pitfalls:** P4 (dual-write) by treating ES as derived store with async polling sync. P5 (unfair time controls) by implementing proper wtime/btime in this phase. PT-2 (ES backpressure) by batching game data and indexing after completion, never during play. TD-3 (idempotent completion) by using game IDs as idempotency keys.

### Phase 4: API and Dashboard

**Rationale:** API-first development is more testable. The dashboard is a consumer of everything built in Phases 1-3. Building it fourth means the backend is proven and data is flowing before investing in UI.

**Delivers:** REST API (FastAPI) with endpoints for games, engines, ratings, PGN downloads. React 19 dashboard with live game view (WebSocket/SSE), game replay with chessboard, eval graph, cross-table, Elo charts.

**Addresses features:** T7 (game replay), T8 (dashboard with live view), T9 (REST API), D1 (eval graph), D3 (cross-table).

**Avoids pitfalls:** Building UI before data pipeline is proven. Incomplete game replay handling (the "Looks Done But Isn't" checklist item -- must handle aborted games gracefully).

### Phase 5: Service Mesh Mastery

**Rationale:** Istio is installed in Phase 1 for mTLS and basic mesh networking, but advanced mesh features (traffic management, circuit breaking, fault injection, full observability) require a working multi-service system to observe and manage meaningfully. This is where the infrastructure learning goal becomes the focus.

**Delivers:** Istio traffic management (canary deployments, fault injection, retry policies, circuit breaking), full observability stack (Grafana dashboards for chess-specific metrics, Kiali service topology, distributed tracing per game via Jaeger/Tempo), custom Prometheus metrics (games/hour, engine latency, Elo trends).

**Addresses features:** D6 (mesh observability dashboard), D10 (distributed tracing per game -- trace a game's lifecycle from matchmaker to engines to recorder).

**Avoids pitfalls:** Premature mesh complexity before core chess logic is solid. Istio trace propagation must be validated end-to-end (the "Looks Done But Isn't" item -- traces must span the full lifecycle, not just individual service hops). IG-1 (port naming) should have been addressed in Phase 2, but verify here.

### Phase 6: Advanced Features and Polish

**Rationale:** These features depend on accumulated game data and proven infrastructure. Opening statistics need hundreds of games. Blunder detection needs reliable evaluation data. Tablebases and opening books are value-adds that improve game quality but are not essential.

**Delivers:** Opening book support (D9), opening statistics per engine (D2), blunder/brilliancy detection (D5), endgame tablebase integration (D12), additional engines including Lc0 if GPU available, multi-game view (D11).

**Addresses features:** D2, D5, D9, D11, D12, plus engine roster expansion.

**Avoids pitfalls:** Adding complexity before the foundation is solid. D5 (full blunder detection) requires post-game re-analysis which is computationally expensive -- start with the simpler eval-delta approach using playing engines' own evaluations.

### Phase Ordering Rationale

- **Infrastructure first** because every service depends on k3d, Istio, PostgreSQL, and Elasticsearch being operational. Resource planning at this stage prevents cascading failures later.
- **Engines second** because the UCI subprocess bridge is the project's unique engineering challenge and the single highest-risk component. If this does not work cleanly, the entire project stalls.
- **Data pipeline third** because games must be persisted before they can be analyzed, rated, or displayed. The CQRS architecture decision (PG source of truth, ES derived) must be established before any analytics code is written.
- **Dashboard fourth** because API-first development is more testable and the UI is purely a consumer of backend data. Delaying UI until data flows correctly avoids building against imagined APIs.
- **Mesh mastery fifth** because advanced Istio features (traffic management, fault injection, distributed tracing) only provide learning value when there is a real multi-service system to observe. A mesh with no traffic is not instructive.
- **Advanced features last** because they depend on accumulated game data and proven infrastructure. They are value multipliers, not core functionality.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 2 (Engine Wrapping):** Highest-risk phase. UCI subprocess lifecycle (signal handling, tini/dumb-init, async cleanup) is the novel engineering challenge. python-chess async patterns with FastAPI need careful testing. Recommend `/gsd:research-phase` before planning.
- **Phase 3 (Data Pipeline):** Elasticsearch 8.x async Python client bulk indexing patterns. Elo K-factor tuning for engine play (different from human play). Recommend brief research.
- **Phase 4 (Dashboard):** FastAPI WebSocket/SSE through Istio ambient mode for live game updates. react-chessboard integration with chess.js for client-side PGN replay. May need research.
- **Phase 5 (Mesh Mastery):** Istio ambient mode waypoint proxy configuration for L7 traffic policies. OpenTelemetry trace propagation through HTTP (not gRPC) in Python services. Likely needs research.

Phases with standard patterns (skip dedicated research):
- **Phase 1 (Foundation):** k3d setup, Istio install, CloudNativePG, ECK are all well-documented with official guides. Standard infrastructure.
- **Phase 6 (Advanced Features):** ECO classification, Polyglot book reading, Syzygy tablebase integration are all documented in python-chess and chessprogramming.org. Standard chess domain patterns.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All libraries verified on PyPI with current versions. python-chess, FastAPI, SQLAlchemy, asyncpg are established and well-maintained. Istio 1.29 and ambient mode verified against official docs. |
| Features | HIGH | Mapped against 4 established platforms (TCEC, cutechess-cli, CCRL, Lichess). Clear table stakes vs differentiators. Feature dependency graph is well-understood. |
| Architecture | HIGH | Microservice patterns are standard. UCI bridge is straightforward given python-chess's async API. CQRS split is textbook. Build order validated independently by both architecture and features research. |
| Pitfalls | HIGH | Chess-domain pitfalls verified against UCI spec and python-chess docs. K8s/Istio pitfalls verified against official troubleshooting guides. Resource calculations based on documented component requirements. |

**Overall confidence:** HIGH

### Conflicts Resolved

Two conflicts between research documents required resolution:

1. **Istio sidecar vs ambient mode.** ARCHITECTURE.md recommends sidecar mode for learning purposes. STACK.md recommends ambient mode for resource savings. **Resolution: Use ambient mode.** The resource savings (up to 90% proxy overhead reduction) are critical for local development with 10+ pods. Ambient mode is GA/Stable since Istio 1.24 and is the recommended path for all new deployments per Istio's 2025-2026 roadmap. The learning value is comparable -- mesh concepts (mTLS, traffic policies, observability) work identically. Sidecar concepts can be studied through documentation. The 600MB+ RAM savings from eliminating per-pod Envoy proxies directly addresses the most critical pitfall (P6, resource exhaustion).

2. **Glicko-2 vs standard Elo.** STACK.md recommends Glicko-2 via the elote library for richer dashboard data (rating deviation, volatility). FEATURES.md lists Glicko-2 as an anti-feature (A8) because chess engines have fixed strength and rating deviation is meaningless. **Resolution: Use standard Elo.** FEATURES.md is correct that Glicko-2's rating deviation concept is designed for human players whose skill varies and whose rating reliability degrades with inactivity. Engines play continuously at fixed strength, making deviation and volatility metrics noise, not signal. Standard Elo with an appropriate K-factor (lower than human play, since engine strength is consistent) is simpler and more appropriate. The elote library can still be used for basic Elo calculations, or implement Elo directly (it is a simple formula).

3. **gRPC vs REST for internal communication.** STACK.md recommends gRPC for internal service-to-service communication. ARCHITECTURE.md recommends REST everywhere for simplicity and better Istio observability. **Resolution: Use REST for v1.** The payloads are tiny (FEN strings are ~80 bytes, UCI moves are 4-5 bytes). Protobuf overhead savings are negligible at this scale. REST is simpler to debug (curl/httpie), FastAPI generates it natively, and Istio has better out-of-the-box HTTP metrics than gRPC. gRPC can be introduced in Phase 5 or 6 as a learning exercise for a single service pair.

### Gaps to Address

- **Engine roster finalization:** Komodo/Dragon is commercial. The final list of 5-6 open-source engines needs confirmation. Strong candidates: Stockfish 18, Ethereal, GNU Chess 6.2, Crafty, Arasan, RubiChess. Validate UCI compatibility and containerization feasibility during Phase 2 planning.
- **elote library maintenance status:** Last update and community activity need verification. If unmaintained, Elo calculation is simple enough to implement directly (~20 lines of Python).
- **Helm 4 chart compatibility:** Helm 4 released Nov 2025. Verify that kube-prometheus-stack, ECK 2.x, and CloudNativePG Helm charts support Helm 4. Fallback to Helm 3 if compatibility issues arise.
- **WebSocket/SSE through Istio ambient mode:** Live game viewing (T8) requires real-time updates. WebSocket upgrade handling through Istio's ztunnel (L4) should work transparently, but waypoint proxies (L7) may need configuration. Research during Phase 4 planning.
- **Elo K-factor for engine play:** Standard human K-factors (10-40) may not be appropriate. CCRL and TCEC use Ordo or BayesElo rather than K-factor Elo. Research during Phase 3 planning whether to use simple K-factor Elo or implement Ordo-style maximum likelihood estimation.

## Sources

### Primary (HIGH confidence)
- [Istio Official Documentation](https://istio.io/latest/docs/) -- Ambient mode, supported releases, platform setup (k3d), traffic management, security
- [python-chess Documentation](https://python-chess.readthedocs.io/) -- UCI engine API, async support, board representation, PGN, Syzygy
- [FastAPI Documentation](https://fastapi.tiangolo.com/) -- Release notes, async patterns, WebSocket support
- [Kubernetes Official Documentation](https://kubernetes.io/docs/) -- Probes, resource management, sidecar containers KEP
- [PostgreSQL 17](https://www.postgresql.org/docs/17/) / [CloudNativePG](https://cloudnative-pg.io/) -- Database and operator documentation
- [Elasticsearch 8.x](https://www.elastic.co/docs/) / [ECK Operator](https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s) -- Search/analytics and K8s operator
- [OpenTelemetry Python SDK](https://opentelemetry.io/docs/languages/python/) -- Distributed tracing instrumentation
- PyPI package registries for all Python dependencies (versions verified)

### Secondary (MEDIUM confidence)
- [TCEC](https://tcec.chessdom.com/) / [cutechess-cli](https://github.com/cutechess/cutechess) / [CCRL](https://www.chessprogramming.org/CCRL) -- Feature landscape and competitive analysis
- [Chessprogramming Wiki](https://www.chessprogramming.org/) -- UCI protocol, ECO classification, engine rating methodologies
- Community blog posts on Istio ambient vs sidecar comparison, local K8s benchmarks, Python Docker base images
- npm registry for react-chessboard (5.10.0) and chess.js

### Tertiary (LOW confidence)
- elote library for Elo/Glicko-2 calculations -- maintenance status unverified
- Crafty and GNU Chess containerization -- less current documentation available
- Helm 4 compatibility with ecosystem charts -- recently released, adoption still in progress

---
*Research completed: 2026-04-03*
*Ready for roadmap: yes*
