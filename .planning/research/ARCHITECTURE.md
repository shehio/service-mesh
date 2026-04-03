# Architecture Research

**Domain:** Chess Engine Arena / Kubernetes Service Mesh
**Researched:** 2026-04-03
**Confidence:** HIGH (core patterns well-established; chess-engine-as-microservice is novel but components are individually well-documented)

## Standard Architecture

### System Overview

```
                                 EXTERNAL
                                    |
                            [ Istio Gateway ]
                                    |
                       +------------+------------+
                       |                         |
                [ Web Dashboard ]          [ REST API ]
                  (FastAPI + Jinja         (FastAPI)
                   or static SPA)             |
                       |                      |
                       +----------+-----------+
                                  |
                    ===== ISTIO MESH (mTLS) =====
                                  |
              +-------------------+-------------------+
              |                   |                    |
       [ Game Manager ]   [ Matchmaker ]      [ Analyzer ]
       (orchestrates a     (selects next       (post-game and
        single game)        engine pairs)       per-move eval)
              |                   |                    |
              +-------------------+--------------------+
              |                                        |
    +---------+---------+                    +---------+---------+
    |         |         |                    |                   |
 [Engine  [Engine   [Engine              [ Rating           [ Result
  Svc:     Svc:      Svc:                Service ]          Writer ]
  SF]      Lc0]     Komodo]                 |                   |
    |         |         |                   |                   |
    +----+----+----+----+            +------+------+     +------+------+
         |              |            |             |     |             |
   [UCI Process]  [UCI Process]  [PostgreSQL]  [Elastic-  [PostgreSQL] [Elastic-
    (stdin/out)    (stdin/out)                  search]                 search]
```

### Component Responsibilities

| Component | Responsibility | Type | Stateful? |
|-----------|---------------|------|-----------|
| **Istio Gateway** | Ingress, TLS termination, external routing | Infrastructure | No |
| **Web Dashboard** | Human-facing UI for live games, stats, replays | Frontend/BFF | No |
| **REST API** | Programmatic access, automation endpoint | API | No |
| **Matchmaker** | Selects next engine pair, round-robin/random, avoids repeats | Service | Lightweight (in-memory schedule or DB-backed) |
| **Game Manager** | Orchestrates a single game start-to-finish: alternates moves, detects termination, records result | Service | Yes (per-game state in memory during game) |
| **Engine Service (x5-6)** | Wraps a single UCI engine binary as an HTTP/gRPC endpoint | Service | Yes (UCI subprocess) |
| **Analyzer** | Post-game analysis, per-move evaluation, blunder detection, opening classification | Service | No (stateless compute) |
| **Rating Service** | Elo calculation after each game, historical tracking | Service | No (reads/writes DB) |
| **Result Writer** | Persists completed game data to PostgreSQL and syncs to Elasticsearch | Service | No |
| **PostgreSQL** | Source of truth for games, moves, results, ratings | Database | Yes |
| **Elasticsearch** | Analytics queries, opening trends, search, aggregations | Database | Yes |

## Recommended Project Structure

