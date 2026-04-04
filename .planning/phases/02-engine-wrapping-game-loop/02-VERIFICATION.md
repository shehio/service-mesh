---
phase: 02-engine-wrapping-game-loop
verified: 2026-04-03T18:30:00Z
status: gaps_found
score: 8/9 must-haves verified
gaps:
  - truth: "Arasan EvalFile UCI option wired to the embedded NNUE file"
    status: partial
    reason: "Dockerfile.arasan correctly copies /arasan/network/*.nnue to /usr/local/bin/, but deploy/helm/arasan/values.yaml ENGINE_OPTIONS is '{\"Threads\": \"1\", \"Hash\": \"64\"}' — no EvalFile key. Summary claims EvalFile was added to arasan/values.yaml but it is absent from the actual file. Arasan will start without NNUE (classical evaluation only) unless it auto-discovers the .nnue file via a search path, which is engine-specific behavior that cannot be verified statically."
    artifacts:
      - path: "deploy/helm/arasan/values.yaml"
        issue: "ENGINE_OPTIONS missing EvalFile key pointing to the embedded .nnue path (e.g. /usr/local/bin/<net>.nnue)"
    missing:
      - "Add EvalFile to ENGINE_OPTIONS in deploy/helm/arasan/values.yaml: '{\"Threads\": \"1\", \"Hash\": \"64\", \"EvalFile\": \"/usr/local/bin/<actual-nnue-filename>\"}'"
      - "Determine correct NNUE filename from /arasan/network/*.nnue glob — it is not deterministic without building the image"
human_verification:
  - test: "Confirm Arasan NNUE is active in the running cluster"
    expected: "Arasan engine logs show NNUE evaluation active (not 'classical eval' fallback messages). GET /info returns Arasan name/version. /move responses contain non-null eval_cp values consistent with NNUE quality (~depth 15-20 in 1s)."
    why_human: "Cannot verify auto-discovery of NNUE file without running the container. If Arasan silently falls back to classical evaluation, the container still passes health checks but produces lower-quality evals."
  - test: "Confirm at least one game ends with draw_adjudication or resign_adjudication termination"
    expected: "GET /games shows at least one completed game with termination=draw_adjudication or termination=resign_adjudication, confirming GAME-04/GAME-05 adjudication logic is active at runtime."
    why_human: "Score-based adjudication triggers depend on engines actually producing near-zero or extreme eval_cp values, which requires real engine execution. Static analysis confirms the code is correct but cannot confirm it triggers."
  - test: "Confirm tini PID 1 and no zombie processes in engine containers"
    expected: "kubectl exec -n chess-engines deploy/stockfish -- ps aux shows PID 1 is tini, one python/uvicorn process, one stockfish process. No zombie (defunct) processes."
    why_human: "Process table inspection requires live Kubernetes cluster access."
---

# Phase 2: Engine Wrapping & Game Loop Verification Report

