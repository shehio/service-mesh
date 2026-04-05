# Requirements: Chess Engine Arena

**Defined:** 2026-04-03
**Core Value:** Engines play each other continuously and every game is recorded, analyzed, and queryable

## v1 Requirements

Requirements for initial release. Each maps to roadmap phases.

### Engine Wrapping

- [x] **ENG-01**: Wrap 5-6 existing UCI chess engines (Stockfish, Ethereal, GNU Chess, Arasan, RubiChess, Crafty) as containerized microservices
- [x] **ENG-02**: Engine services accept move requests via REST API and return UCI bestmove responses
- [x] **ENG-03**: Engine services handle UCI lifecycle correctly (init, isready, position, go, quit) with proper subprocess management
- [x] **ENG-04**: Engine containers include tini/dumb-init for signal forwarding to prevent zombie processes

### Game Management

- [x] **GAME-01**: Game manager orchestrates full games between two engines (alternating moves until game ends)
- [x] **GAME-02**: Correct adjudication of all game-ending conditions: checkmate, stalemate, threefold repetition, fivefold repetition (auto-draw), fifty-move rule, seventy-five-move rule (auto-draw), insufficient material
- [x] **GAME-03**: Time control management supporting fixed movetime and classical time controls (wtime/btime with increment)
- [x] **GAME-04**: Score-based draw adjudication (both engines eval near 0 for N consecutive moves)
- [x] **GAME-05**: Resignation adjudication (one engine eval below threshold for N consecutive moves)

### Matchmaking

- [x] **MATCH-01**: Continuous matchmaking service that rotates opponents automatically
- [x] **MATCH-02**: Round-robin pairing ensuring every engine plays every other engine equally
- [x] **MATCH-03**: Color alternation — each pairing plays equal white/black games for fair Elo
- [x] **MATCH-04**: Opening book support — start games from curated positions using Polyglot (.bin) or PGN opening books

### Data Storage

- [x] **DATA-01**: Record all games in PostgreSQL with valid PGN including Seven Tag Roster (Event, Site, Date, Round, White, Black, Result)
- [x] **DATA-02**: Store per-move engine evaluation data (centipawn score, depth, PV line, nodes, NPS) alongside game records
- [x] **DATA-03**: Sync game and analytics data to Elasticsearch for fast aggregation queries
- [x] **DATA-04**: PostgreSQL is sole source of truth — Elasticsearch populated via async sync (no dual-write)
- [x] **DATA-05**: Syzygy endgame tablebase integration (5-piece) mounted as K8s volume, configured per engine via UCI SyzygyPath

### Analytics

- [x] **ANLYT-01**: Elo rating system calculating engine strength from game results, updated after each game
- [x] **ANLYT-02**: Per-move evaluation graph showing centipawn eval curve over move number for each game
- [x] **ANLYT-03**: Opening statistics per engine — win/draw/loss rates classified by ECO code (A00-E99)
- [x] **ANLYT-04**: Threefold repetition detection and reporting during and after games

### Dashboard

- [x] **DASH-01**: Web dashboard showing live game in progress with board, engine names, move list, and eval bar
- [x] **DASH-02**: Game replay — browse completed games and step through moves with chessboard visualization
- [x] **DASH-03**: Elo standings page showing all engine ratings and rankings
- [x] **DASH-04**: Multi-game view showing multiple boards simultaneously when concurrent games are running
- [x] **DASH-05**: Head-to-head cross table showing W-D-L records between all engine pairs

### API

- [x] **API-01**: REST API to list games with pagination, filter by engine, date range, opening, and result
- [x] **API-02**: REST API to get game details including PGN, moves, and per-move evaluations
- [x] **API-03**: REST API to get engine ratings, standings, and rating history
- [x] **API-04**: REST API to get opening statistics and cross-table data
- [x] **API-05**: PGN download endpoint for individual games and bulk export

### Infrastructure

