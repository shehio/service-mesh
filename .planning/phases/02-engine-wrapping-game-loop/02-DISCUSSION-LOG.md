# Phase 2: Engine Wrapping & Game Loop - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-03
**Phase:** 02-engine-wrapping-game-loop
**Areas discussed:** Engine roster, Engine API contract, Game manager design, Adjudication thresholds

---

## Engine Roster

### Q1: Which engines to include?

| Option | Description | Selected |
|--------|-------------|----------|
| All 6 as listed | Stockfish, Ethereal, GNU Chess, Arasan, RubiChess, Crafty. Diverse strength levels. All GPL-licensed. | ✓ |
| Start with 3, add more later | Stockfish + 2 others. Faster to build and debug. | |
| Different lineup | Suggest different engines or substitutions | |

**User's choice:** All 6 as listed
**Notes:** None

### Q2: Build strategy?

| Option | Description | Selected |
|--------|-------------|----------|
| Build all from source | Consistent pattern: git clone + compile in multi-stage Docker build. Full control. | ✓ |
| Pre-built where available | Use apt/apk packages where distro packages exist. Faster but inconsistent. | |

**User's choice:** Build all from source
**Notes:** None

### Q3: Wrapper architecture?

| Option | Description | Selected |
|--------|-------------|----------|
| Shared wrapper, engine-specific binary | One Python codebase. Each Dockerfile copies a different engine binary. Engine name via env var. | ✓ |
| Separate codebase per engine | Each engine gets its own Python service code. Allows tuning but duplicates logic. | |

**User's choice:** Shared wrapper, engine-specific binary
**Notes:** None

### Q4: Engine configuration?

| Option | Description | Selected |
|--------|-------------|----------|
| Configurable via Helm values | UCI options set in values.yaml per engine. More interesting data with varied strength. | ✓ |
| Fixed defaults per engine | Each engine at default strength. Simpler. | |

**User's choice:** Configurable via Helm values
**Notes:** None

---

## Engine API Contract

### Q1: UCI process management?

| Option | Description | Selected |
|--------|-------------|----------|
| Persistent process, ready at startup | Engine starts when pod starts, stays running. Fast response times. tini/dumb-init for SIGTERM. | ✓ |
| Spawn per request | New UCI process per move request. Clean isolation but 100-500ms overhead. | |
| Process pool | Pool of N engine processes. Overkill for v1. | |

**User's choice:** Persistent process, ready at startup
**Notes:** None

### Q2: REST endpoints?

| Option | Description | Selected |
|--------|-------------|----------|
| Minimal: /move + /health | POST /move (FEN + time → bestmove + eval). GET /health. GET /info. Simple contract. | ✓ |
| Full UCI mapping | Expose all UCI commands as endpoints. More flexible but leaks protocol details. | |
| Game-aware endpoints | /new-game, /make-move, /get-eval. Duplicates game manager logic. | |

**User's choice:** Minimal: /move + /health
**Notes:** None

### Q3: Time control passing?

| Option | Description | Selected |
|--------|-------------|----------|
| Per-request time params | POST /move body includes movetime or wtime/btime/winc/binc. Flexible. | ✓ |
| Pod-level defaults only | Time controls in Helm values. Need separate deployments for different controls. | |

**User's choice:** Per-request time params
**Notes:** None

### Q4: Move response content?

| Option | Description | Selected |
|--------|-------------|----------|
| Include eval data | Response: {bestmove, eval_cp, depth, pv, nodes, nps, time_ms}. Needed for adjudication and DATA-02. | ✓ |
| Bestmove only, eval separate | Separate /eval endpoint. Requires two calls for adjudication. | |

**User's choice:** Yes, include eval data
**Notes:** None

---

## Game Manager Design

### Q1: Service architecture?

| Option | Description | Selected |
|--------|-------------|----------|
| Long-running service | FastAPI service in chess-services. Runs games continuously. REST endpoints. | ✓ |
| K8s Job per game | Each game is a Job. Clean isolation but scheduling overhead. | |
| Library, not a service | Game logic as library. No separate service in Phase 2. | |

**User's choice:** Long-running service
**Notes:** None

### Q2: Move validation?

| Option | Description | Selected |
|--------|-------------|----------|
| Validate with python-chess | Game manager maintains Board. Validates every move as legal. Accurate game-ending detection. | ✓ |
| Trust engines, detect end only | Don't validate legality. Use python-chess only for end conditions. | |

**User's choice:** Validate with python-chess
**Notes:** None

### Q3: Concurrency?

| Option | Description | Selected |
|--------|-------------|----------|
| One game at a time in Phase 2 | Sequential. Simpler to debug. Phase 3 adds concurrency. | ✓ |
| Multiple concurrent games | Async loops. More throughput but harder to debug. | |

**User's choice:** One game at a time in Phase 2
**Notes:** None

### Q4: Game output?

| Option | Description | Selected |
|--------|-------------|----------|
| Log PGN to stdout + REST endpoint | Log PGN via kubectl logs. GET /games from in-memory list. No DB in Phase 2. | ✓ |
| Write to PostgreSQL directly | Store in PG immediately. May duplicate Phase 3 work. | |

**User's choice:** Log PGN to stdout + REST endpoint
**Notes:** None

---

## Adjudication Thresholds

### Q1: Draw adjudication?

| Option | Description | Selected |
|--------|-------------|----------|
| ±10cp for 10 moves | Standard TCEC/CCC threshold. After move 40. Balanced. | ✓ |
| ±25cp for 8 moves | More aggressive. May adjudicate positions with slight advantages. | |

**User's choice:** ±10cp for 10 moves
**Notes:** None

### Q2: Resignation adjudication?

| Option | Description | Selected |
|--------|-------------|----------|
| -500cp for 5 moves | Losing 5+ pawns for 5 moves after move 40. Standard in engine testing. | ✓ |
| -300cp for 8 moves | More conservative. Fewer false resignations but longer lost games. | |

**User's choice:** -500cp for 5 moves
**Notes:** None

### Q3: Threshold configurability?

| Option | Description | Selected |
|--------|-------------|----------|
| Configurable via Helm values/env | Defaults to chosen values. Can tune without rebuilding. | ✓ |
| Hardcoded with defaults | Bake into code. Simpler but change requires code edit. | |

**User's choice:** Configurable via game manager env/config
**Notes:** None

### Q4: Default time control?

| Option | Description | Selected |
|--------|-------------|----------|
| Fixed movetime: 1 second per move | Simple, predictable ~3-5 min games. Good for volume. | ✓ |
| Classical: 60s + 1s increment | Deeper analysis, 10-30 min games. Better quality but less throughput. | |
| Both as presets | Support both. More to test in Phase 2. | |

**User's choice:** Fixed movetime: 1 second per move
**Notes:** None

---

## Claude's Discretion

- Engine Dockerfile optimization (build flags, static linking)
- python-chess SimpleEngine vs AsyncEngine usage
- Game manager internal state management
- PGN formatting details
- Health check implementation
- REST schema field names and types
- Engine pairing rotation before Phase 3 matchmaker

## Deferred Ideas

None — discussion stayed within phase scope