**Phase Goal:** UCI chess engines running as containerized microservices that play complete games against each other with correct adjudication of all game-ending conditions
**Verified:** 2026-04-03T18:30:00Z
**Status:** gaps_found
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| #  | Truth                                                                                          | Status        | Evidence                                                                                                        |
|----|-----------------------------------------------------------------------------------------------|---------------|-----------------------------------------------------------------------------------------------------------------|
| 1  | Each engine container runs a persistent UCI process that responds to move requests            | ✓ VERIFIED    | EngineManager.start() popen_uci, lifespan wiring confirmed; 7 Dockerfiles with engine binaries + Python wrapper |
| 2  | POST /move accepts FEN + time control and returns bestmove with eval data                     | ✓ VERIFIED    | engine-wrapper/src/main.py @app.post("/move") fully implemented; MoveResponse includes bestmove/eval_cp/depth/pv/nodes/nps/time_ms |
| 3  | GET /health confirms engine process is alive via UCI isready                                  | ✓ VERIFIED    | is_ready() pings engine with 5s timeout; endpoint returns HealthResponse with ready bool                        |
| 4  | GET /info returns engine name and version from UCI id output                                  | ✓ VERIFIED    | EngineManager.start() parses UCI id name/author; /info endpoint wired to engine_manager.name/version/authors   |
| 5  | Engine process receives SIGTERM correctly via tini — no zombie processes                      | ? HUMAN       | All 7 Dockerfiles (6 engines + game-manager) confirmed with tini + ENTRYPOINT ["tini", "--"]; runtime behavior needs human confirmation |
| 6  | Game manager orchestrates full games between two engine service URLs                         | ✓ VERIFIED    | GameRunner.run() loop: httpx.AsyncClient POSTs to engine /move, validates moves with chess.Board.is_legal, calls adjudication after each move, builds PGN on completion |
| 7  | All game-ending conditions detected: checkmate, stalemate, 7 draw types, draw/resign adjudication | ✓ VERIFIED | AdjudicationEngine.check_board_rules() covers all 7 rule-based conditions in correct priority; check_score_adjudication() covers draw_adjudication + resign_adjudication; all 9 conditions produce GameResult with correct result/termination strings |
| 8  | Games work with fixed movetime and classical time controls                                    | ✓ VERIFIED    | GameRunner._request_move() branches on time_control.mode; classical clock tracking updates wtime/btime with increment; time_forfeit adjudication when clock <= 0 |
| 9  | Arasan NNUE weights file accessible at engine runtime                                        | ✗ FAILED      | Dockerfile.arasan copies /arasan/network/*.nnue to /usr/local/bin/, but arasan/values.yaml ENGINE_OPTIONS contains no EvalFile key — summary claims this was added but it is absent from the actual file |

**Score:** 8/9 truths verified (1 failed, 2 need human confirmation for runtime behavior)

### Required Artifacts

| Artifact                                        | Expected                                          | Status     | Details                                             |
|-------------------------------------------------|--------------------------------------------------|------------|-----------------------------------------------------|
| `services/engine-wrapper/src/main.py`           | FastAPI app with /move, /health, /info           | ✓ VERIFIED | 116 lines; all 3 endpoints present; lifespan wired  |
| `services/engine-wrapper/src/engine.py`         | UCI lifecycle via python-chess                   | ✓ VERIFIED | 208 lines; EngineManager with start/stop/is_ready/get_move; run_in_executor wrapping confirmed |
| `services/engine-wrapper/src/models.py`         | Pydantic models for move API                     | ✓ VERIFIED | 73 lines; all 4 model classes present               |
| `services/engine-wrapper/Dockerfile.stockfish`  | Multi-stage build + tini                         | ✓ VERIFIED | 3-stage (engine-builder + python-builder + runtime); tini + ENTRYPOINT; USER 1001; sf_18 tag |
| `services/engine-wrapper/Dockerfile.ethereal`   | Multi-stage build + tini                         | ✓ VERIFIED | Same pattern; ENGINE_PATH/NAME set                  |
| `services/engine-wrapper/Dockerfile.gnuchess`   | Multi-stage build + tini + UCI wrapper           | ✓ VERIFIED | UCI wrapper script created with chmod +x in builder, copied to runtime |
| `services/engine-wrapper/Dockerfile.arasan`     | Multi-stage build + tini + NNUE                  | ⚠ PARTIAL  | Build/tini/USER correct; NNUE copied but EvalFile not configured |
| `services/engine-wrapper/Dockerfile.rubichess`  | Multi-stage build + tini                         | ✓ VERIFIED | File present with correct patterns; excluded from skaffold (ARM64 incompatibility) |
| `services/engine-wrapper/Dockerfile.crafty`     | Multi-stage build + tini                         | ✓ VERIFIED | File present with correct patterns; excluded from skaffold (ARM64 incompatibility) |
| `services/engine-wrapper/Dockerfile.lc0`        | Multi-stage build + tini + CPU backend           | ✓ VERIFIED | Added in Plan 05 to replace RubiChess/Crafty; WeightsFile + Backend=eigen in ENV |
| `services/game-manager/src/models.py`           | Game state models                                | ✓ VERIFIED | 104 lines; all 8 model classes present with correct field types |
| `services/game-manager/src/adjudication.py`     | All adjudication logic                           | ✓ VERIFIED | 210 lines; AdjudicationEngine with all 7 board rules + draw + resign; correct priority order |
| `services/game-manager/src/game.py`             | Game loop orchestrator                           | ✓ VERIFIED | 350 lines; GameRunner with run/\_request_move/\_play_move/\_build_pgn; eval normalization confirmed |
| `services/game-manager/src/main.py`             | FastAPI app with game endpoints                  | ✓ VERIFIED | 274 lines; /health + /games + /games/{id} + /status; background loop via asyncio.create_task |
| `services/game-manager/Dockerfile`              | Multi-stage build + tini                         | ✓ VERIFIED | 2-stage (builder + runtime); tini; USER 1001; ENTRYPOINT ["tini", "--"] |
| `deploy/helm/stockfish/Chart.yaml`              | Helm chart with chess-common                     | ✓ VERIFIED | chess-common dependency present                     |
| `deploy/helm/ethereal/Chart.yaml`               | Helm chart with chess-common                     | ✓ VERIFIED | chess-common dependency present                     |
| `deploy/helm/gnuchess/Chart.yaml`               | Helm chart with chess-common                     | ✓ VERIFIED | chess-common dependency present                     |
| `deploy/helm/arasan/Chart.yaml`                 | Helm chart with chess-common                     | ✓ VERIFIED | chess-common dependency present                     |
| `deploy/helm/rubichess/Chart.yaml`              | Helm chart with chess-common                     | ✓ VERIFIED | Present; engine excluded from skaffold deployment   |
| `deploy/helm/crafty/Chart.yaml`                 | Helm chart with chess-common                     | ✓ VERIFIED | Present; engine excluded from skaffold deployment   |
| `deploy/helm/lc0/Chart.yaml`                    | Helm chart with chess-common                     | ✓ VERIFIED | Added in Plan 05; chess-common dependency present   |
| `deploy/helm/game-manager/Chart.yaml`           | Helm chart with chess-common                     | ✓ VERIFIED | chess-common dependency present                     |
| `skaffold.yaml`                                 | Build + deploy all services                      | ✓ VERIFIED | 7 build artifacts (test-service + stockfish/ethereal/gnuchess/arasan/lc0/game-manager); 7 Helm releases; registry.localhost:5050 push, k3d-chess-registry:5050 pull |
| `Makefile`                                      | Engine workflow targets                          | ✓ VERIFIED | engine-logs, game-logs, engine-status, game-status, deploy-engines, helm-deps all present in .PHONY and implemented |

### Key Link Verification

| From                                        | To                                  | Via                                         | Status     | Details                                                                     |
|---------------------------------------------|-------------------------------------|---------------------------------------------|------------|-----------------------------------------------------------------------------|
| `engine-wrapper/src/main.py`                | `engine-wrapper/src/engine.py`      | `from .engine import EngineManager`         | ✓ WIRED    | Import confirmed; engine_manager = EngineManager(ENGINE_PATH); lifespan start/stop wired |
| `engine-wrapper/src/main.py`                | `engine-wrapper/src/models.py`      | `from .models import MoveRequest`           | ✓ WIRED    | Import confirmed; all 4 model classes imported and used in endpoint signatures |
| `engine-wrapper/Dockerfile.*`               | `engine-wrapper/src/`               | `COPY src/ ./src/`                          | ✓ WIRED    | All 7 Dockerfiles contain `COPY src/ ./src/` in runtime stage               |
| `game-manager/src/game.py`                  | Engine service REST API             | `httpx.AsyncClient.post(url, json=body)`    | ✓ WIRED    | `url = f"{engine.url}/move"` + `await self.client.post(url, json=body)` confirmed |
| `game-manager/src/game.py`                  | `game-manager/src/adjudication.py`  | `adjudicator.check_board_rules(board)`      | ✓ WIRED    | `self.adjudicator.check_board_rules(self.board)` called after every move; check_score_adjudication called after each black move |
| `game-manager/src/main.py`                  | `game-manager/src/game.py`          | `from .game import GameRunner`              | ✓ WIRED    | Import confirmed; `runner = GameRunner(config)` used in _game_loop()        |
| `deploy/helm/*/Chart.yaml`                  | `deploy/helm/chess-common`          | `repository: "file://../chess-common"`      | ✓ WIRED    | All 7 new charts (6 engines + game-manager) have chess-common dependency    |
| `deploy/helm/*/values.yaml`                 | k3d local registry                  | `k3d-chess-registry:5050/{engine}`          | ✓ WIRED    | All values.yaml use k3d-chess-registry:5050 (in-cluster pull address)       |
| `skaffold.yaml`                             | `services/engine-wrapper/Dockerfile.*` | `context: services/engine-wrapper`       | ✓ WIRED    | Each engine artifact uses shared engine-wrapper context with per-engine dockerfile |
| `deploy/helm/game-manager/values.yaml`      | `deploy/helm/*/values.yaml`         | ENGINE_LIST with engine DNS names           | ✓ WIRED    | ENGINE_LIST references 5 engines: stockfish, ethereal, gnuchess, arasan, lc0 at chess-engines.svc.cluster.local:8000 |
| `deploy/helm/arasan/values.yaml`            | `services/engine-wrapper/Dockerfile.arasan` | EvalFile URI option for NNUE       | ✗ NOT_WIRED | ENGINE_OPTIONS has no EvalFile; NNUE copied in Dockerfile but path not exposed to engine via UCI options |

### Data-Flow Trace (Level 4)

| Artifact                              | Data Variable       | Source                                                        | Produces Real Data | Status       |
|---------------------------------------|---------------------|---------------------------------------------------------------|--------------------|--------------|
| `engine-wrapper/src/main.py /move`    | MoveResponse        | engine_manager.get_move() -> SimpleEngine.analyse() via run_in_executor | Yes — real UCI analysis | ✓ FLOWING |
| `engine-wrapper/src/main.py /health`  | HealthResponse      | engine_manager.is_ready() -> SimpleEngine.ping()             | Yes — live UCI ping | ✓ FLOWING    |
| `game-manager/src/main.py /games`     | list[GameSummary]   | completed_games deque populated by background _game_loop()   | Yes — real game execution | ✓ FLOWING |
| `game-manager/src/game.py GameRunner` | MoveRecord.eval_cp  | httpx POST to engine /move endpoint + normalization          | Yes — real engine eval | ✓ FLOWING  |
| `game-manager/src/adjudication.py`    | GameResult          | board.is_checkmate/stalemate/etc. + score counters           | Yes — real board state | ✓ FLOWING  |

### Behavioral Spot-Checks

| Behavior                                | Command                                                              | Result                            | Status  |
|-----------------------------------------|----------------------------------------------------------------------|-----------------------------------|---------|
| All Python source files parse correctly | `python3 -c "import ast; ast.parse(open(f).read())"` for all 7 files | All 7 files SYNTAX OK            | ✓ PASS  |
| EngineManager uses run_in_executor      | `grep "run_in_executor" services/engine-wrapper/src/engine.py`       | Found in start(), is_ready(), get_move() | ✓ PASS |
| ENGINE_OPTIONS env var configured       | `grep "ENGINE_OPTIONS" services/engine-wrapper/src/engine.py`        | Present; reads and applies via configure() | ✓ PASS |
| All 7 adjudication conditions present   | `grep "is_checkmate\|is_stalemate\|...` in adjudication.py           | All 7 board rule methods confirmed | ✓ PASS |
| Eval normalization for black            | `grep "color == .black. and -raw_eval_cp"` in game.py                | Confirmed at line 156-159         | ✓ PASS  |
| Adjudication defaults match D-13/D-14  | Python check on models.py field defaults                             | All 6 default values match plan   | ✓ PASS  |
| Makefile targets present                | `grep "engine-logs\|game-logs\|..."` in Makefile                     | All 6 new targets in .PHONY       | ✓ PASS  |
| skaffold registry dual-hostname         | `grep "registry.localhost:5050"` count in skaffold.yaml              | 8 image refs (test + 5 engines + game-manager) | ✓ PASS |
| Live game orchestration (cluster)       | Requires live K8s cluster                                            | N/A — human checkpoint            | ? SKIP  |
| Arasan EvalFile configured              | `grep "EvalFile"` in deploy/helm/arasan/values.yaml                  | NOT FOUND                         | ✗ FAIL  |