```
service-mesh/
|-- k8s/                          # Kubernetes manifests
|   |-- base/                     # Base manifests (kustomize)
|   |   |-- namespace.yaml
|   |   |-- postgres/
|   |   |-- elasticsearch/
|   |   |-- istio/
|   |   |   |-- gateway.yaml
|   |   |   |-- virtual-services.yaml
|   |   |   |-- destination-rules.yaml
|   |   |   |-- peer-authentication.yaml
|   |   +-- kustomization.yaml
|   +-- overlays/
|       |-- local/                # minikube/kind overrides
|       +-- cloud/                # future cloud overrides
|
|-- services/                     # All Python microservices
|   |-- engine-wrapper/           # Generic engine wrapper (one codebase, config per engine)
|   |   |-- Dockerfile
|   |   |-- src/
|   |   |   |-- main.py           # FastAPI app
|   |   |   |-- uci_bridge.py     # python-chess UCI subprocess management
|   |   |   |-- models.py         # Pydantic models for move requests/responses
|   |   |   +-- health.py         # Liveness/readiness probes
|   |   |-- k8s/
|   |   |   |-- deployment-stockfish.yaml
|   |   |   |-- deployment-lc0.yaml
|   |   |   +-- service.yaml
|   |   +-- tests/
|   |
|   |-- matchmaker/
|   |   |-- Dockerfile
|   |   |-- src/
|   |   |   |-- main.py
|   |   |   |-- scheduler.py      # Round-robin / matchup selection logic
|   |   |   +-- models.py
|   |   +-- k8s/
|   |
|   |-- game-manager/
|   |   |-- Dockerfile
|   |   |-- src/
|   |   |   |-- main.py
|   |   |   |-- game_loop.py      # Orchestrates move-by-move play
|   |   |   |-- rules.py          # Threefold repetition, 50-move, etc.
|   |   |   +-- models.py
|   |   +-- k8s/
|   |
|   |-- analyzer/
|   |   |-- Dockerfile
|   |   |-- src/
|   |   |   |-- main.py
|   |   |   |-- evaluation.py     # Per-move eval, blunder detection
|   |   |   |-- openings.py       # Opening classification (ECO codes)
|   |   |   +-- models.py
|   |   +-- k8s/
|   |
|   |-- rating-service/
|   |   |-- Dockerfile
|   |   |-- src/
|   |   |   |-- main.py
|   |   |   |-- elo.py            # Elo calculation logic
|   |   |   +-- models.py
|   |   +-- k8s/
|   |
|   |-- result-writer/
|   |   |-- Dockerfile
|   |   |-- src/
|   |   |   |-- main.py
|   |   |   |-- pg_writer.py      # PostgreSQL persistence
|   |   |   |-- es_writer.py      # Elasticsearch sync
|   |   |   +-- models.py
|   |   +-- k8s/
|   |
|   |-- api/
|   |   |-- Dockerfile
|   |   |-- src/
|   |   |   |-- main.py           # FastAPI REST API
|   |   |   |-- routes/
|   |   |   |-- models.py
|   |   |   +-- dependencies.py
|   |   +-- k8s/
|   |
|   +-- dashboard/
|       |-- Dockerfile
|       |-- src/
|       |   |-- main.py           # FastAPI + templates or static serving
|       |   |-- templates/
|       |   +-- static/
|       +-- k8s/
|
|-- proto/                        # Shared protobuf definitions (if using gRPC)
|   +-- engine.proto
|   +-- game.proto
|
|-- shared/                       # Shared Python library
|   |-- chess_models/             # Pydantic models shared across services
|   |-- db/                       # Database connection utilities
|   +-- config/                   # Shared configuration patterns
|
+-- scripts/                      # Dev tooling
    |-- setup-cluster.sh          # Local k8s bootstrapping
    |-- deploy.sh                 # Deploy all services
    +-- seed-data.sh              # Optional test data
```

### Key Structural Decision: One Engine Codebase, Many Deployments

Build a single `engine-wrapper` service that accepts configuration (engine binary path, engine name, UCI options) via environment variables. Deploy it N times with different configs. This avoids code duplication across 5-6 nearly identical services.

```yaml
# deployment-stockfish.yaml
env:
  - name: ENGINE_BINARY
    value: "/engines/stockfish"
  - name: ENGINE_NAME
    value: "stockfish"
  - name: UCI_THREADS
    value: "2"
  - name: UCI_HASH
    value: "128"
```

## Architectural Patterns

### Pattern 1: UCI Bridge (Engine Wrapper)

**What:** Each engine service manages a UCI subprocess via python-chess's async engine API. The service translates HTTP/gRPC requests into UCI commands and returns structured responses.

**Why:** UCI engines communicate via stdin/stdout text protocol. They are not network-aware. The bridge makes them callable over the mesh.

**Key Design:**

```python
# uci_bridge.py - Simplified
import chess.engine
import asyncio

class UCIBridge:
    def __init__(self, engine_path: str, options: dict):
        self.engine_path = engine_path
        self.options = options
        self._engine = None

    async def start(self):
        """Initialize engine subprocess. Called once at service startup."""
        transport, self._engine = await chess.engine.popen_uci(self.engine_path)
        for name, value in self.options.items():
            await self._engine.configure({name: value})

    async def get_move(self, fen: str, time_limit: float) -> dict:
        """Request best move for a position."""
        board = chess.Board(fen)
        result = await self._engine.play(
            board,
            chess.engine.Limit(time=time_limit)
        )
        return {
            "move": result.move.uci(),
            "ponder": result.ponder.uci() if result.ponder else None,
        }

    async def analyze(self, fen: str, depth: int) -> dict:
        """Get evaluation for a position."""
        board = chess.Board(fen)
        info = await self._engine.analyse(board, chess.engine.Limit(depth=depth))
        return {
            "score_cp": info["score"].white().score(mate_score=10000),
            "depth": info.get("depth"),
            "pv": [m.uci() for m in info.get("pv", [])],
        }

    async def stop(self):
        if self._engine:
            await self._engine.quit()
```