- [x] **INFRA-01**: Kubernetes deployment manifests for all services, databases, and supporting infrastructure
- [x] **INFRA-02**: Istio service mesh with mTLS between all services
- [x] **INFRA-03**: Local K8s setup (k3d) with documented resource requirements (12-16GB RAM)
- [ ] **INFRA-04**: Istio observability stack — Prometheus metrics, Grafana dashboards, Kiali service graph
- [ ] **INFRA-05**: Distributed tracing per game lifecycle via Jaeger — trace from matchmaker through engines to database
- [ ] **INFRA-06**: Circuit breaking and retry policies between services via Istio traffic management

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Advanced Analytics

- **ANLYT-05**: Elo rating history over time — track and chart rating convergence
- **ANLYT-06**: Blunder/brilliancy detection — flag large eval drops with post-game reference engine analysis
- **ANLYT-07**: SPRT (Sequential Probability Ratio Test) for A/B testing engine configuration changes

### Advanced Engine Features

- **ENG-05**: Lc0 (neural network engine) support with GPU passthrough
- **ENG-06**: Chess960 / Fischer Random Chess support
- **ENG-07**: 6-piece Syzygy tablebase support (~150GB)

### Advanced Infrastructure

- **INFRA-07**: Cloud K8s deployment (GKE/EKS/AKS) with Helm charts
- **INFRA-08**: Canary deployments and traffic shifting for engine version updates
- **INFRA-09**: Horizontal pod autoscaling for engine services based on game queue depth

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Human vs engine play | Different product — engine-vs-engine arena only |
| Custom chess engine development | Project wraps existing engines, not builds new ones |
| Real-time streaming to external platforms | Web dashboard + API sufficient; Twitch/YouTube integration adds complexity |
| Mobile app | Responsive web dashboard covers mobile viewing |
| User accounts and authentication | Read-only observation platform; use Istio AuthorizationPolicy if needed |
| Engine version auto-update | Pin versions in Docker images; manual rebuild for updates |
| Glicko-2 ratings | Designed for humans with variable strength; Elo sufficient for fixed-strength engines |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| INFRA-01 | Phase 1 | Complete |
| INFRA-02 | Phase 1 | Complete |
| INFRA-03 | Phase 1 | Complete |
| ENG-01 | Phase 2 | Complete |
| ENG-02 | Phase 2 | Complete |
| ENG-03 | Phase 2 | Complete |
| ENG-04 | Phase 2 | Complete |
| GAME-01 | Phase 2 | Complete |
| GAME-02 | Phase 2 | Complete |
| GAME-03 | Phase 2 | Complete |
| GAME-04 | Phase 2 | Complete |
| GAME-05 | Phase 2 | Complete |
| MATCH-01 | Phase 3 | Complete |
| MATCH-02 | Phase 3 | Complete |
| MATCH-03 | Phase 3 | Complete |
| MATCH-04 | Phase 3 | Complete |
| DATA-01 | Phase 3 | Complete |
| DATA-02 | Phase 3 | Complete |
| DATA-03 | Phase 3 | Complete |
| DATA-04 | Phase 3 | Complete |
| DATA-05 | Phase 3 | Complete |
| ANLYT-01 | Phase 4 | Complete |
| ANLYT-02 | Phase 4 | Complete |
| ANLYT-03 | Phase 4 | Complete |
| ANLYT-04 | Phase 4 | Complete |
| API-01 | Phase 5 | Complete |
| API-02 | Phase 5 | Complete |
| API-03 | Phase 5 | Complete |
| API-04 | Phase 5 | Complete |
| API-05 | Phase 5 | Complete |
| DASH-01 | Phase 5 | Complete |
| DASH-02 | Phase 5 | Complete |
| DASH-03 | Phase 5 | Complete |
| DASH-04 | Phase 5 | Complete |
| DASH-05 | Phase 5 | Complete |
| INFRA-04 | Phase 6 | Pending |
| INFRA-05 | Phase 6 | Pending |
| INFRA-06 | Phase 6 | Pending |

**Coverage:**
- v1 requirements: 38 total
- Mapped to phases: 38
- Unmapped: 0

---
*Requirements defined: 2026-04-03*
*Last updated: 2026-04-03 after roadmap creation*
