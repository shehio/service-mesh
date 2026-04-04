---
phase: 4
slug: analytics-ratings
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-04
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.x + pytest-asyncio |
| **Config file** | `services/analyzer/pyproject.toml` (new, Wave 0 installs) |
| **Quick run command** | `cd services/analyzer && uv run pytest tests/unit -x -q` |
| **Full suite command** | `cd services/analyzer && uv run pytest` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run quick command for the touched service
- **After every plan wave:** Run full suite
- **Before `/gsd:verify-work`:** Full suite must be green for both `services/analyzer` and `services/matchmaker`
- **Max feedback latency:** 20 seconds

---

## Per-Task Verification Map

*Filled by planner — every task must resolve to a concrete automated command or a Wave 0 stub.*

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 04-01-XX | 01 | 0 | ANLYT-01/03 | scaffold | `test -f services/analyzer/pyproject.toml` | ❌ W0 | ⬜ pending |
| 04-02-XX | 02 | 1 | ANLYT-01 | unit | `uv run pytest tests/unit/test_elo.py -x -q` | ❌ W0 | ⬜ pending |
| 04-03-XX | 03 | 1 | ANLYT-03 | unit | `uv run pytest tests/unit/test_eco_classifier.py -x -q` | ❌ W0 | ⬜ pending |
| 04-04-XX | 04 | 2 | ANLYT-01/03 | integration | `uv run pytest tests/integration/test_processor.py -x -q` | ❌ W0 | ⬜ pending |

*Planner to expand per-task rows as plans are finalized. Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `services/analyzer/pyproject.toml` — project scaffold + dev deps (pytest, pytest-asyncio, httpx, ruff, mypy)
- [ ] `services/analyzer/tests/__init__.py`
- [ ] `services/analyzer/tests/conftest.py` — shared fixtures (SimpleNamespace duck-typed game/move objects, in-memory session stub)
- [ ] `services/analyzer/tests/unit/test_elo.py` — stubs for Elo expected-score + update formula (ANLYT-01)
- [ ] `services/analyzer/tests/unit/test_eco_classifier.py` — stubs for ECO tsv load + classify_pgn (ANLYT-03)
- [ ] `services/analyzer/tests/integration/test_processor.py` — stubs for end-to-end process_game against a real engine_ratings row + games row
- [ ] `services/matchmaker/tests/unit/test_analyzer_client.py` — stubs for fire-and-forget push + failure-is-logged-not-raised (ANLYT-01 wiring)

*ANLYT-02 and ANLYT-04 are satisfied by Phase 3's existing `moves.eval_cp` column and `games.termination='threefold_repetition'` queries (see RESEARCH.md §Validation Architecture and CONTEXT.md D-11/D-12). No new tests in Phase 4 — Wave 0 adds a regression assertion that those columns remain populated.*

- [ ] `services/matchmaker/tests/integration/test_phase4_regressions.py` — assert `eval_cp` is populated in moves after a game; assert `termination='threefold_repetition'` on an adjudicated repetition game (ANLYT-02, ANLYT-04)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| ECO coverage against a diverse corpus of real games | ANLYT-03 | Requires varied PGN corpus to expose classifier gaps beyond unit fixtures | Run arena for ~30 games with rotating openings, query `SELECT opening_eco, COUNT(*) FROM games GROUP BY opening_eco`. Expect ≤20% NULL and classifications that match known openings. |
| Elo visible divergence after ~30 games | ANLYT-01 success criterion | Observable only under live arena with real engines playing | Start arena, let it run 30+ games, query `SELECT name, rating, games_played FROM engine_ratings`. Expect spread of ≥50 points between strongest and weakest engine. |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 20s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