**Critical constraint:** python-chess's SimpleEngine is thread-safe but you cannot concurrently modify board objects passed to methods. Each engine service should handle one request at a time (single UCI process = single game at a time). Scale by running multiple replicas if needed, but a single replica per engine is sufficient for this arena.

### Pattern 2: Game Orchestration Loop (Game Manager)

**What:** The Game Manager drives a single game to completion, alternating requests between two engine services.

**Why:** Keeps game logic centralized. Engines are stateless move-generators; the Game Manager holds game state.

**Key Design:**

```python
# game_loop.py - Simplified
async def play_game(white_engine_url: str, black_engine_url: str, time_per_move: float):
    board = chess.Board()
    moves = []

    while not board.is_game_over():
        engine_url = white_engine_url if board.turn == chess.WHITE else black_engine_url
        response = await http_client.post(f"{engine_url}/move", json={
            "fen": board.fen(),
            "time_limit": time_per_move,
        })
        move_uci = response.json()["move"]
        move = chess.Move.from_uci(move_uci)
        board.push(move)
        moves.append(move_uci)

        # Check threefold repetition
        if board.is_repetition(3):
            return GameResult(result="draw", reason="threefold_repetition", moves=moves)

    return GameResult(
        result=board.result(),
        reason=_classify_termination(board),
        moves=moves,
    )
```

### Pattern 3: CQRS for Game Data (Write to PostgreSQL, Query from Elasticsearch)

**What:** Games are written to PostgreSQL as the source of truth. A sync process replicates completed game data to Elasticsearch for analytics queries.

**Why:** PostgreSQL is correct for relational game data (moves, results, foreign keys to engines). Elasticsearch excels at aggregation queries (opening stats, Elo trends, pattern search).

**Sync approach:** For this project's scale (hundreds of games/day, not millions), a simple application-level sync in the Result Writer is sufficient. No need for Kafka or Debezium -- those are for high-volume CDC. The Result Writer writes to both PostgreSQL and Elasticsearch after each game completes.

```
Game completes
    |
    v
[Result Writer]
    |
    +---> PostgreSQL (INSERT game, moves, result)
    |
    +---> Elasticsearch (INDEX game document for analytics)
    |
    +---> [Rating Service] (POST /update-rating with result)
```

### Pattern 4: Istio Mesh Configuration (Sidecar Mode)

**What:** Use Istio in sidecar mode (not ambient) for this project.

**Why:** Sidecar mode provides per-pod observability, which is exactly what the project needs for learning Istio. It gives the clearest mental model of how the mesh works. Ambient mode is newer and reduces resource overhead, but for a learning-focused local project with <15 pods, the overhead difference is negligible and sidecar mode is far better documented and understood.

**Key Istio resources to define:**

| Resource | Purpose |
|----------|---------|
| `Gateway` | External ingress for dashboard and API |
| `VirtualService` | Route traffic between services, enable canary testing |
| `DestinationRule` | Load balancing policy, connection pool settings, outlier detection |
| `PeerAuthentication` | Enforce STRICT mTLS across all services |
| `ServiceEntry` | (Not needed -- all services are internal) |
| `Sidecar` | Limit sidecar proxy scope per namespace for efficiency |

**mTLS configuration:**

```yaml
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
  namespace: chess-arena
spec:
  mtls:
    mode: STRICT
```

### Pattern 5: Health Probes for Engine Services

**What:** Engine services need startup probes (engine binary loading takes time), liveness probes (detect stuck UCI processes), and readiness probes (engine ready to accept moves).

**Why:** UCI engines can hang (waiting for input, crashed subprocess). Kubernetes must detect this and restart the pod.

```yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8000
  failureThreshold: 30
  periodSeconds: 2          # Allow up to 60s for engine init (Lc0 loads neural net)

livenessProbe:
  httpGet:
    path: /health/live
    port: 8000
  periodSeconds: 10
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /health/ready
    port: 8000
  periodSeconds: 5
  failureThreshold: 2
```

The `/health/live` endpoint should verify the UCI subprocess is still running. The `/health/ready` endpoint should verify the engine has completed initialization and can accept `go` commands.

## Data Flow

### Flow 1: Continuous Game Play (Primary Loop)

