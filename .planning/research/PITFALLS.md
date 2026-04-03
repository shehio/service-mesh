# Pitfalls Research

**Domain:** Chess Engine Arena / Kubernetes Service Mesh
**Researched:** 2026-04-03
**Confidence:** HIGH (chess/UCI domain), MEDIUM-HIGH (Istio/K8s domain -- verified with official docs and multiple sources)

---

## Critical Pitfalls

These cause rewrites, weeks of debugging, or fundamental architecture failures.

### Pitfall 1: Lc0 Requires GPU -- Most Local K8s Setups Have No GPU Support

**What goes wrong:** Lc0 (Leela Chess Zero) is a neural network engine that depends on GPU acceleration (CUDA/cuDNN) to play at competitive strength. On CPU-only backends, Lc0 evaluates roughly 60,000 nodes/sec versus Stockfish's 60,000,000 nodes/sec -- three orders of magnitude slower. Running Lc0 on CPU makes it trivially weak and the matchup data meaningless.

**Why it happens:** Developers assume all chess engines are CPU-bound. Lc0's architecture is fundamentally different from traditional alpha-beta engines. Minikube/kind/k3s have no native GPU passthrough, and NVIDIA device plugins require specific host drivers and container runtime configuration (`--runtime=nvidia`).

**How to avoid:**
- **Option A (recommended for v1):** Drop Lc0 from the initial engine roster. Replace with CPU-only engines: Stockfish, Komodo, Ethereal, Arasan, RubiChess. Add Lc0 only when moving to cloud with GPU nodes.
- **Option B:** Run Lc0 with the `eigen` or `plain` CPU backend at severely reduced strength, but document that its Elo is not representative and exclude it from serious comparative analysis.
- **Option C:** If GPU is available on the dev machine, configure k3s with NVIDIA device plugin and use `nvidia-container-runtime`. This adds significant setup complexity for local dev.

**Warning signs:** Lc0 container takes 10+ seconds per move at depth 1. Lc0 loses every game. Lc0 pod is OOMKilled or stuck in CrashLoopBackOff.

**Phase to address:** Phase 1 (Engine containerization). Must decide before building engine wrappers.

---

### Pitfall 2: UCI Subprocess Zombie Processes and Leaked Engine Instances

**What goes wrong:** Chess engines run as child processes (stdin/stdout over UCI protocol). When the Python wrapper service crashes, is killed by K8s (OOMKill, preemption, rolling update), or fails to clean up, the engine subprocess becomes a zombie or orphan. Over time, the node accumulates leaked engine processes consuming CPU and memory. On a resource-constrained local cluster, this can starve other pods within minutes.

**Why it happens:** Python's `__del__()` is not guaranteed to run on interpreter exit. `subprocess.Popen` processes are not automatically killed when the parent dies. Kubernetes sends SIGTERM to PID 1 in the container, but if PID 1 is the Python process, the engine subprocess (a child) may not receive the signal. The `python-chess` library's `SimpleEngine.close()` must be called explicitly.

**How to avoid:**
- Use `python-chess`'s async engine protocol (`chess.engine.popen_uci`) which has proper cleanup.
- Register signal handlers for SIGTERM and SIGINT that explicitly call `engine.quit()`.
- Use a `try/finally` or context manager pattern -- `async with chess.engine.SimpleEngine.popen_uci(path) as engine:`.
- Set `preStop` lifecycle hooks in K8s pod spec to give the wrapper time to quit the engine before SIGTERM.
- Run the engine as PID 1 (via `exec`) or use `tini`/`dumb-init` as the entrypoint to ensure signal forwarding to child processes.
- Set `terminationGracePeriodSeconds` to at least 10 seconds (default 30 is fine).

**Warning signs:** `ps aux` inside container shows multiple engine processes. Node CPU climbs over time without increased game throughput. `kubectl top nodes` shows growing resource consumption even when matchmaker is idle.

**Phase to address:** Phase 1 (Engine containerization). Must be correct from day one.

---

### Pitfall 3: Istio Sidecar Startup Race Condition Kills Engine Games

**What goes wrong:** When a pod starts, Kubernetes launches all regular containers in parallel. The Envoy sidecar may not be ready when the application container tries to make its first network call (e.g., registering with the matchmaker, connecting to PostgreSQL). This causes connection refused errors, DNS failures, or mTLS handshake errors. In the chess arena context, a game in progress could be corrupted if the engine service restarts and cannot reach the game controller.

