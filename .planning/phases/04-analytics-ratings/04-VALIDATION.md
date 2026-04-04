---
phase: 4
slug: analytics-ratings
status: draft
nyquist_compliant: true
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
| 04-01-T1 | 01 | 0 | ANLYT-01/03 (prereq) | scaffold | `test -f services/analyzer/pyproject.toml && test -f services/analyzer/Dockerfile && test -f services/analyzer/src/eco/data/__init__.py && grep -q '"ruff"' services/analyzer/pyproject.toml && grep -q '"mypy"' services/analyzer/pyproject.toml && grep -q 'asyncio_mode = "auto"' services/analyzer/pyproject.toml && ! grep -q 'tool.uv.sources' services/analyzer/pyproject.toml && ! grep -q 'COPY \.\./matchmaker' services/analyzer/Dockerfile && ! grep -q 'sed -i' services/analyzer/Dockerfile` | ❌ W0 create | ⬜ pending |
| 04-01-T2 | 01 | 0 | ANLYT-01/03 (schema + duplicated ORM) | schema | `grep -q 'class EngineRatingModel(Base)' services/matchmaker/src/db/models.py && grep -q 'processed_at: Mapped\[datetime \| None\]' services/matchmaker/src/db/models.py && grep -q 'class EngineRatingModel(Base)' services/analyzer/src/db/models.py && grep -q 'DUPLICATED from services/matchmaker' services/analyzer/src/db/models.py` | ❌ W0 create | ⬜ pending |
| 04-01-T3 | 01 | 0 | ANLYT-01/03 (migration+stubs+pytest-asyncio) | schema+stub | `grep -q 'asyncio_mode = "auto"' services/matchmaker/pyproject.toml && grep -q 'pytest-asyncio' services/matchmaker/pyproject.toml && test -f services/matchmaker/alembic/versions/0004_engine_ratings_and_processed_at.py && test -f services/analyzer/tests/unit/test_elo.py && test -f services/analyzer/tests/unit/test_eco_classifier.py && test -f services/analyzer/tests/integration/test_processor.py && test -f services/matchmaker/tests/unit/test_analyzer_client.py && test -f services/matchmaker/tests/integration/test_phase4_regressions.py` | ❌ W0 create | ⬜ pending |
| 04-02-T1 | 02 | 1 | ANLYT-01 | unit (TDD) | `cd services/analyzer && uv run pytest tests/unit/test_elo.py -x -q` | Produced by this task | ⬜ pending |
| 04-03-T1 | 03 | 1 | ANLYT-03 | data bundle | `test -f services/analyzer/src/eco/data/c.tsv && [ \"$(wc -l < services/analyzer/src/eco/data/c.tsv)\" -gt 100 ]` | Fetched | ⬜ pending |
| 04-03-T2 | 03 | 1 | ANLYT-03 | unit (TDD) | `cd services/analyzer && uv run pytest tests/unit/test_eco_classifier.py -x -q` | Produced by this task | ⬜ pending |
| 04-04-T1 | 04 | 2 | ANLYT-01 + ANLYT-03 | integration (TDD) | `cd services/analyzer && uv run pytest tests/integration/test_processor.py -x -q` | Produced by this task | ⬜ pending |
| 04-04-T2 | 04 | 2 | ANLYT-01 wiring + ANLYT-02/04 regression | integration (TDD) | `cd services/matchmaker && uv run pytest tests/ -x -q` | Produced by this task | ⬜ pending |
| 04-04-T3 | 04 | 2 | ANLYT-01/03 (deploy + clean Dockerfile) | helm lint | `cd deploy/helm/analyzer && helm dependency update >/dev/null 2>&1; helm lint . && grep -q 'registry.localhost:5050/analyzer' skaffold.yaml && grep -q 'context: services/analyzer' skaffold.yaml && grep -q 'ANALYZER_URL' deploy/helm/matchmaker/values.yaml && ! grep -q 'COPY \.\./matchmaker' services/analyzer/Dockerfile && ! grep -q 'sed -i' services/analyzer/Dockerfile` | Produced by this task | ⬜ pending |

*Per-task map finalized by planner on 2026-04-04. Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `services/analyzer/pyproject.toml` — standalone project scaffold + dev deps (pytest, pytest-asyncio, ruff, mypy) with `asyncio_mode = "auto"`
- [ ] `services/analyzer/src/db/models.py` — duplicated Base/GameModel/MoveModel/EngineRatingModel from matchmaker (revision 1, Blocker 1 fix)
- [ ] `services/matchmaker/pyproject.toml` — verified to contain `asyncio_mode = "auto"` and `pytest-asyncio` (Blocker 2 fix)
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