### Requirements Coverage

| Requirement | Source Plan | Description                                                              | Status         | Evidence                                                                      |
|-------------|------------|-------------------------------------------------------------------------|----------------|-------------------------------------------------------------------------------|
| ENG-01      | 02-01, 02-03, 02-04 | Wrap 5-6 UCI engines as containerized microservices              | ✓ SATISFIED    | 7 Dockerfiles (6 original + lc0 as replacement); 5 engines in active skaffold deployment |
| ENG-02      | 02-01      | Engine services accept move requests via REST API                        | ✓ SATISFIED    | POST /move endpoint implemented and wired to real UCI analysis                |
| ENG-03      | 02-01      | Engine services handle UCI lifecycle correctly                           | ✓ SATISFIED    | EngineManager handles init, isready, position, go, quit with error recovery  |
| ENG-04      | 02-01, 02-02 | Engine containers include tini for signal forwarding                   | ✓ SATISFIED    | All 7 Dockerfiles (including game-manager) have tini + ENTRYPOINT ["tini", "--"] |
| GAME-01     | 02-02, 02-04 | Game manager orchestrates full games between two engines               | ✓ SATISFIED    | GameRunner.run() loop confirmed; background _game_loop() rotates through all engine pairs |
| GAME-02     | 02-02      | All game-ending conditions correctly detected                            | ✓ SATISFIED    | All 9 conditions in AdjudicationEngine: checkmate, stalemate, fivefold, 75-move, insufficient material, threefold, 50-move, draw_adjudication, resign_adjudication |
| GAME-03     | 02-02      | Time control supporting fixed movetime and classical (wtime/btime/inc)  | ✓ SATISFIED    | GameRunner supports both modes; classical clock tracking and time_forfeit implemented |
| GAME-04     | 02-02      | Score-based draw adjudication                                            | ✓ SATISFIED    | _check_draw_adjudication: 10cp/10moves/after move 40 defaults; configurable via env vars |
| GAME-05     | 02-02      | Resignation adjudication                                                 | ✓ SATISFIED    | _check_resign_adjudication: -500cp/5moves/after move 40 defaults; configurable via env vars |