```
1. Matchmaker selects next pair (e.g., Stockfish vs Lc0)
       |
2. Matchmaker tells Game Manager: "Start game: white=stockfish, black=lc0"
       |
3. Game Manager creates board, enters move loop:
       |
   +---+-------------------------------------------+
   |   For each move:                               |
   |   a. Send FEN to active engine's /move         |
   |   b. Receive UCI move                          |
   |   c. Validate and apply move (python-chess)    |
   |   d. Check termination conditions              |
   |   e. (Optional) Request /analyze for eval      |
   +------------------------------------------------+
       |
4. Game ends (checkmate, draw, etc.)
       |
5. Game Manager sends completed game to Result Writer
       |
6. Result Writer:
   a. INSERT into PostgreSQL (game record, all moves, metadata)
   b. INDEX into Elasticsearch (denormalized game document)
   c. POST to Rating Service with game result
       |
7. Rating Service:
   a. Calculate new Elo for both engines
   b. UPDATE ratings in PostgreSQL
   c. INDEX rating change in Elasticsearch
       |
8. Matchmaker is notified game is done, selects next pair
       |
   (Loop continues indefinitely)
```

### Flow 2: Analytics Query (Read Path)

```
User -> Dashboard/API -> Elasticsearch -> Response
                     |
                     +-> PostgreSQL (for specific game replay, move-by-move data)
```

**Query routing rule:** Aggregation queries (opening win rates, Elo trends, engine comparisons) go to Elasticsearch. Single-game detail queries (replay a specific game, view moves) go to PostgreSQL.

### Flow 3: Live Game Observation

```
User -> Dashboard -> API -> Game Manager -> Current game state
                                         (board position, moves so far, clocks)
```

The Game Manager exposes a `/current-game` endpoint that returns the live board state. The dashboard polls this (or uses SSE/WebSocket for real-time updates).

## Scaling Considerations

### Local Development (minikube/kind/k3s -- Primary Target)

| Resource | Allocation | Notes |
|----------|-----------|-------|
| Engine pods (x5-6) | 1-2 CPU, 256-512MB each | Stockfish is CPU-bound; Lc0 needs more RAM for neural net weights |
| Istio sidecars (x10-12) | ~50MB each, 0.1 CPU | Budget ~600MB total for sidecar overhead |
| PostgreSQL | 1 CPU, 512MB | Single instance sufficient |
| Elasticsearch | 2 CPU, 1-2GB | Single node; ES is memory-hungry |
| Other services | 0.25 CPU, 128MB each | Lightweight Python services |
| **Total estimate** | **8-12 CPU cores, 8-12GB RAM** | Fits a modern developer laptop |

**Critical:** Lc0 without GPU support will be very slow. For local development, configure Lc0 with a small neural network and reduced search depth. Alternatively, start with CPU-only engines (Stockfish, Komodo) and add Lc0 later.

### Resource Requests Strategy

Set resource requests low and limits higher for local development. Do not set CPU limits (burstable is fine locally). Set memory limits to prevent OOM cascades.

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "256Mi"
  limits:
    memory: "512Mi"
    # No CPU limit -- let it burst