**Why it happens:** The Envoy sidecar needs time to receive configuration from istiod, set up listeners, and establish mTLS. Application containers start in parallel and assume the network is ready immediately.

**How to avoid:**
- Enable `holdApplicationUntilProxyStarts: true` in Istio's mesh config or per-pod annotation (`proxy.istio.io/config: '{"holdApplicationUntilProxyStarts": true}'`). Available since Istio 1.7.
- If using Kubernetes 1.29+, use the native sidecar container type (`restartPolicy: Always` init container) which guarantees sidecar starts before regular containers.
- Consider Istio Ambient Mode (production-ready since Istio 1.22) which eliminates per-pod sidecars entirely, replacing them with a node-level ztunnel DaemonSet. This removes the race condition completely.
- Add retry logic with backoff in engine wrapper services for initial connections.

**Warning signs:** Pods intermittently fail on startup with "connection refused" or "no healthy upstream." Games occasionally abort with network errors right after pod restarts. Logs show mTLS handshake failures in the first 2-5 seconds of pod life.

**Phase to address:** Phase 2 (Service mesh setup). Must be configured when Istio is first installed.

---

### Pitfall 4: Dual-Write Inconsistency Between PostgreSQL and Elasticsearch

**What goes wrong:** A completed game is written to PostgreSQL (game record) and Elasticsearch (analytics). If one write succeeds and the other fails -- due to network partition, ES cluster recovery, or pod crash -- the two stores become inconsistent. The dashboard shows different game counts than the API. Analytics are missing games. Debugging which games are missing is painful.

**Why it happens:** There is no distributed transaction across PostgreSQL and Elasticsearch. Writing to both in sequence (dual write) means any failure between the two writes creates inconsistency. This is the textbook "dual write problem" in distributed systems.

**How to avoid:**
- **PostgreSQL is the source of truth.** Always write to PostgreSQL first and only to PostgreSQL in the critical path.
- **Use Change Data Capture (CDC)** to replicate to Elasticsearch. Tools: `pgsync` (PostgreSQL WAL to ES), Debezium + Kafka (heavier but more robust), or a simple polling service that reads new games from PostgreSQL and indexes them into ES.
- For v1 (local dev), a lightweight approach: a background worker that polls PostgreSQL for un-indexed games and writes them to ES with idempotent upserts. Simpler than CDC, good enough for local.
- Never write to ES from the game completion handler. Always treat ES as a derived/read-optimized store.

**Warning signs:** Game counts differ between PostgreSQL queries and ES aggregations. Dashboard analytics lag behind API results. ES indexing errors cause game completion to fail (if naively coupled).

**Phase to address:** Phase 3 (Data storage). Architecture decision that must be made before writing any data pipeline code.

---

### Pitfall 5: Unfair Time Controls Make Engine Comparisons Meaningless

**What goes wrong:** Stockfish evaluates ~60M nodes/sec (CPU-bound alpha-beta search). Lc0 evaluates ~60K nodes/sec (GPU-bound neural network). Komodo falls somewhere between. Using a fixed `movetime` (e.g., 1 second per move) benefits Stockfish enormously because it searches vastly more nodes. Using fixed `depth` benefits Lc0 because it evaluates fewer but higher-quality nodes. The Elo ratings become artifacts of the time control, not engine strength.

**Why it happens:** UCI's `go` command supports multiple time control modes (`movetime`, `depth`, `nodes`, `wtime/btime/winc/binc`), and developers pick one without understanding that different engines have radically different node rates and search characteristics.

**How to avoid:**
- Use realistic time controls with `wtime/btime/winc/binc` (e.g., 3 minutes + 2 seconds increment per move). This mimics real tournament conditions and is the fairest comparison.
- Standardize hardware allocation per engine: give each engine the same CPU cores and memory via K8s resource limits.
- Document the time control used and never compare Elo across different time controls.
- For engines that are fundamentally different (CPU vs GPU), acknowledge that comparison is inherently approximate and document this limitation.

**Warning signs:** One engine wins nearly every game against supposedly similar-strength opponents. Elo ratings diverge wildly from published CCRL/TCEC ratings at similar time controls. Games are suspiciously short (engine timing out) or suspiciously long (thinking too long per move).

**Phase to address:** Phase 1 (Engine containerization) for resource allocation; Phase 2-3 (Matchmaker) for time control implementation.

---

### Pitfall 6: Local K8s Resource Exhaustion -- Istio + ES + PostgreSQL + 6 Engines on One Machine