### Anti-Patterns Found

| File                                         | Line | Pattern                                              | Severity    | Impact                                                                 |
|----------------------------------------------|------|------------------------------------------------------|-------------|------------------------------------------------------------------------|
| `deploy/helm/arasan/values.yaml`             | env  | ENGINE_OPTIONS missing EvalFile for NNUE weights     | ⚠ Warning   | Arasan may run in classical evaluation mode instead of NNUE mode, producing lower-quality evals. Summary claims EvalFile was added but it is absent from the actual file. |
| `services/engine-wrapper/Dockerfile.arasan`  | 40   | `COPY /arasan/network/*.nnue /usr/local/bin/` — glob may match 0 files | ⚠ Warning | If no .nnue files are present in /arasan/network/ at build time, COPY with glob silently copies nothing in some Docker versions |

### Human Verification Required

#### 1. Arasan NNUE Active in Cluster

**Test:** After deployment, exec into arasan pod and run the engine directly: `kubectl exec -n chess-engines deploy/arasan -- ls /usr/local/bin/*.nnue`. Then check engine startup logs: `kubectl logs -n chess-engines -l app.kubernetes.io/name=arasan | grep -i nnue`.
**Expected:** At least one .nnue file exists at /usr/local/bin/, and arasan logs show NNUE evaluation active (no "falling back to classical" messages). Move responses should show eval_cp values consistent with NNUE evaluation depth.
**Why human:** Cannot verify NNUE file auto-discovery without building and running the container. The EvalFile omission from ENGINE_OPTIONS is a code gap, but Arasan may have a default search path. Only live execution reveals whether NNUE is active.

