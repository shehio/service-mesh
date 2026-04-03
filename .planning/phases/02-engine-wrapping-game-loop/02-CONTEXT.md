# Phase 2: Engine Wrapping & Game Loop - Context

**Gathered:** 2026-04-03
**Status:** Ready for planning

<domain>
## Phase Boundary

UCI chess engines running as containerized microservices that play complete games against each other with correct adjudication of all game-ending conditions. Includes engine wrapping (6 engines), a game manager service, move validation, and all terminal condition detection. No data persistence to PostgreSQL (Phase 3) or matchmaking (Phase 3) — game results are logged and served via in-memory REST endpoint.

</domain>

<decisions>
## Implementation Decisions

### Engine Roster
- **D-01:** All 6 open-source UCI engines: Stockfish, Ethereal, GNU Chess, Arasan, RubiChess, Crafty
- **D-02:** All engines built from source in multi-stage Docker builds (consistent pattern, full version control)
- **D-03:** Shared Python wrapper codebase — one FastAPI + python-chess UCI wrapper service, each Dockerfile copies a different engine binary. Engine name passed via env var.
- **D-04:** UCI options (Skill Level, Threads, Hash size) configurable via Helm values per engine deployment

### Engine API Contract
- **D-05:** Persistent UCI process — engine starts when pod starts, stays running. tini/dumb-init handles SIGTERM forwarding to prevent zombie processes
- **D-06:** Minimal REST API: POST /move (accepts FEN + time control params, returns bestmove + eval data), GET /health (verifies engine responsive), GET /info (engine name/version)
- **D-07:** Per-request time control parameters — POST /move body includes movetime or wtime/btime/winc/binc. Game manager controls time per move.
- **D-08:** Move response includes full eval data: {bestmove, eval_cp, depth, pv, nodes, nps, time_ms}. Required for adjudication (GAME-04/GAME-05) and feeds DATA-02 in Phase 3.

### Game Manager Design
- **D-09:** Long-running FastAPI service in chess-services namespace. Runs games continuously.
- **D-10:** Game manager maintains a python-chess Board for each game. Validates every engine move as legal before forwarding updated FEN. Enables accurate game-ending detection.
- **D-11:** One game at a time in Phase 2. Sequential: finish one game, start next. Phase 3's matchmaker adds concurrency.
- **D-12:** No PostgreSQL dependency in Phase 2. Completed games logged as PGN to stdout. GET /games returns recent completed games from in-memory list.

### Adjudication Thresholds
- **D-13:** Draw adjudication: both engines eval between -10cp and +10cp for 10 consecutive moves after move 40
- **D-14:** Resignation adjudication: one engine eval below -500cp for 5 consecutive moves after move 40
- **D-15:** All adjudication thresholds configurable via game manager Helm values / env vars. Defaults to D-13/D-14 values.
- **D-16:** Default time control: fixed movetime of 1 second per move. Time control passed per-request so game manager can vary it.

### Claude's Discretion
- Engine Dockerfile optimization (build flags, static linking)
- python-chess SimpleEngine vs AsyncEngine usage
- Game manager internal state management (dataclasses, Pydantic models)
- PGN formatting and Seven Tag Roster details
- Health check implementation (readiness vs liveness probes for engine state)
- Exact REST request/response schema field names and types
- How the game manager selects which engines to pair (simple rotation before Phase 3 matchmaker)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level
- `.planning/REQUIREMENTS.md` — ENG-01 through ENG-04, GAME-01 through GAME-05 acceptance criteria
- `.planning/ROADMAP.md` — Phase 2 success criteria and dependencies

### Technology references
- `CLAUDE.md` §Chess Domain Libraries — python-chess 1.11.2 usage, SimpleEngine.popen_uci() API
- `CLAUDE.md` §Chess Engines — Engine versions, licenses, build notes
- `CLAUDE.md` §Docker Image Strategy — Multi-stage build pattern, engine container pattern
- `CLAUDE.md` §Stack Patterns by Service — Engine Wrapper service pattern (FastAPI + python-chess, stateless, one container per engine)

### Phase 1 patterns (established infrastructure)
- `services/test-service/Dockerfile` — Multi-stage Docker build pattern with uv, non-root UID 1001
- `deploy/helm/chess-common/templates/_deployment.tpl` — Library chart deployment template (probes, env, resources, securityContext)
- `deploy/helm/chess-common/templates/_service.tpl` — Library chart service template
- `skaffold.yaml` — Build and deploy configuration pattern (registry.localhost:5050)

### Prior phase context
- `.planning/phases/01-foundation-infrastructure/01-CONTEXT.md` — Namespace layout, resource budgets, Helm chart structure, dev workflow decisions

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `deploy/helm/chess-common/` — Library chart with deployment, service, configmap templates. All engine charts import this.
- `services/test-service/Dockerfile` — Multi-stage build pattern to replicate for engine containers
- `skaffold.yaml` — Extend with engine service build artifacts and helm releases
- `Makefile` — Add engine-specific targets (e.g., `make engine-logs`)

### Established Patterns
- Non-root UID 1001 in all containers (securityContext in chess-common deployment template)
- Helm values for image, resources, probes, env vars (chess-common pattern)
- k3d local registry at registry.localhost:5050
- Skaffold watches code, rebuilds, redeploys via Helm

### Integration Points
- Engine pods deploy to `chess-engines` namespace (D-02 from Phase 1)
- Game manager deploys to `chess-services` namespace
- Istio ambient mesh provides mTLS between namespaces automatically
- Bootstrap script may need updates for engine-specific k8s resources

</code_context>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches. Key constraint: shared wrapper codebase keeps the engine services DRY, with only the Dockerfile and Helm values differing per engine.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 02-engine-wrapping-game-loop*
*Context gathered: 2026-04-03*