```

### Future Cloud Scaling

| Concern | Local (10 games/day) | Cloud (1000 games/day) | Cloud (100K games/day) |
|---------|---------------------|----------------------|----------------------|
| Engine compute | Single replica per engine | Multiple replicas + node pools | Dedicated engine nodes, GPU nodes for Lc0 |
| Game Manager | Single instance | Multiple instances, one game per instance | Horizontal scaling with queue-based dispatch |
| PostgreSQL | Single instance | Managed PostgreSQL (RDS/CloudSQL) | Read replicas, partitioned tables |
| Elasticsearch | Single node | 3-node cluster | Dedicated cluster with hot/warm architecture |
| Matchmaker | Single instance | Single instance (stateless scheduler) | Single instance (bottleneck is deliberate -- serialized scheduling) |

## Anti-Patterns to Avoid

### Anti-Pattern 1: Stateful Engine Services with Multiple Concurrent Games

**What:** Trying to run multiple games through a single UCI engine process simultaneously.

**Why bad:** UCI protocol is inherently serial. One position at a time. Multiplexing games on one process leads to race conditions, garbled state, and incorrect moves.

**Instead:** One engine pod = one UCI process = one game at a time. Scale horizontally with replicas if parallel games per engine are needed.

### Anti-Pattern 2: Engine-to-Engine Direct Communication

**What:** Having engine services talk directly to each other to play a game.

**Why bad:** Engines don't understand game flow. They just compute best moves for a position. Direct communication couples them and makes observation/recording impossible.

**Instead:** Game Manager mediates ALL moves. Engines are pure move-generators that know nothing about their opponent.

### Anti-Pattern 3: PostgreSQL for Analytics Queries

**What:** Running complex aggregation queries (opening win rates over 10K games, Elo trend charts) directly on PostgreSQL.

**Why bad:** PostgreSQL can handle it at small scale but becomes a bottleneck. Aggregation queries compete with write operations.

**Instead:** Use the CQRS split. PostgreSQL for writes and single-record reads. Elasticsearch for aggregations and search.

### Anti-Pattern 4: Shared Database Access from Multiple Services

**What:** Every service directly connecting to PostgreSQL and Elasticsearch.

**Why bad:** Creates hidden coupling. Schema changes ripple across all services. Connection pool exhaustion.

**Instead:** Funnel writes through the Result Writer. Reads go through the API service. Only the Rating Service has direct DB access for its own table. Services communicate via HTTP/gRPC, not shared databases.

### Anti-Pattern 5: Heavyweight Event Infrastructure (Kafka, RabbitMQ) at This Scale

**What:** Introducing Kafka or RabbitMQ for inter-service communication.

**Why bad:** Massive operational overhead for a system producing hundreds of events per day. Adds 2-4GB RAM and significant complexity to local K8s.

**Instead:** Simple synchronous HTTP calls through the Istio mesh. The mesh provides retry logic, circuit breaking, and observability. If async is needed later, start with Redis pub/sub or PostgreSQL LISTEN/NOTIFY before reaching for Kafka.

### Anti-Pattern 6: Istio Ambient Mode for a Learning Project

**What:** Using Istio's newer ambient mode instead of sidecar mode.

**Why bad:** Ambient mode abstracts away the sidecar mental model that is core to understanding service meshes. Debugging is harder. Documentation is less mature.

**Instead:** Use sidecar mode. Seeing the Envoy container alongside each pod in `kubectl get pods` builds understanding. Migrate to ambient mode later as an exercise, once the sidecar model is internalized.

## Integration Points

### Internal Service Communication (All via Istio Mesh)

| From | To | Protocol | Method | Payload |
|------|----|----------|--------|---------|
| Matchmaker | Game Manager | HTTP/REST | POST /games | `{white: "stockfish", black: "lc0", time_per_move: 1.0}` |
| Game Manager | Engine Service | HTTP/REST | POST /move | `{fen: "...", time_limit: 1.0}` |
| Game Manager | Engine Service | HTTP/REST | POST /analyze | `{fen: "...", depth: 20}` (optional per-move eval) |
| Game Manager | Result Writer | HTTP/REST | POST /games/complete | Full game record (moves, result, metadata) |
| Result Writer | Rating Service | HTTP/REST | POST /ratings/update | `{white: "stockfish", black: "lc0", result: "1-0"}` |
| API / Dashboard | PostgreSQL | TCP | SQL | Direct DB connection (read-only for API) |
| API / Dashboard | Elasticsearch | HTTP | REST | ES query DSL |
| Result Writer | PostgreSQL | TCP | SQL | INSERT operations |
| Result Writer | Elasticsearch | HTTP | REST | Index operations |
| Rating Service | PostgreSQL | TCP | SQL | SELECT/UPDATE ratings |

### Why REST Over gRPC for This Project

gRPC would be technically superior for engine-to-manager communication (protobuf is faster, streaming is useful). However, REST with FastAPI is the better choice because:

1. **Simpler debugging.** curl/httpie to test endpoints. JSON payloads are human-readable.
2. **Istio observability.** Istio has better out-of-the-box HTTP metrics and tracing than gRPC.
3. **python-chess integration.** Move and FEN data is small (100 bytes). Protobuf overhead savings are negligible.
4. **Learning focus.** REST is the familiar baseline. Add gRPC later as a learning exercise for a single service pair.

### External Integration Points

| External | Service | Purpose |
|----------|---------|---------|
| Istio Gateway | Dashboard, API | Ingress from browser/client |
| Grafana | Istio telemetry | Dashboards for mesh observability (optional, Istio provides) |
| Kiali | Istio | Service mesh visualization (optional, bundled with Istio) |
| Jaeger | Istio | Distributed tracing (optional, bundled with Istio) |
| Prometheus | Istio | Metrics collection (bundled with Istio) |

### Database Schema Boundaries

**PostgreSQL tables (owned by service):**

| Table | Owner Service | Description |
|-------|---------------|-------------|
| `games` | Result Writer | Game records (id, white_engine, black_engine, result, pgn, started_at, ended_at) |
| `moves` | Result Writer | Per-move data (game_id, move_number, uci, fen_before, eval_cp, time_ms) |
| `engines` | Shared (seeded) | Engine metadata (id, name, version, config) |
| `ratings` | Rating Service | Elo ratings (engine_id, rating, games_played, updated_at) |
| `rating_history` | Rating Service | Historical ratings (engine_id, rating, game_id, changed_at) |

**Elasticsearch indices (owned by Result Writer):**

| Index | Description |
|-------|-------------|
| `games` | Denormalized game documents (engine names, result, opening, eval summary, Elo at time of game) |
| `moves` | Per-move documents for position search and evaluation queries |
| `ratings` | Rating snapshots for time-series Elo charts |

### Build Order (Dependency Chain)

The following build order respects component dependencies:

```
Phase 1: Foundation
  PostgreSQL + Elasticsearch (stateful infra)
  Engine Wrapper (one engine, e.g., Stockfish)
  Basic K8s manifests + Istio installation