**What goes wrong:** The full stack requires: Istio control plane (istiod: ~500MB RAM), Envoy sidecars (~60MB RAM each, 10+ pods = 600MB+), Elasticsearch (minimum 2GB RAM for JVM heap, recommended 4GB), PostgreSQL (~256MB-1GB), 5-6 chess engine pods (~200-500MB each for hash tables), Python wrapper services (~100-200MB each), plus the matchmaker, analyzer, API server, and dashboard. Total: easily 8-12GB RAM and 6+ CPU cores. Minikube defaults to 2 CPUs and 4GB RAM.

**Why it happens:** Each component seems modest in isolation. Developers add services incrementally and don't calculate the aggregate resource requirement until the cluster is thrashing, OOMKilling pods, and scheduling failures cascade.

**How to avoid:**
- **Calculate total resource needs upfront.** Budget at least 16GB RAM and 4 CPUs for minikube/kind. On machines with 16GB total RAM, this means almost nothing else can run.
- **Use k3s instead of minikube** -- it has the lowest overhead (~512MB RAM for the control plane vs minikube's ~1.5GB).
- **Use Istio Ambient Mode** to eliminate per-pod sidecars. Saves ~73% CPU and ~80% memory on proxy overhead compared to sidecar mode.
- **Run Elasticsearch as a single-node cluster** for local dev: `discovery.type=single-node`, `ES_JAVA_OPTS=-Xms512m -Xmx512m`. Do not use the Elastic Cloud operator for local dev -- it adds its own 512MB+ operator pod.
- **Phase the rollout:** Run 2-3 engines first, not all 6. Add engines as you verify resource headroom.
- **Start without Istio.** Get the chess arena working with plain Kubernetes networking first. Add Istio as a separate phase once the core logic is proven.

**Warning signs:** Pods stuck in `Pending` state. Frequent OOMKilled events. `kubectl top nodes` shows >90% memory utilization. Minikube/kind crashes or the host machine becomes unresponsive. Elasticsearch refuses to start (JVM heap allocation failure).

**Phase to address:** Phase 0 (Environment setup). Must be planned before writing the first Kubernetes manifest.

---

## Technical Debt Patterns

### TD-1: Hardcoded Engine Paths and Configurations

**What goes wrong:** Engine binary paths, hash table sizes, thread counts, and UCI options get hardcoded into Python wrappers or Docker images. When you add a new engine or change resource allocation, you modify code instead of configuration.

**How to avoid:** Externalize all engine configuration via K8s ConfigMaps or environment variables. Define a standard engine configuration schema: `{binary_path, hash_size_mb, threads, uci_options: {key: value}}`. Each engine gets its own ConfigMap.

**Phase to address:** Phase 1.

### TD-2: Monolithic Game Controller

**What goes wrong:** The matchmaker, game state manager, move validator, draw detector, and result recorder all live in one service. It becomes the bottleneck and single point of failure. Modifying draw detection requires redeploying the entire game pipeline.

**How to avoid:** Separate concerns early: matchmaker (pairing), game controller (move relay + state), analyzer (evaluation + draw detection), recorder (persistence). They communicate via well-defined interfaces. The game controller should be stateless if possible -- store game state in PostgreSQL or Redis, not in-process memory.

**Phase to address:** Phase 2-3 (Service design). Architecture decision.

### TD-3: No Idempotent Game Completion

**What goes wrong:** A game finishes, the result is recorded, Elo is updated. But if the recording service crashes mid-write and retries, Elo gets updated twice. Or the game is recorded twice in PostgreSQL. Over time, Elo ratings drift from reality.

**How to avoid:** Every game gets a unique ID generated before the first move. All writes (game record, Elo update, ES index) are idempotent -- `INSERT ... ON CONFLICT DO NOTHING` in PostgreSQL, conditional update for Elo. Use the game ID as the idempotency key everywhere.

**Phase to address:** Phase 3 (Data storage).

---

## Integration Gotchas

### IG-1: Istio Port Naming Requirements

**What goes wrong:** Istio uses Kubernetes Service port names to determine protocol. If your service port is named `http-engine` or just `engine`, Istio may not apply correct protocol handling. For gRPC services, the port must be named with a `grpc-` prefix (e.g., `grpc-engine`). Failing to do this causes silent protocol detection failures -- HTTP/2 traffic gets treated as HTTP/1.1, gRPC calls fail with cryptic errors.

**How to avoid:** Follow Istio's port naming convention strictly: `http-*`, `grpc-*`, `tcp-*`, `https-*`, `tls-*`. For engine wrapper REST APIs: `http-api`. For gRPC engine wrappers: `grpc-engine`.

**Phase to address:** Phase 2 (Service mesh integration).

### IG-2: python-chess Async vs Sync Engine API Confusion

**What goes wrong:** `python-chess` offers both `chess.engine.SimpleEngine` (synchronous, spawns background event loop) and async `chess.engine.popen_uci` (native asyncio). Mixing these in the same service, or using `SimpleEngine` inside an async web framework (FastAPI/Starlette), causes event loop conflicts, deadlocks, or thread exhaustion.

**How to avoid:** If using FastAPI or any async framework: use `chess.engine.popen_uci` with native `await`. Never use `SimpleEngine` inside async handlers. If using Flask/synchronous framework: `SimpleEngine` is fine but be aware it spawns its own event loop thread.

**Phase to address:** Phase 1 (Engine wrappers).

### IG-3: Istio mTLS Breaks External Database Connections

**What goes wrong:** With Istio's strict mTLS (`PeerAuthentication` set to STRICT), connections to PostgreSQL or Elasticsearch may fail because these services don't have Envoy sidecars and can't participate in mTLS. You see "connection reset" or "TLS handshake failure" errors.

**How to avoid:**
- If PostgreSQL/ES run inside the mesh: ensure they have sidecars injected.
- If they run outside the mesh (e.g., as StatefulSets without sidecar): create a `DestinationRule` with `trafficPolicy.tls.mode: DISABLE` for those services, or use `PeerAuthentication` with `PERMISSIVE` mode during development.
- Better: run PostgreSQL and ES outside the mesh namespace entirely and use `ServiceEntry` + `DestinationRule` to define the external connection without mTLS.

**Phase to address:** Phase 2-3 (Mesh + data storage integration).

### IG-4: Envoy Sidecar Intercepts Engine Health Checks

**What goes wrong:** Kubernetes liveness/readiness probes hit the application container, but Envoy may intercept or interfere with probe traffic. If the sidecar is not ready, probes fail, and K8s restarts the container -- creating a restart loop even though the application is healthy.

**How to avoid:** Istio (since 1.10) rewrites probe paths to route through the sidecar correctly. Ensure `sidecar.istio.io/rewriteAppHTTPProbers: "true"` is enabled (it is by default in recent versions). Alternatively, use TCP probes or exec probes that bypass the sidecar entirely.

**Phase to address:** Phase 2 (Mesh setup).

---

## Performance Traps

### PT-1: Chess Engine Hash Table Size vs Container Memory Limits

**What goes wrong:** UCI engines use hash tables (transposition tables) for search efficiency. Stockfish's `Hash` option allocates memory in MB (e.g., `Hash 256` = 256MB). If the hash size plus the engine binary plus the Python wrapper exceeds the container's memory limit, the container is OOMKilled. The engine appears to crash randomly during deep searches.

**How to avoid:** Set container memory limit = hash size + engine overhead (~50MB) + Python wrapper (~150MB) + 20% buffer. For Stockfish with `Hash 256`: set memory limit to at least 512Mi. Configure the hash size via ConfigMap, not hardcoded, so it can be tuned without rebuilding the image.

**Phase to address:** Phase 1 (Engine containerization).

### PT-2: Elasticsearch Indexing Backpressure Kills Game Throughput

**What goes wrong:** If the analytics service synchronously indexes every move evaluation into Elasticsearch during the game, ES becomes a bottleneck. A slow ES cluster (common on local dev with limited resources) causes the game to pause while waiting for indexing. Games that should take seconds take minutes.

**How to avoid:** Batch game data. Index the complete game after it finishes, not move-by-move during play. Use ES bulk API for indexing. Queue analytics writes asynchronously. The game pipeline should never block on ES.

**Phase to address:** Phase 3 (Analytics pipeline).

### PT-3: CPU Throttling Makes Engines Play Inconsistently

**What goes wrong:** K8s CPU limits enforce throttling via CFS bandwidth control. When a chess engine hits its CPU limit during a critical search, it gets throttled -- the search takes longer than expected, the engine might time out, or move quality degrades inconsistently. This makes Elo measurements unreliable because engine strength varies with throttling.

**How to avoid:**
- Set CPU requests equal to CPU limits (Guaranteed QoS class) for engine pods. This prevents throttling but requires accurate resource estimation.
- Alternatively, set CPU limits generously (e.g., 2x requests) and monitor actual usage with `kubectl top pods`.
- Use `movetime` or clock-based time controls that account for actual elapsed time, not CPU time. Engines handle this correctly via UCI.
- Pin engine pods to specific nodes using nodeAffinity if running multiple engines on the same node causes contention.

**Phase to address:** Phase 1 (Resource planning) and Phase 2 (K8s manifests).

---

## Security Mistakes

### SM-1: Running Engine Binaries as Root in Containers

**What goes wrong:** Engine Docker images run as root by default. A vulnerability in the engine binary (unlikely but possible with downloaded binaries) gives root access to the container, and with certain misconfigurations, to the node.

**How to avoid:** Create a non-root user in the Dockerfile. Set `USER nonroot`. Use `securityContext: runAsNonRoot: true` in the pod spec. This is also a best practice enforced by many K8s admission controllers.

**Phase to address:** Phase 1 (Dockerfiles).

### SM-2: Exposing Istio Debug Endpoints in Production

**What goes wrong:** Istio's Envoy admin interface (port 15000) exposes configuration, stats, and cluster information. If accessible externally, it leaks internal service topology, mTLS certificates, and routing rules.

**How to avoid:** Ensure Envoy admin is bound to localhost only (Istio default, but verify). Do not create Services or port-forwards that expose 15000, 15004, or 15014 externally. Use NetworkPolicies to restrict access to Istio control plane ports.

**Phase to address:** Phase 2 (Mesh configuration).

### SM-3: Database Credentials in Plain ConfigMaps or Environment Variables

**What goes wrong:** PostgreSQL and Elasticsearch credentials stored in ConfigMaps or hardcoded in deployment YAML are visible to anyone with `kubectl get configmap` access. In a learning project this feels harmless, but it builds bad habits and becomes a real risk if the project ever moves to cloud.

**How to avoid:** Use Kubernetes Secrets (base64 encoded, not encrypted by default but better than ConfigMaps). For production: use sealed-secrets, external-secrets-operator, or Vault. Mount secrets as files, not environment variables (env vars leak into crash dumps and process listings).

**Phase to address:** Phase 2 (Kubernetes manifests).

---

## "Looks Done But Isn't" Checklist

These are features that appear complete but have hidden gaps that surface later.

| Feature | Looks Done When... | Actually Done When... |
|---------|-------------------|----------------------|
| Threefold repetition | Detects 3 identical positions | Also handles en passant rights, castling rights, and pinned en passant edge cases. `python-chess` handles this correctly via `board.is_repetition()` -- use it, do not reimplement. |
| Elo tracking | Ratings update after each game | K-factor is tuned for engine play (not human), draws are handled correctly, initial rating period uses provisional ratings, and ratings are idempotent on replay/retry. |
| Game replay | Moves display in order | Also shows engine evaluation per move, timestamps, time spent per move, and handles incomplete/aborted games gracefully. |
| Istio observability | Traces appear in Jaeger/Zipkin | Traces span the full request lifecycle (API to matchmaker to engine to recorder), not just individual service hops. Requires trace context propagation headers in application code. |
| mTLS everywhere | `PeerAuthentication: STRICT` | Also verified that non-mesh services (external DBs, monitoring) still work via DestinationRules. Tested by actually failing a connection without TLS. |
| Engine wrapper | Engine responds to UCI commands | Also handles engine crashes (restart logic), timeouts (UCI `stop` command), illegal moves (engine bugs), and graceful shutdown (SIGTERM propagation). |
| Continuous matchmaking | Engines play games nonstop | Also handles: engine pod restarts mid-game (game marked as aborted, not stuck forever), uneven engine counts (odd number = one sits out), and avoids rematching the same pair repeatedly. |
| Health checks | `/health` returns 200 | Readiness probe also checks that the engine subprocess is alive and responsive, not just that the Python HTTP server is running. |

---

## Recovery Strategies

### When Things Go Wrong at Runtime

| Failure | Detection | Recovery |
|---------|-----------|----------|
| Engine subprocess dies mid-game | Health check fails, liveness probe restarts pod | Game controller marks game as aborted. Matchmaker re-pairs the engine. Aborted games do not update Elo. |
| Elasticsearch is down | ES health check fails, indexing queue grows | Games continue playing. Game records go to PostgreSQL (source of truth). A backfill job re-indexes missed games when ES recovers. |
| Istio control plane (istiod) crashes | Sidecars lose config updates, new pods cannot get certs | Existing connections continue working (sidecars cache config). New pods may fail to start. Restart istiod. This is why `holdApplicationUntilProxyStarts` matters. |
| PostgreSQL is down | Connection errors from game recorder | Games must pause. PostgreSQL is the source of truth -- no game results can be lost. Matchmaker enters a back-off loop until PostgreSQL recovers. |
| Node runs out of memory | OOMKill cascade across pods | Priority classes: databases > game controller > engines > analytics. Set PriorityClass on pods to control eviction order. |
| Elo database corrupted by duplicate writes | Elo totals don't match game count | Recalculate all Elo ratings from game history (keep raw game results as the ledger). This is why idempotent writes and a separate Elo recalculation job matter. |

---

## Pitfall-to-Phase Mapping

| Phase | Pitfalls to Watch | Severity |
|-------|-------------------|----------|
| **Phase 0: Environment Setup** | P6 (resource exhaustion on local K8s), choose k3s over minikube, calculate RAM budget | CRITICAL |
| **Phase 1: Engine Containerization** | P1 (Lc0 GPU requirement), P2 (subprocess zombies), PT-1 (hash vs memory limits), PT-3 (CPU throttling), IG-2 (async/sync confusion), SM-1 (root containers), TD-1 (hardcoded config) | CRITICAL |
| **Phase 2: Service Mesh** | P3 (sidecar race condition), IG-1 (port naming), IG-3 (mTLS breaks DB connections), IG-4 (probe interference), SM-2 (debug endpoints), SM-3 (credentials) | HIGH |
| **Phase 3: Data & Analytics** | P4 (dual-write inconsistency), P5 (unfair time controls for Elo), PT-2 (ES backpressure), TD-2 (monolith game controller), TD-3 (idempotent completion) | CRITICAL |
| **Phase 4: Dashboard & API** | Istio trace propagation ("Looks Done" row 4), incomplete game replay handling | MEDIUM |
| **Phase 5: Hardening** | Retry storms (circuit breaker tuning), graceful degradation when ES is down, Elo recalculation jobs | HIGH |

---

## Sources

- [UCI Protocol Specification](https://www.chessprogramming.org/UCI) - UCI command reference and known limitations
- [python-chess Engine Communication Docs](https://python-chess.readthedocs.io/en/latest/engine.html) - Async/sync engine API, subprocess lifecycle
- [Istio Sidecar Injection Problems](https://istio.io/latest/docs/ops/common-problems/injection/) - Official troubleshooting guide
- [Istio Traffic Management Problems](https://istio.io/latest/docs/ops/common-problems/network-issues/) - 503 errors, mTLS debugging
- [Istio Sidecar vs Ambient Mode](https://istio.io/latest/docs/overview/dataplane-modes/) - Resource comparison, architecture tradeoffs
- [Istio Roadmap 2025-2026](https://istio.io/latest/blog/2025/roadmap/) - Ambient mode maturity timeline
- [Kubernetes: 7 Common Pitfalls](https://kubernetes.io/blog/2025/10/20/seven-kubernetes-pitfalls-and-how-to-avoid/) - Official K8s blog on resource limits, probes, logging
- [Lc0 Docker/CUDA Setup](https://lczero.org/dev/wiki/running-lczero-with-cuda-and-cudnn-under-nvidia-docker2/) - GPU container requirements
- [Lc0 Backend Configuration](https://lczero.org/blog/2019/04/backend-configuration/) - CPU vs GPU backend tradeoffs
- [Dual Write Problem](https://thorben-janssen.com/dual-writes/) - Why dual writes cause inconsistency
- [PGSync: PostgreSQL to Elasticsearch CDC](https://github.com/toluaina/pgsync) - Change data capture approach
- [Chessprogramming: Repetitions](https://www.chessprogramming.org/Repetitions) - Threefold repetition edge cases
- [Kubernetes CPU Throttling Deep Dive](https://www.datadoghq.com/blog/kubernetes-cpu-requests-limits/) - CFS bandwidth control and throttling behavior
- [Istio Circuit Breaking](https://istio.io/latest/docs/tasks/traffic-management/circuit-breaking/) - Retry storm prevention
- [Elastic Cloud on K8s: Resource Management](https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s/manage-compute-resources) - ES memory requirements in K8s
- [Kubernetes Sidecar Containers KEP](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/753-sidecar-containers/README.md) - Native sidecar support since K8s 1.28+
- [Stockfish UCI Commands](https://official-stockfish.github.io/docs/stockfish-wiki/UCI-&-Commands.html) - Hash, threads, time control parameters
- [Elo Rating System (Wikipedia)](https://en.wikipedia.org/wiki/Elo_rating_system) - K-factor selection, logistic vs normal distribution
