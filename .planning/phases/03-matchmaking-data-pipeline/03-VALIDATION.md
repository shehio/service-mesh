---
phase: 3
slug: matchmaking-data-pipeline
status: draft
nyquist_compliant: false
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
| **Config file** | `services/matchmaker/pyproject.toml` or "none — Wave 0 installs" |
| **Quick run command** | `pytest services/matchmaker/tests/ -x -q` |
| **Full suite command** | `pytest services/matchmaker/tests/ services/game-recorder/tests/ -v` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest services/matchmaker/tests/ -x -q`
- **After every plan wave:** Run `pytest services/matchmaker/tests/ services/game-recorder/tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 03-01-01 | 01 | 1 | MATCH-01 | unit | `pytest services/matchmaker/tests/test_pairing.py -x` | ❌ W0 | ⬜ pending |
| 03-01-02 | 01 | 1 | MATCH-02 | unit | `pytest services/matchmaker/tests/test_rotation.py -x` | ❌ W0 | ⬜ pending |
| 03-01-03 | 01 | 1 | MATCH-03 | unit | `pytest services/matchmaker/tests/test_opening_book.py -x` | ❌ W0 | ⬜ pending |
| 03-01-04 | 01 | 1 | MATCH-04 | unit | `pytest services/matchmaker/tests/test_adjudication.py -x` | ❌ W0 | ⬜ pending |
| 03-02-01 | 02 | 1 | DATA-01 | unit | `pytest services/game-recorder/tests/test_models.py -x` | ❌ W0 | ⬜ pending |
| 03-02-02 | 02 | 1 | DATA-02 | unit | `pytest services/game-recorder/tests/test_pgn.py -x` | ❌ W0 | ⬜ pending |
| 03-02-03 | 02 | 1 | DATA-03 | unit | `pytest services/game-recorder/tests/test_eval_storage.py -x` | ❌ W0 | ⬜ pending |
| 03-03-01 | 03 | 2 | DATA-04 | integration | `pytest services/game-recorder/tests/test_es_sync.py -x` | ❌ W0 | ⬜ pending |
| 03-03-02 | 03 | 2 | DATA-05 | integration | `pytest services/matchmaker/tests/test_syzygy.py -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `services/matchmaker/tests/conftest.py` — shared fixtures (mock engine pool, test DB)
- [ ] `services/game-recorder/tests/conftest.py` — shared fixtures (async DB session, ES client)
- [ ] `pytest`, `pytest-asyncio`, `httpx` — install in each service's dev dependencies

*If none: "Existing infrastructure covers all phase requirements."*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Continuous matchmaking loop runs without stalling | MATCH-01 | Requires live K8s deployment with engine pods | Deploy to k3d, observe logs for 5+ consecutive games without intervention |
| ES queryable within reasonable delay | DATA-04 | Timing-sensitive cross-service integration | Insert game via recorder, poll ES until document appears, verify < 30s |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
