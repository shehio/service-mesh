---
phase: 04-analytics-ratings
plan: 02
subsystem: analytics
tags: [elo, rating, python, dataclass, pure-functions, tdd, pytest]

# Dependency graph
requires:
  - phase: 04-analytics-ratings/04-01
    provides: services/analyzer package layout (src/, tests/unit/), pyproject.toml with pytest config, Wave 0 test_elo.py stub
provides:
  - "services/analyzer/src/elo.py — pure-function Elo math module (K=32, initial=1500)"
  - "EloUpdate frozen dataclass with integer ratings/deltas (no float leaks)"
  - "expected_score(a, b) — zero-sum symmetric [0,1] score function"
  - "compute_update(white, black, result, k=32) — single-game rating update"
  - "ValueError defense against invalid/unfinished game result strings"
  - "28 passing unit tests (15 test functions + 13 parametrized expansions)"
affects: [04-04, phase-5-api]

# Tech tracking
tech-stack:
  added: []  # No new deps — pure-function math, uses stdlib dataclass only
  patterns:
    - "Pure functions over frozen dataclasses (not class hierarchies)"
    - "Parametrized pytest tests for symmetry/zero-sum invariants"
    - "TDD RED -> GREEN commit pair (test_elo first, elo.py second)"
    - "Inline math with cited source (elote line reference) instead of pulling small deps"

key-files:
  created:
    - "services/analyzer/src/elo.py"
    - ".planning/phases/04-analytics-ratings/deferred-items.md"
  modified:
    - "services/analyzer/tests/unit/test_elo.py (Wave 0 stub -> 15 real tests, skip marker removed)"

key-decisions:
  - "Inlined Elo math (~100 LOC) instead of pulling elote library — Glicko-2 is out of scope so elote's competitor hierarchy is dead weight"
  - "Frozen dataclass for EloUpdate — immutability + value equality gives clean test assertions"
  - "round() for final integer (not int() truncation) — bankers rounding is defensible and matches test expectations (1516/1484 exact)"
  - "Parametrized invalid-result test covers 6 bad strings including '*' unfinished games — defends against corrupt data flowing from Phase 2 adjudication"
  - "Zero-sum delta tolerance of abs(sum) <= 1 accounts for rounding at extreme rating gaps (e.g., 2500 vs 800 draw)"

patterns-established:
  - "Pure-function modules live in src/ with NO DB/HTTP/state coupling — testable in 0.01s with zero fixtures"
  - "Parametrized symmetry tests prove mathematical invariants without enumerating cases"
  - "TDD commit pair: test(NN-NN) first, feat(NN-NN) second — enables independent review of contract vs implementation"

requirements-completed: [ANLYT-01]

# Metrics
duration: 3m
completed: 2026-04-05
---

# Phase 4 Plan 02: Elo Math Module Summary

**Pure-function Elo rating engine (K=32, initial=1500) with 28 green unit tests — drop-in contract for Plan 04-04's `process_game` caller.**

## Performance

- **Duration:** ~3 minutes
- **Started:** 2026-04-05T06:56:05Z
- **Completed:** 2026-04-05T06:59:12Z
- **Tasks:** 1 (TDD — 2 commits: RED test, GREEN feat)
- **Files modified:** 2 (1 new, 1 filled-in)
- **Test runtime:** 0.01s (28 tests, in-memory math)

## Accomplishments

- Shipped `services/analyzer/src/elo.py` implementing standard Elo math with K=32 per D-06 and integer rounding per D-07
- `compute_update(white, black, result)` handles all three legal result strings and raises `ValueError` on the 6 invalid strings tested (`""`, `"*"`, `"foo"`, `"win"`, `"1-1"`, `"1/2"`)
- `expected_score(a, b)` verified zero-sum symmetric across 5 rating pairs (including extreme 2200 vs 1100) and monotonic wrt rating
- Verified exact hand-computed values: `compute_update(1500, 1500, "1-0") == EloUpdate(1516, 1484, +16, -16)` and underdog `compute_update(1400, 1600, "1-0")` yields white_delta of exactly +24
- 15 test functions, 13 parametrized expansions, 28 total collected tests, all green in 10ms
- Removed Wave 0 `pytestmark = pytest.mark.skip` marker from `test_elo.py`
- Contract for Plan 04-04 verified: all 5 exports (`compute_update`, `expected_score`, `EloUpdate`, `K_FACTOR`, `INITIAL_RATING`) importable via `from src.elo import ...`

## Task Commits

Each step was committed atomically (with `--no-verify` per parallel-wave protocol):

1. **Task 1 (RED): Add failing Elo math test suite** — `e8be80a` (test)
2. **Task 1 (GREEN): Implement Elo math module** — `a727d32` (feat)

