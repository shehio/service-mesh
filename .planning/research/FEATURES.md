# Feature Research

**Domain:** Chess Engine Arena / Continuous Engine-vs-Engine Tournament Platform
**Researched:** 2026-04-03
**Confidence:** HIGH

Research based on analysis of TCEC (Top Chess Engine Championship), CCRL (Computer Chess Rating Lists), cutechess-cli, Arena Chess GUI, Lichess analysis features, and the broader computer chess ecosystem. This project is not a generic chess platform -- it is a **continuous engine-vs-engine arena** with an infrastructure learning goal (Istio/Envoy service mesh). Feature decisions should reflect both the chess domain and the service mesh showcase.

---

## Feature Landscape

### Table Stakes (Users Expect These)

Features that any serious engine-vs-engine platform must have. Without these, the arena feels broken or toy-like.

| # | Feature | Why Expected | Complexity | Notes |
|---|---------|--------------|------------|-------|
| T1 | **UCI Protocol Communication** | Every competitive chess engine speaks UCI. Without proper UCI wrapping (position setup, go commands, bestmove parsing, info line parsing), engines cannot play. | Medium | python-chess provides UCI abstraction. Must handle edge cases: engine crashes, timeouts, malformed output. Each engine runs as a separate microservice wrapping UCI stdin/stdout. |
| T2 | **Correct Game Adjudication** | Games must end properly: checkmate, stalemate, threefold repetition, fivefold repetition (auto-draw), fifty-move rule, seventy-five-move rule (auto-draw), insufficient material. Missing any of these makes results invalid. | Medium | python-chess handles detection. Fivefold and seventy-five-move are mandatory auto-draws per FIDE rules. Threefold and fifty-move are claimable -- in engine-vs-engine, implement as automatic. |
| T3 | **Time Control Management** | Engines need time limits or games run forever (or engines play instantly with no thinking). Must support at least fixed time per move (movetime) and classical time controls (wtime/btime with increment). | Medium | UCI go command supports movetime, wtime/btime/winc/binc, depth, nodes. Start with fixed movetime (simplest), add classical time controls later. Time control affects Elo accuracy. |
| T4 | **PGN Game Recording** | PGN (Portable Game Notation) is the universal chess game format. Every game must be stored as valid PGN with the Seven Tag Roster (Event, Site, Date, Round, White, Black, Result) plus moves. Without PGN export, data is trapped. | Low | python-chess generates PGN natively. Store raw PGN in PostgreSQL alongside structured move data. Include engine evaluation comments in PGN for richer archives. |
| T5 | **Elo Rating System** | The fundamental metric for comparing engine strength. Without Elo, there is no meaningful ranking. Users of any engine comparison platform expect ratings. | Medium | Use BayesElo (what CCRL uses) or Ordo (what TCEC/CEGT uses). Ordo is simpler and produces standard Elo-compatible ratings. BayesElo handles draw rates better. Recommend starting with a simple Elo implementation (K-factor based), then graduating to Ordo for production ratings. |
| T6 | **Continuous Matchmaking** | The core value proposition: engines play non-stop, data flows continuously. Must rotate opponents fairly so all pairings get games. | Medium | Round-robin rotation is the gold standard for fairness (every engine plays every other engine equally). Track games-played per pairing to ensure balance. Color alternation (each pairing plays equal white/black games) is critical for fair Elo. |
| T7 | **Game Replay / Browser** | Users must be able to browse completed games and step through moves. This is the minimum viable "view" of the data. Without it, the arena is a black box. | Medium | Requires a chessboard UI component, move list, and forward/back navigation. Chessground (Lichess's library) is the best open-source board UI. |
| T8 | **Basic Dashboard with Live Game View** | Watching the current game in progress is the "heartbeat" of the arena. Users need to see that the system is alive and producing games. | High | Requires real-time updates (WebSocket or SSE) from the game service to the frontend. Show the board, current engine names, move list, and game clock. |
| T9 | **REST API** | Programmatic access to games, ratings, and statistics. Required for any serious platform and for integration with external tools. | Medium | Standard CRUD for games, engines, ratings. PGN download endpoints. Query by engine, date range, opening, result. Pagination for game lists. |
| T10 | **Engine Evaluation Capture** | Record the engine's own evaluation (centipawn score, depth, PV line) for each move. This is available for free from UCI info lines and is expected by anyone analyzing engine games. | Low | Parse UCI info strings during play: score cp/mate, depth, seldepth, pv, nodes, nps, time. Store per-move alongside the game record. This is nearly zero extra cost since the data streams from engines naturally. |

### Differentiators (Competitive Advantage)

Features that elevate the platform beyond basic engine tournament software. These are where the service mesh architecture and continuous-play model create unique value.

| # | Feature | Value Proposition | Complexity | Notes |
|---|---------|-------------------|------------|-------|
| D1 | **Per-Move Evaluation Graph** | Visual eval curve showing how the game swung. Lichess popularized this -- it turns a boring draw into a visible story of missed chances and tactical swings. Far more engaging than raw PGN. | Medium | Plot centipawn evaluation (from T10) over move number. Classify moves as brilliant/good/inaccuracy/mistake/blunder based on eval delta thresholds. Standard thresholds: blunder > 200cp loss, mistake > 100cp, inaccuracy > 50cp. |
| D2 | **Opening Statistics per Engine** | "Stockfish scores 72% with the Sicilian but only 48% with the French." Opening-specific win rates per engine reveal personality differences between engines. Unique insight from continuous play. | Medium | Classify games by ECO code (A00-E99) using the opening moves. Aggregate win/draw/loss per engine per opening. python-chess doesn't do ECO classification natively -- use an ECO lookup table (publicly available, ~500 entries mapping move sequences to codes). |
| D3 | **Head-to-Head Cross Table** | Tournament-style cross table showing every engine's record against every other engine. The definitive "who beats whom" view. Standard in TCEC/CCRL but rarely available in real-time from a continuous system. | Low | Simple aggregation from game results. Display as NxN grid with W-D-L records per cell. Update in real-time as games complete. Low complexity because it is pure query/aggregation. |
| D4 | **Elo Rating History Over Time** | Track how ratings evolve game-by-game or day-by-day. Shows rating convergence, which engines are improving (if versions change), and how stable the rating system is. | Low | Store rating snapshots after each game or at regular intervals. Plot as time series. Valuable for understanding when ratings have "converged" (stabilized after enough games). |
| D5 | **Blunder/Brilliancy Detection** | Flag moves where engines made surprising choices -- large eval drops (blunders) or moves that were only best at deep depths (brilliancies). Makes game browsing much more interesting. | Medium | Requires a reference engine evaluation at consistent depth (or use the opponent's eval). Compare move played vs best move eval. This is already partially covered by T10 if both engines' evals are captured. Full analysis requires post-game re-evaluation with a reference engine (Stockfish), which is expensive. Start with simpler eval-delta from the playing engines' own assessments. |
| D6 | **Service Mesh Observability Dashboard** | Visualize Istio metrics: request latency between services, error rates, circuit breaker trips, mTLS status, traffic flow. This is the infrastructure showcase -- unique to this project. No other chess engine platform exposes its service mesh internals. | High | Leverage Istio's built-in Prometheus metrics + Grafana dashboards + Kiali service graph. The chess domain provides a compelling visual: "watch the matchmaker talk to engines, see latency spike when Lc0 thinks deeply." This is a learning/showcase feature, not a chess feature. |
| D7 | **Draw Adjudication (Score-Based)** | End games early when both engines agree the position is drawn (e.g., both eval near 0.0 for 10+ moves). Prevents 200-move shuffling games that waste compute. TCEC and cutechess-cli both support this. | Low | If both engines report abs(eval) < threshold (e.g., 10cp) for N consecutive moves (e.g., 10), adjudicate as draw. Similarly for resignations: if one engine reports eval < -500cp for N moves, adjudicate as loss. Configurable thresholds. |
| D8 | **Resignation Adjudication** | End games early when one engine's position is hopeless. Saves significant time in clearly decided games. | Low | Similar to D7. If engine reports eval worse than -X centipawns for N consecutive moves, adjudicate as loss for that side. Cutechess-cli uses -score cp 600 movelimit 10 as default. |
| D9 | **Opening Book Control** | Use a curated opening book to start games from interesting positions rather than always from the starting position. Reduces early-game repetition and ensures diverse game content. TCEC mandates shared opening books for fairness. | Medium | Support Polyglot (.bin) or PGN opening books. python-chess can read Polyglot books. Alternatively, use EPD/FEN position files. Each game pair should use the same opening with colors reversed (matched pairs) for statistical fairness. |
| D10 | **Distributed Tracing per Game** | Trace a single game's lifecycle across services: matchmaker selects pairing, game service creates game, engine services exchange moves, analyzer scores positions, database records result. Unique debugging and educational value. | High | Istio injects trace headers automatically. Use Jaeger or Zipkin. The trace shows: matchmaker -> game-service -> engine-white -> engine-black -> analyzer -> postgres. Each move is a span. This is the service mesh learning goal made tangible. |
| D11 | **Multi-Game View** | Show multiple games in progress simultaneously (like Chessify's multi-board view for tournaments). If the arena runs fast time controls, several games may be active at once. | Medium | Grid layout with small chessboards, eval bars, and engine names. Requires WebSocket multiplexing. Only relevant if running multiple concurrent games (which the matchmaker should support for throughput). |
| D12 | **Endgame Tablebase Integration** | Provide Syzygy tablebase access to engines for perfect endgame play. Standard in TCEC. Eliminates endgame mistakes and shortens games. | Medium | Mount Syzygy tablebase files as a volume in K8s. 6-piece tables are ~150GB, 7-piece tables are ~140TB (impractical locally). Use 5-piece (~1GB) or 6-piece for local development. Configure each engine's UCI SyzygyPath option. python-chess also supports probing for post-game analysis. |

### Anti-Features (Commonly Requested, Often Problematic)

Features to explicitly NOT build. These are traps that waste effort or conflict with the project's purpose.

| # | Anti-Feature | Why Avoid | What to Do Instead |
|---|--------------|-----------|-------------------|
| A1 | **Human vs Engine Play** | Already declared out of scope in PROJECT.md. This is an engine-vs-engine arena, not a chess playing platform. Adding human play requires real-time input handling, skill calibration, cheat detection, and fundamentally different UX. It is a different product. | Provide game replay and analysis for humans to study engine games. The value is observing and learning, not participating. |
| A2 | **Custom Chess Engine Development** | Building a chess engine from scratch is a multi-year effort and a completely separate domain (search algorithms, evaluation functions, neural networks). The project wraps existing engines. | Focus on the wrapping, infrastructure, and analysis layers. If engine behavior customization is desired, expose UCI option configuration (hash size, threads, contempt, etc.) per engine. |
| A3 | **Real-Time Streaming to External Platforms** | Twitch/YouTube integration, PGN broadcasting to chess servers, etc. Adds significant complexity (encoding, streaming protocols, platform APIs) with minimal learning value for the service mesh goal. | Provide a web dashboard and REST API. External consumers can poll the API. If live viewing is needed, the built-in dashboard with WebSocket updates is sufficient. |
| A4 | **Mobile App** | Already out of scope. A responsive web dashboard covers mobile viewing. Building a native app doubles the frontend effort for marginal benefit on a developer/learning project. | Make the web dashboard responsive. Works on mobile browsers without native app overhead. |
| A5 | **Chess960 / Fischer Random** | Variant chess formats require different starting position generation, castling rule modifications, and opening book incompatibility. Added complexity for a niche feature. | Support standard chess first. Chess960 can be a future extension if the architecture cleanly separates position setup from game logic. The UCI protocol supports Chess960 via the UCI_Chess960 option, so it is not impossible -- just premature. |
| A6 | **User Accounts and Authentication** | This is a monitoring/observation platform, not a multi-user SaaS. Adding auth, roles, sessions, and user management is significant overhead for a system that primarily runs autonomously and is observed. | Run the dashboard as a read-only view. If access control is needed, use Istio's built-in AuthorizationPolicy for API access. No user database needed. |
| A7 | **Engine Version Management / Auto-Update** | Automatically downloading, compiling, and deploying new engine versions is a supply chain and DevOps problem that distracts from the core project. Engine binaries change infrequently. | Pin engine versions in Docker images. Update manually by rebuilding containers when a new engine release warrants testing. Track the engine version in game metadata. |
| A8 | **Glicko-2 Rating System** | Glicko-2 was designed for human players whose skill changes over time and whose rating reliability degrades with inactivity. Chess engines have fixed strength (same binary = same strength). Glicko's rating deviation concept adds complexity without benefit for engines. | Use standard Elo or Ordo. Rating deviation is irrelevant when engines play continuously and their strength does not change between games. |

---

## Feature Dependencies

```
T1 (UCI Communication) ------> T3 (Time Control) -------> T6 (Matchmaking)
       |                              |                          |
       v                              v                          v
T10 (Eval Capture) -------> T4 (PGN Recording) -------> T5 (Elo Ratings)
       |                              |                          |
       v                              v                          v
D1 (Eval Graph)              T7 (Game Replay)            D4 (Elo History)
D5 (Blunder Detection)       T9 (REST API)               D3 (Cross Table)
                                     |
                                     v
                              T8 (Dashboard + Live View)
                                     |
                                     v
                              D11 (Multi-Game View)
                              D6 (Mesh Observability)
                              D10 (Distributed Tracing)

Standalone (minimal dependencies):
  T2 (Game Adjudication) -- needs T1 only
  D2 (Opening Stats) -- needs T4 (recorded games with moves)
  D7 (Draw Adjudication) -- needs T10 (eval capture during play)
  D8 (Resignation Adjudication) -- needs T10
  D9 (Opening Book) -- needs T1, T6
  D12 (Tablebase Integration) -- needs engine containers (T1)
```

**Critical path:** T1 -> T2/T3 -> T6 -> T4/T10 -> T5 -> T7/T8/T9

Without UCI communication (T1) and correct adjudication (T2), nothing works. Without matchmaking (T6), no games are generated. Without recording (T4), nothing is preserved. Everything else builds on this foundation.

---

## MVP Definition

The MVP must demonstrate the core loop: **engines play, games are recorded, results are queryable.**

### MVP (Phase 1) -- Must Ship

1. **T1: UCI Communication** -- Wrap at least 2 engines (Stockfish + one other) as microservices
2. **T2: Game Adjudication** -- All draw and win conditions correctly detected
3. **T3: Time Control** -- Fixed movetime (e.g., 1 second per move) for simplicity
4. **T4: PGN Recording** -- Games stored in PostgreSQL with valid PGN
5. **T6: Continuous Matchmaking** -- Simple round-robin rotation
6. **T10: Eval Capture** -- Store engine eval per move (free data from UCI)
7. **T9: REST API** -- Endpoints to list games, get game by ID, get PGN

### MVP+ (Phase 2) -- Core Analytics

8. **T5: Elo Ratings** -- Basic Elo calculation from game results
9. **T7: Game Replay** -- Web-based move-by-move replay
10. **T8: Dashboard** -- Live game view + standings
11. **D1: Eval Graph** -- Per-game evaluation curve
12. **D3: Cross Table** -- Head-to-head results grid

### Defer

- **D2: Opening Stats** -- Needs ECO classification work, defer until game volume justifies it
- **D5: Blunder Detection** -- Post-game re-analysis is computationally expensive; start with simple eval-delta from playing engines
- **D6: Mesh Observability** -- Important learning goal but not chess-functional; add once core chess loop is solid
- **D9: Opening Book** -- Starting from standard position is fine for MVP; add books to improve game variety later
- **D10: Distributed Tracing** -- Infrastructure feature; add when service count grows
- **D11: Multi-Game View** -- Only needed at scale
- **D12: Tablebase Integration** -- Nice to have; 5-piece tables are small but need container volume mounts

---

## Feature Prioritization Matrix

| Feature | User Value | Infrastructure Learning | Complexity | Priority |
|---------|-----------|------------------------|------------|----------|
| T1: UCI Communication | Critical | Low | Medium | P0 |
| T2: Game Adjudication | Critical | Low | Medium | P0 |
| T3: Time Control | Critical | Low | Medium | P0 |
| T4: PGN Recording | Critical | Low | Low | P0 |
| T6: Matchmaking | Critical | Medium | Medium | P0 |
| T10: Eval Capture | High | Low | Low | P0 |
| T9: REST API | High | Medium | Medium | P0 |
| T5: Elo Ratings | High | Low | Medium | P1 |
| T7: Game Replay | High | Low | Medium | P1 |
| T8: Dashboard | High | Medium | High | P1 |
| D1: Eval Graph | Medium | Low | Medium | P1 |
| D3: Cross Table | Medium | Low | Low | P1 |
| D7: Draw Adjudication | Medium | Low | Low | P1 |
| D8: Resign Adjudication | Medium | Low | Low | P1 |
| D4: Elo History | Medium | Low | Low | P2 |
| D2: Opening Stats | Medium | Low | Medium | P2 |
| D9: Opening Book | Medium | Low | Medium | P2 |
| D5: Blunder Detection | Medium | Low | Medium | P2 |
| D12: Tablebase Integration | Low | Medium | Medium | P2 |
| D6: Mesh Observability | Low (chess) / High (learning) | Critical | High | P2 |
| D10: Distributed Tracing | Low (chess) / High (learning) | Critical | High | P2 |
| D11: Multi-Game View | Low | Low | Medium | P3 |

---

## Competitor Feature Analysis

### TCEC (Top Chess Engine Championship)

The gold standard for engine-vs-engine competition. Seasons run 24/7 with live broadcast.

| Feature | TCEC Has It? | Relevance to This Project |
|---------|-------------|--------------------------|
| Live game broadcast with eval bar | Yes | Table stakes (T8) |
| Multi-division league structure | Yes | Not needed -- continuous play, not seasons |
| Shared opening book (high/medium/low bias) | Yes | Differentiator (D9) -- improves game variety |
| Score-based draw/resign adjudication | Yes | Differentiator (D7, D8) -- saves compute |
| PGN archive with engine eval comments | Yes | Table stakes (T4, T10) |
| Elo ratings (Ordo) | Yes | Table stakes (T5) |
| Cross table | Yes | Differentiator (D3) |
| Chat / community features | Yes | Anti-feature (A6) -- not needed |
| Superfinal format | Yes | Not applicable -- continuous, not knockout |
| 7-piece Syzygy tablebases | Yes | Differentiator (D12) -- use 5/6 piece locally |
| Detailed hardware specs per engine | Yes | Useful metadata -- track CPU/memory limits in K8s |

### cutechess-cli

The de facto standard for automated engine testing. CLI-only, no web interface.

| Feature | cutechess-cli Has It? | Relevance to This Project |
|---------|----------------------|--------------------------|
| Round-robin, gauntlet, knockout, Swiss | Yes | Matchmaking inspiration (T6) |
| Opening book support (PGN/EPD) | Yes | Differentiator (D9) |
| Draw adjudication (score threshold) | Yes | Differentiator (D7) |
| Resign adjudication | Yes | Differentiator (D8) |
| Parallel game execution | Yes | Architecture consideration -- multiple game pods |
| PGN output with eval | Yes | Table stakes (T4, T10) |
| SPRT (Sequential Probability Ratio Test) | Yes | Not needed -- SPRT is for A/B testing engine changes |
| Web UI | No | Major differentiator -- this project has a dashboard |
| Persistent storage / database | No | Major differentiator -- PostgreSQL + Elasticsearch |
| Elo calculation | Basic | This project does it better with historical tracking (D4) |

### CCRL (Computer Chess Rating Lists)

Community-driven rating list. Not a platform, but a methodology.

| Feature | CCRL Has It? | Relevance to This Project |
|---------|-------------|--------------------------|
| BayesElo rating calculation | Yes | Rating methodology option (T5) |
| Standardized time controls | Yes | Important for rating accuracy (T3) |
| Shared opening book | Yes | Fairness requirement (D9) |
| Cross-platform tester coordination | Yes | Not needed -- single cluster |
| Historical rating data | Yes | Differentiator (D4) |
| Game downloads | Yes | Table stakes (T9 API) |

### Lichess Analysis Board (for analysis features)

Not a tournament platform, but the benchmark for chess analysis UX.

| Feature | Lichess Has It? | Relevance to This Project |
|---------|----------------|--------------------------|
| Eval graph over game | Yes | Key differentiator (D1) |
| Move classification (blunder/mistake/etc.) | Yes | Differentiator (D5) |
| Opening explorer with win rates | Yes | Differentiator (D2) |
| Game replay with board | Yes | Table stakes (T7) |
| PGN/FEN export | Yes | Table stakes (T4) |
| Server-side Stockfish analysis | Yes | Potentially useful for D5 post-game analysis |
| Move time display | Yes | Good metadata to capture from UCI |

---

## Sources

- [Top Chess Engine Championship - Wikipedia](https://en.wikipedia.org/wiki/Top_Chess_Engine_Championship) -- TCEC format, rules, features
- [TCEC Rules - TCEC Wiki](https://wiki.chessdom.org/Rules) -- Adjudication, opening books, tablebase policies
- [TCEC Live Broadcast](https://tcec.chessdom.com/) -- Live dashboard features reference
- [cutechess-cli - Chessprogramming Wiki](https://www.chessprogramming.org/Cutechess-cli) -- Tournament format, adjudication features
- [cutechess-cli Documentation](https://github.com/cutechess/cutechess/blob/master/docs/cutechess-cli.6) -- CLI options and capabilities
- [python-chess UCI Engine Communication](https://python-chess.readthedocs.io/en/latest/engine.html) -- UCI abstraction, info parsing, analysis API
- [python-chess Syzygy Probing](https://python-chess.readthedocs.io/en/latest/syzygy.html) -- Tablebase integration
- [CCRL - Chessprogramming Wiki](https://www.chessprogramming.org/CCRL) -- Rating methodology (BayesElo)
- [Engine Rating Lists - Chessprogramming Wiki](https://www.chessprogramming.org/Engine_Rating_Lists) -- CCRL vs CEGT methodology comparison
- [BayesianElo](https://www.remi-coulom.fr/Bayesian-Elo/) -- BayesElo rating system
- [Match Statistics - Chessprogramming Wiki](https://www.chessprogramming.org/Match_Statistics) -- Cross tables, head-to-head
- [ECO - Chessprogramming Wiki](https://www.chessprogramming.org/ECO) -- Opening classification system
- [PGN Standard Specification](http://www.saremba.de/chessgml/standards/pgn/pgn-complete.htm) -- PGN format details
- [Chessground - Lichess GitHub](https://github.com/lichess-org/chessground) -- Board visualization library
- [Centipawn Analysis - ChessBase](https://en.chessbase.com/post/centipawn-analysis-evaluating-strength-with-an-engine) -- Blunder detection thresholds
- [UCI Protocol Specification](https://www.chessprogramming.org/UCI) -- Time control, engine communication
- [Stockfish UCI Commands](https://official-stockfish.github.io/docs/stockfish-wiki/UCI-&-Commands.html) -- UCI go parameters
- [Arena Chess GUI](http://www.playwitharena.de/) -- Desktop tournament software features
- [Innovations in TCEC Season 28 - Chessdom](https://www.chessdom.com/innovations-in-top-chess-engine-championship-season-28/) -- Recent TCEC feature evolution
