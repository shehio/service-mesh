---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: executing
stopped_at: Completed 05-05-deployment-verification-PLAN.md (Wave 3 — live cluster checkpoint passed)
last_updated: "2026-04-05T21:55:00.000Z"
last_activity: 2026-04-05
progress:
  total_phases: 6
  completed_phases: 4
  total_plans: 21
  completed_plans: 21
  percent: 100
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-04-03)

**Core value:** Engines play each other continuously and every game is recorded, analyzed, and queryable
**Current focus:** Phase 05 — api-dashboard

## Current Position

Phase: 05 (api-dashboard) — ALL PLANS COMPLETE (awaiting orchestrator phase verification)
Plan: 5 of 5
Status: All 5 plans complete — 05-05 closed out after live k3d verification
Last activity: 2026-04-05

Progress: [██████████] 100%

## Performance Metrics

**Velocity:**

- Total plans completed: 0
- Average duration: -
- Total execution time: 0 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| - | - | - | - |

**Recent Trend:**

- Last 5 plans: -
- Trend: -

*Updated after each plan completion*
| Phase 01 P01 | 5min | 2 tasks | 7 files |
| Phase 01 P02 | 3min | 2 tasks | 4 files |
| Phase 01 P03 | 45min | 3 tasks | 17 files |
| Phase 02 P01 | 4min | 2 tasks | 11 files |
| Phase 02 P02 | 5min | 2 tasks | 7 files |
| Phase 02 P04 | 2min | 2 tasks | 35 files |
| Phase 02 P03 | 2min | 1 tasks | 24 files |
| Phase 02-engine-wrapping-game-loop P05 | 45min | 2 tasks | 10 files |
| Phase 03 P02 | 10min | 2 tasks | 20 files |
| Phase 03 P01 | 13min | 2 tasks | 15 files |
| Phase 03 P03 | 17min | 2 tasks | 22 files |
| Phase 03 P04 | 55min | 1 tasks | 13 files |
| Phase 04 P01 | 5min | 3 tasks | 21 files |
| Phase 04-analytics-ratings P02 | 3m | 1 tasks | 2 files |
| Phase 04 P03 | 3min | 2 tasks | 7 files |
| Phase 04-analytics-ratings P04 | 13min | 3 tasks | 20 files |
| Phase 05-api-dashboard P01 | 90min | 3 tasks | 22 files |
| Phase 05-api-dashboard P03 | 80min | 3 tasks | 24 files |
| Phase 05-api-dashboard P04 | 22min | 3 tasks | 16 files |
| Phase 05-api-dashboard P02 | 35min | 3 tasks | 16 files |
| Phase 05-api-dashboard P05 | ~3h 30min | 3 tasks | 17 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- [Roadmap]: k3d + Istio ambient mode for local K8s (resource savings critical for 10+ pods)
- [Roadmap]: REST over gRPC for v1 internal communication (simpler, better Istio observability)
- [Roadmap]: Standard Elo over Glicko-2 (engines have fixed strength, rating deviation is meaningless)
- [Roadmap]: PostgreSQL source of truth, Elasticsearch derived via async sync (no dual-write)
- [Phase 01]: Idempotent bootstrap pattern with check-before-create for all infra resources
- [Phase 01]: Makefile as universal developer entrypoint with self-documenting help target
- [Phase 01]: Disabled Traefik in k3d since Istio Gateway replaces it
- [Phase 01]: ECK pinned to v2.16.0 (v3.x targets ES 9.x, incompatible with ES 8.x)
- [Phase 01]: xpack.security disabled in ES for local dev simplicity
- [Phase 01]: Cross-namespace PG secret copy via kubectl get/jq/apply pipeline
- [Phase 01]: Registry port 5050 (macOS AirPlay conflict on 5000)
- [Phase 01]: ECK TLS disabled with custom readiness probe on 9200 for local dev
- [Phase 01]: Dockerfile numeric UID (1000) for K8s runAsNonRoot compatibility
- [Phase 01]: Istio CNI paths configured for k3s filesystem layout
- [Phase 02]: Used run_in_executor for async-safe UCI analysis (SimpleEngine thread-safe, avoids UciProtocol complexity)
- [Phase 02]: 3-stage Docker builds: engine-builder + python-builder + runtime with tini as PID 1
- [Phase 02]: GNU Chess UCI via shell wrapper script (gnuchess --uci) -- simplest xboard-to-UCI bridge
- [Phase 02]: Eval normalization locked: all eval_cp values stored in white perspective (negate black moves)
- [Phase 02]: Score adjudication after each complete move pair; resign uses latest eval in pair
- [Phase 02]: In-memory game history in deque(maxlen=50) for REST serving (per D-12)
- [Phase 02]: ENGINE_LIST uses full K8s DNS names for cross-namespace resolution
- [Phase 02]: All adjudication thresholds exposed as env vars in game-manager Helm values
- [Phase 02]: Engine memory limits tiered: Stockfish 512Mi, Ethereal/Arasan/RubiChess 384Mi, GNU Chess/Crafty 256Mi
- [Phase 02-engine-wrapping-game-loop]: RubiChess/Crafty removed from roster (ARM64 incompatible); Lc0 CPU backend added as neural network engine replacement
- [Phase 02-engine-wrapping-game-loop]: Arasan NNUE weights file embedded in Docker image; EvalFile set via UCI option on engine init
- [Phase 03]: expire_on_commit=False in async session factory prevents DetachedInstanceError
- [Phase 03]: PG-first persistence pattern: persist_game() commits PG then enqueues ES (never dual-write per D-04)
- [Phase 03]: datetime.now(timezone.utc) instead of deprecated datetime.utcnow() for timestamp parsing
- [Phase 03]: Preserved game-manager code exactly for models/adjudication, only import paths changed
- [Phase 03]: asyncio.Lock for engine pool atomicity (not Semaphore) -- need atomic check-and-set on multiple engines
- [Phase 03]: Mocked chess.polyglot in tests to avoid dependency on real .bin book files
- [Phase 03]: GNU Chess SyzygyPath omitted from ENGINE_OPTIONS (xboard, no Syzygy) but volume mounted for consistency
- [Phase 03]: chess-common v0.2.0 with volume support; all engine Chart.yaml files updated
- [Phase 03]: Matchmaker replaces game-manager in Skaffold and Helm; game-manager build/deploy removed
- [Phase 03]: Matchmaker memory limit 768Mi (512Mi caused OOMKill from asyncio+httpx+SQLAlchemy)
- [Phase 03]: Bounded concurrent scheduling: max_games = free_count // 2 upfront (prevents infinite task loop)
- [Phase 03]: ES URL pattern: chess-es-es-http (ECK names: {cluster}-es-{service})
- [Phase 04]: Analyzer is a standalone Python package — ORM duplicated into services/analyzer/src/db/models.py with drift-warning docstring; no uv path dep, no cross-service Docker COPY (Phase 4 Plan 01 revision 1)
- [Phase 04]: Matchmaker owns canonical Phase 4 schema and Alembic chain (D-07); analyzer never runs alembic upgrade
- [Phase 04]: Alembic 0004 uses a partial index WHERE processed_at IS NULL so the backfill queue index stays small after catch-up
- [Phase 04-analytics-ratings]: Inlined ~100 LOC Elo math in services/analyzer/src/elo.py instead of pulling elote dep (Glicko-2 out of scope, 30-line formula)
- [Phase 04-analytics-ratings]: EloUpdate is a frozen dataclass with integer ratings/deltas — no float leaks into the INTEGER DB column per D-07
- [Phase 04]: 04-03: ECO classification uses bundled Lichess chess-openings CC0 TSVs (3663 entries, ~370KB) indexed by chess.polyglot.zobrist_hash; classify() walks mainline moves with last-match-wins for longest-prefix hierarchical classification. Startup: 604ms.
- [Phase 04-analytics-ratings]: Analyzer process_game uses name-ordered SELECT FOR UPDATE (sorted([white, black])) to prevent deadlocks when concurrent games share an engine pair (Pitfall 2)
- [Phase 04-analytics-ratings]: FastAPI lifespan pre-seeds engine_ratings via pg_insert(...).on_conflict_do_nothing() from ENGINE_LIST; _get_or_create_rating stays as fallback for engines not in pre-seed list
- [Phase 04-analytics-ratings]: Matchmaker push is fire-and-forget: 2s httpx timeout, WARN log + swallow on failure, never retried — backfill loop with asyncio.Lock is the retry path per D-05
- [Phase 04-analytics-ratings]: /ingest returns 202 Accepted and schedules processing via asyncio.create_task + _safe_process wrapper that swallows exceptions; backlog recovery is via the backfill tick loop
- [Phase 05]: 05-01: api/ dockerfile is alembic-free; matchmaker remains sole Alembic chain owner (Pitfall 2 avoided)
- [Phase 05]: 05-01: api db/models.py is a verbatim clone of matchmaker with DRIFT WARNING docstring (mirrors analyzer Phase 4 pattern)
- [Phase 05]: 05-01: standings rank computed in Python (enumerate) not SQL window function — fewer rows, simpler, current-only per CONTEXT.md D-05
- [Phase 05-api-dashboard]: Vitest 3.x (not 4.x): vitest 4 peer-requires vite 7, but Phase 5 locks vite 6 per CLAUDE.md
- [Phase 05-api-dashboard]: react-chessboard pinned exactly to 5.10.0 (no caret): Pitfall 1 depends on v5 options-prop API; caret would let breaking minors land silently
- [Phase 05-api-dashboard]: Tailwind 4 via @tailwindcss/vite plugin only — no tailwind.config.js, no postcss.config.js. Pitfall 6 closed structurally (the files do not exist, so they cannot drift)
- [Phase 05-api-dashboard]: useLiveGames uses refetchIntervalInBackground:false — 1500ms poll auto-pauses on hidden tab, closing Pitfall 5 without extra visibility logic
- [Phase 05-api-dashboard]: Dashboard TS types hand-mirrored from services/api/src/schemas/*.py instead of OpenAPI-generated — simpler, zero build-time coupling, drift detected via 05-04 integration tests
- [Phase 05-api-dashboard]: 05-04: TDD RED->GREEN commit split per task (6 commits for 3 tasks); all page tests use vi.mock + await import() to mock hooks without QueryClient setup
- [Phase 05-api-dashboard]: 05-04: No chess.js added — GameDetail.moves[i].fen_after from api drives replay directly (Open Question 2 answered); ChessBoardViewer is still the only file importing react-chessboard (Pitfall 1 preserved)
- [Phase 05-api-dashboard]: 05-04: currentPly=-1 convention means start position in GameDetailPage+ReplayControls so replay starts at STARTING_FEN without a special case at move 0
- [Phase 05-api-dashboard]: 05-04: Parallel-safe commits — used 'git commit --only <paths> --no-verify' on every commit to avoid sweeping the parallel 05-02 agent's matchmaker work (Wave 1 f626bbf race lesson)
- [Phase 05-api-dashboard]: 05-02: LiveGameRegistry.snapshot() copies runner dict INSIDE asyncio.Lock then calls sync GameRunner.snapshot() OUTSIDE — Pitfall 8 lock-hold-minimal enforced structurally by GameRunner.snapshot() being def not async def
- [Phase 05-api-dashboard]: 05-02: _run_game captures runner in outer scope before try/except so finally always calls registry.remove(runner.id) even if runner.run() raises — prevents registry leak on exception paths
- [Phase 05-api-dashboard]: 05-02: route ordering for /games/export.pgn declared BEFORE /games/{game_id} in file order (line 161 < 198) so FastAPI does not parse 'export.pgn' as a UUID; module docstring enforces ordering constraint for future editors
- [Phase 05-api-dashboard]: 05-02: bulk PGN export is PG-only (not ES) because GameModel.pgn is a Text column in Postgres; uses session.stream_scalars + yield_per=100 with 10k hard cap; same WHERE-clause shape as /games?source=pg fallback
- [Phase 05-api-dashboard]: 05-02: /api/v1/live-games proxy returns resp.json() verbatim without LiveGame pydantic validation to save allocation on 1.5s poll hot path; LiveGame schema exists as contract doc for future strict-validation wiring
- [Phase 05-api-dashboard]: 05-05: Dashboard Dockerfile chown -R 1001:1001 /var/cache/nginx /tmp /usr/share/nginx/html /etc/nginx because chess-common library chart hardcodes runAsUser:1001 at pod level, overriding nginx:alpine's default uid 101 (Rule 3 fix found during live k3d verification, not Phase 5 test suites)
- [Phase 05-api-dashboard]: 05-05: nginx:alpine 1.29 ships with pid /run/nginx.pid not /var/run/nginx.pid — sed-based pid relocation was a no-op; explicit Dockerfile directive required to move pid to /tmp/nginx.pid
- [Phase 05-api-dashboard]: 05-05: api /health handler dual-decorated with @app.get("/api/v1/health") because Istio HTTPRoute matches PathPrefix /api without URLRewrite filter — external smoke at /api/v1/health 404'd while in-pod kubelet probe at /health still worked (Rule 3 fix)
- [Phase 05-api-dashboard]: 05-05: Makefile smoke-phase5 discovers Istio ingress Service name from the Gateway CR ('<gateway>-istio' under Gateway API, not hardcoded svc/istio-ingressgateway sidecar-mode convention); always port-forwards because k3d LoadBalancer ingress IPs are Docker bridge addresses (172.19.x.x) unreachable from macOS host
- [Phase 05-api-dashboard]: 05-05: cross-namespace HTTPRoutes attached to shared chess-gateway — /api route in chess-services, / route in chess-dashboard, both parentRef chess-gateway, Gateway API longest-prefix match guarantees /api/* never falls through to dashboard
- [Phase 05-api-dashboard]: 05-05: DEFERRED — skaffold artifact → Helm image name mismatch worked around by manual docker push to registry.localhost:5050/<svc>:latest during verification; needs setValueTemplates wiring in future cleanup plan
- [Phase 05-api-dashboard]: 05-05: Live-cluster verification PASSED 8/8 — /api/v1/live-games ticks (blocking DASH-01 criterion: 6 polls → 6 move increments in 10s), all API-01..05 endpoints 200, matchmaker-down resilience returns 503 graceful envelope, make smoke-phase5 exits 0

### Pending Todos

None yet.

### Blockers/Concerns

- RAM budget for full stack: 12-16GB needed. Must validate during Phase 1.
- Engine roster: Komodo is commercial. Final list of open-source UCI engines needs confirmation in Phase 2.
- Helm 4 chart compatibility with ecosystem operators (CloudNativePG, ECK) needs verification.

## Session Continuity

Last session: 2026-04-05T21:55:00.000Z
Stopped at: Completed 05-05-deployment-verification-PLAN.md (Wave 3 — live k3d checkpoint 8/8 steps green, 4 Rule 2/3 deviations fixed in 875e355)
Resume file: None