#### 2. Score-Based Adjudication Observable at Runtime

**Test:** After arena has been running for 5+ games: `kubectl exec -n chess-services deploy/game-manager -- curl -s http://localhost:8000/games | python3 -m json.tool | grep termination`
**Expected:** At least one game shows termination=draw_adjudication or termination=resign_adjudication. If all games end in checkmate, temporarily lower thresholds: `kubectl set env deploy/game-manager -n chess-services RESIGN_SCORE_THRESHOLD=-200 RESIGN_MOVE_COUNT=3 RESIGN_MIN_MOVE=20`.
**Why human:** Score adjudication triggers depend on actual engine eval values during play. Code is verified correct but runtime trigger requires real game execution.

#### 3. tini PID 1 with No Zombie Processes

**Test:** `kubectl exec -n chess-engines deploy/stockfish -- ps aux`
**Expected:** PID 1 is tini, one python/uvicorn process, one stockfish process. No [defunct] processes.
**Why human:** Process table inspection requires live cluster access.

### Gaps Summary

One concrete gap was found that differs from what the SUMMARY claims:

**Arasan EvalFile omission (⚠ Warning severity):** The 02-05-SUMMARY.md explicitly states "deploy/helm/arasan/values.yaml — Added EvalFile UCI option env var" as a file modified, and the fix description says "Set EvalFile UCI option in the engine wrapper initialization via env var." However, the actual `deploy/helm/arasan/values.yaml` contains `ENGINE_OPTIONS: '{"Threads": "1", "Hash": "64"}'` — no EvalFile key. The Dockerfile.arasan correctly copies `*.nnue` files to `/usr/local/bin/`, but without EvalFile in ENGINE_OPTIONS, Arasan relies on auto-discovery of the NNUE file. Whether Arasan succeeds depends on its default search behavior, which varies by version. This was marked as a verified fix in the summary but the fix was either not committed, reverted, or the summary was inaccurate.

The fix is straightforward: add `"EvalFile": "/usr/local/bin/<nnue-filename>"` to ENGINE_OPTIONS in arasan/values.yaml once the exact filename is known from a test build.

All other phase goals are fully achieved:
- Engine wrapper pattern (FastAPI + python-chess + UCI) is substantive and correctly wired
- All 9 game-ending conditions are implemented with correct priority ordering
- Eval normalization (white's perspective) is consistently applied throughout
- PGN Seven Tag Roster generation is wired to completed games
- Background game loop continuously rotates through all engine pairings
- Deployment infrastructure (Helm charts, Skaffold, Makefile) is complete for the 5-engine active roster (stockfish, ethereal, gnuchess, arasan, lc0)
- RubiChess and Crafty are architecturally complete but intentionally excluded from the ARM64 deployment roster — their Dockerfiles and Helm charts remain for future x86 deployments

---

_Verified: 2026-04-03T18:30:00Z_
_Verifier: Claude (gsd-verifier)_