Phase 2: Game Loop
  Game Manager (depends on engine wrapper)
  Matchmaker (depends on game manager)
  Result Writer (depends on PostgreSQL + ES)
  --> At this point: engines play and games are recorded

Phase 3: Analysis + Ratings
  Rating Service (depends on result writer)
  Analyzer (depends on engine wrapper for eval)
  --> At this point: games have Elo tracking and analysis

Phase 4: User Interface
  REST API (depends on PostgreSQL + ES)
  Web Dashboard (depends on API)
  --> At this point: users can view games, stats, replays

Phase 5: Mesh Mastery
  Istio traffic management (VirtualServices, canary)
  Observability stack (Grafana, Kiali, Jaeger)
  Circuit breaking, retry policies, fault injection
  --> At this point: full service mesh observability and control
```

**Rationale:** Start with the "engine plays moves" primitive and build outward. The game loop is the core value -- everything else depends on games being played and recorded. Istio is installed early (Phase 1) for mTLS and basic mesh, but advanced mesh features come last because they require a working system to observe and manage.

## Sources

- [python-chess UCI Engine Communication](https://python-chess.readthedocs.io/en/latest/engine.html) - Authoritative API reference for UCI subprocess management
- [Istio Architecture](https://istio.io/latest/docs/ops/deployment/architecture/) - Official Istio control plane / data plane architecture
- [Istio Traffic Management](https://istio.io/latest/docs/concepts/traffic-management/) - VirtualService, DestinationRule, Gateway patterns
- [Istio Sidecar or Ambient?](https://istio.io/latest/docs/overview/dataplane-modes/) - Official comparison of deployment modes
- [Istio Security Best Practices](https://istio.io/latest/docs/ops/best-practices/security/) - mTLS, PeerAuthentication guidance
- [Istio Roadmap 2025-2026](https://istio.io/latest/blog/2025/roadmap/) - Ambient mode maturity timeline
- [Service Mesh in 2026: Landscape Has Changed](https://dev.to/rex_zhen_a9a8400ee9f22e98/service-mesh-in-2026-the-landscape-has-changed-istio-ambient-mode-update-179m) - Community perspective on sidecar vs ambient
- [Istio Ambient vs Sidecar Comparison (2026)](https://oneuptime.com/blog/post/2026-02-24-how-to-compare-istio-sidecar-mode-vs-ambient-mode/view) - Detailed resource and feature comparison
- [Kubernetes Liveness/Readiness Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) - Official probe configuration docs
- [CQRS Design Pattern](https://microservices.io/patterns/data/cqrs.html) - PostgreSQL + Elasticsearch split pattern
- [Elo Rating in Pure SQL](https://blog.sigma-star.io/2024/09/elo-rating-in-pure-sql/) - PostgreSQL-native Elo calculation approach
- [MyChess Tournament System](https://github.com/kth333/mychess) - Reference microservice chess architecture
- [micros-chess Event-Driven Architecture](https://github.com/marcodiri/micros-chess) - Event-sourced chess matchmaking reference
- [FastAPI Microservices Patterns](https://talent500.com/blog/fastapi-microservices-python-api-design-patterns-2025/) - FastAPI best practices for K8s
- [Stockfish UCI Options](https://official-stockfish.github.io/docs/stockfish-wiki/UCI-&-Commands.html) - Engine configuration reference
- [Docker Lc0](https://github.com/Simske/docker-lc0) - Lc0 containerization reference and resource requirements