_This TDD task produced two commits (test first, then feat) as prescribed in the execute-plan workflow._

## Files Created/Modified

- `services/analyzer/src/elo.py` (NEW, 104 lines) — Elo constants, `EloUpdate` frozen dataclass, `expected_score()`, `compute_update()`
- `services/analyzer/tests/unit/test_elo.py` (REPLACED, 131 lines) — 15 test functions including parametrized invalid-result, symmetry, and zero-sum cases; skip marker removed
- `.planning/phases/04-analytics-ratings/deferred-items.md` (NEW) — Logs `uv.lock` generation as out-of-scope artifact

## Decisions Made

- **Inlined the formula instead of pulling elote.** RESEARCH.md §Pattern 2 and CLAUDE.md both flag elote as an option, but Glicko-2 is explicitly out of scope (REQUIREMENTS.md) and the Elo formula is 30 lines. A third-party dep for 30 lines of math adds a supply-chain surface area with zero benefit.
- **Frozen dataclass over NamedTuple or plain dict.** `@dataclass(frozen=True)` gives immutability, value equality (test assertions like `== EloUpdate(...)` just work), and typed attribute access with one decorator.
- **`round()` over `int()` or `math.floor()`.** Python 3 `round()` is banker's rounding (half-to-even), which produces the hand-verified values (1516/1484) documented in the plan's behavior contract. Truncation would give 1515/1483 drift.
- **Parametrized bad-result test covers 6 strings.** The plan only required 4 (`*`, ``, `foo`, `win`) — I added `1-1` and `1/2` because the ValueError branch is the only defense against corrupt data from Phase 2, and cheap parametrization is free test coverage.

## Deviations from Plan

None that affected semantics. Two minor process notes:

1. **`uv.lock` generated as tooling side-effect.** Running `uv pip install -e '.[dev]'` created `services/analyzer/uv.lock`, which is untracked. The matchmaker service does not ship a `uv.lock` (existing convention) and the repo `.gitignore` doesn't cover it. Logged to `deferred-items.md` rather than silently expanding plan scope to add `.gitignore` rules or commit the lockfile. Zero impact on correctness.
2. **No matchmaker `pyproject.toml` edit needed.** The plan's optional STEP 4 contingency (adding `[build-system]` to matchmaker if path dep resolution failed) was NOT triggered — `uv pip install -e '.[dev]'` from `services/analyzer/` succeeded cleanly on first try.

**Total deviations:** 0 auto-fixes applied. Plan executed exactly as written.

## Issues Encountered

None. TDD cycle was clean: RED (ImportError as expected), implement, GREEN on first run with 28/28 tests passing in 0.01s.

## User Setup Required

None — pure math module with no external services, no secrets, no network calls.

## Next Phase Readiness

**Plan 04-04 (`process_game` pipeline) can now consume this module.** The contract is frozen at:

```python
from src.elo import (
    compute_update,      # (white:int, black:int, result:str) -> EloUpdate
    expected_score,      # (a:float, b:float) -> float in [0, 1]
    EloUpdate,           # frozen dataclass with white_new/black_new/white_delta/black_delta
    K_FACTOR,            # 32
    INITIAL_RATING,      # 1500
)
```

Plan 04-04's `processor.py` should:
1. Read `GameModel.result` (VARCHAR(10)) from a newly-processed game
2. Fetch current `engine_ratings.rating` for both engines (inserting at `INITIAL_RATING` if first-seen)
3. Call `compute_update(white.rating, black.rating, game.result)` inside a single DB transaction
4. Write `update.white_new` / `update.black_new` back, set `processed_at = now()`
5. Let the `ValueError` branch bubble up on `result='*'` — the caller should decide whether to skip unfinished games or treat them as data-corruption alerts

No blockers. The module is fully self-contained, has zero runtime dependencies beyond stdlib, and Plan 04-03 (ECO classifier) is touching disjoint files so the parallel wave has no merge conflicts.

## Self-Check: PASSED

- FOUND: `services/analyzer/src/elo.py`
- FOUND: `services/analyzer/tests/unit/test_elo.py` (skip marker removed)
- FOUND: `.planning/phases/04-analytics-ratings/deferred-items.md`
- FOUND: `.planning/phases/04-analytics-ratings/04-02-SUMMARY.md`
- FOUND commit `e8be80a` (RED test)
- FOUND commit `a727d32` (GREEN feat)
- Module contains `K_FACTOR: int = 32`, `INITIAL_RATING: int = 1500`, `def compute_update(`, `def expected_score(`
- 28/28 tests passing via `uv run pytest tests/unit/test_elo.py -x -q` (0.01s)

---
*Phase: 04-analytics-ratings*
*Completed: 2026-04-05*
