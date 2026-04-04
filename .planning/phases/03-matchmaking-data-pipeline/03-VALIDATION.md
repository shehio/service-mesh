---
phase: 3
slug: matchmaking-data-pipeline
status: draft
nyquist_compliant: true
wave_0_complete: false
created: 2026-04-04
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.x |
| **Config file** | `services/matchmaker/pyproject.toml` (`[tool.pytest.ini_options]` section) |
| **Quick run command** | `pytest services/matchmaker/tests/ -x -q` |
| **Full suite command** | `pytest services/matchmaker/tests/ -v` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest services/matchmaker/tests/ -x -q`
- **After every plan wave:** Run `pytest services/matchmaker/tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | Test File | Status |
|---------|------|------|-------------|-----------|-------------------|-----------|--------|
| 03-01-01 | 01 | 1 | MATCH-01, MATCH-04 | import | `cd services/matchmaker && python -c "import sys; sys.path.insert(0,'.'); from src.config import Settings; from src.game.models import GameState; from src.game.adjudication import AdjudicationEngine; print('OK')"` | (import check) | pending |
| 03-01-02 | 01 | 1 | MATCH-01 | unit | `pytest services/matchmaker/tests/test_engine_pool.py -x` | `services/matchmaker/tests/test_engine_pool.py` | pending |
| 03-01-02 | 01 | 1 | MATCH-02, MATCH-03 | unit | `pytest services/matchmaker/tests/test_scheduler.py -x` | `services/matchmaker/tests/test_scheduler.py` | pending |
| 03-01-02 | 01 | 1 | MATCH-04 | unit | `pytest services/matchmaker/tests/test_opening_book.py -x` | `services/matchmaker/tests/test_opening_book.py` | pending |
| 03-02-01 | 02 | 1 | DATA-01, DATA-02 | import | `cd services/matchmaker && python -c "import sys; sys.path.insert(0,'.'); from src.db.models import Base, GameModel, MoveModel; from src.db.engine import create_db_engine; print('OK')"` | (import check) | pending |
| 03-02-02 | 02 | 1 | DATA-01, DATA-02 | unit | `pytest services/matchmaker/tests/test_persistence.py -x` | `services/matchmaker/tests/test_persistence.py` | pending |
| 03-02-02 | 02 | 1 | DATA-03, DATA-04 | unit | `pytest services/matchmaker/tests/test_es_sync.py -x` | `services/matchmaker/tests/test_es_sync.py` | pending |
| 03-03-01 | 03 | 2 | MATCH-01 | import | `cd services/matchmaker && python -c "import sys; sys.path.insert(0,'.'); from src.main import app; print('OK')"` | (import check) | pending |
| 03-03-02 | 03 | 2 | DATA-05 | file | `test -f deploy/helm/matchmaker/Chart.yaml && grep -q SyzygyPath deploy/helm/stockfish/values.yaml && grep -q matchmaker skaffold.yaml && echo OK` | (file + grep check) | pending |
| 03-04-01 | 04 | 3 | MATCH-01, DATA-01 | integration | `kubectl get pods -n chess-services -l app.kubernetes.io/name=matchmaker -o jsonpath='{.items[0].status.phase}' \| grep Running` | (K8s deployment check) | pending |
| 03-04-02 | 04 | 3 | DATA-01, DATA-03 | integration | `kubectl exec -n chess-infra chess-db-1 -- psql -U app -c "SELECT count(*) FROM games;"` | (live DB check) | pending |

*Status: pending / green / red / flaky*

---

## Wave 0 Requirements

- [ ] `services/matchmaker/tests/conftest.py` — shared fixtures (mock engine pool entries, engine names)
- [ ] `pytest`, `pytest-asyncio`, `httpx` — install in matchmaker service dev dependencies
- [ ] `services/matchmaker/pyproject.toml` — `[tool.pytest.ini_options]` with `asyncio_mode = "auto"`

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Continuous matchmaking loop runs without stalling | MATCH-01 | Requires live K8s deployment with engine pods | Deploy to k3d, observe logs for 5+ consecutive games without intervention |
| ES queryable within reasonable delay | DATA-04 | Timing-sensitive cross-service integration | After games complete, verify ES chess-games index has documents within 30s |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 30s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
