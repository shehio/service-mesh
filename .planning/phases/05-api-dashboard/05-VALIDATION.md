---
phase: 5
slug: api-dashboard
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-05
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework (api)** | pytest 9.x + pytest-asyncio 0.26.x (`asyncio_mode = "auto"`) |
| **Framework (dashboard)** | Vitest 2.x/3.x + @testing-library/react 16.x + jsdom |
| **Config file (api)** | `services/api/pyproject.toml` `[tool.pytest.ini_options]` |
| **Config file (dashboard)** | `services/dashboard/vite.config.ts` `test:` block |
| **Quick run (api)** | `cd services/api && uv run pytest tests/unit -x -q` |
| **Full suite (api)** | `cd services/api && uv run pytest -q` |
| **Quick run (dashboard)** | `cd services/dashboard && npm run test -- --run` |
| **Full suite (dashboard)** | `cd services/dashboard && npm run test -- --run` |
| **Smoke (cluster)** | `make smoke-phase5` — curls Istio Gateway `/api/v1/health` + `/` |
| **Estimated runtime** | ~30s api unit, ~60s api integration, ~20s vitest, ~10s smoke |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest services/{touched}/tests/unit -x -q` (sub-5s)
- **After every plan wave (api):** Run `cd services/api && uv run pytest -q`
- **After every plan wave (dashboard):** Run `cd services/dashboard && npm run test -- --run`
- **Before `/gsd:verify-work`:** Full python suite across matchmaker/analyzer/api + full vitest + `make smoke-phase5` against deployed k3d cluster
- **Max feedback latency:** 60 seconds

---

## Per-Task Verification Map

| Req ID | Behavior | Test Type | Automated Command | File Exists | Status |
|--------|----------|-----------|-------------------|-------------|--------|
| API-01 | `GET /api/v1/games` paginated list + filters (engine, date, opening, result) | unit + integration | `uv run pytest services/api/tests/unit/test_es_query_builder.py -x` | ❌ W0 | ⬜ pending |
| API-01 | Offset/limit pagination returns correct total + slice | unit | `uv run pytest services/api/tests/unit/test_es_query_builder.py::test_pagination -x` | ❌ W0 | ⬜ pending |
| API-02 | `GET /api/v1/games/{id}` returns game + moves + evals | integration | `uv run pytest services/api/tests/integration/test_games_detail.py -x` | ❌ W0 | ⬜ pending |
| API-02 | Returns 404 for unknown UUID | integration | same file | ❌ W0 | ⬜ pending |
| API-03 | `GET /api/v1/standings` engines ordered by rating desc with rank | integration | `uv run pytest services/api/tests/integration/test_standings.py -x` | ❌ W0 | ⬜ pending |
| API-04 | `GET /api/v1/cross-table` returns W/D/L per (white, black) pair | unit (SQL agg) | `uv run pytest services/api/tests/unit/test_cross_table_query.py -x` | ❌ W0 | ⬜ pending |
| API-04 | `GET /api/v1/openings` W/D/L per ECO per engine (if shipped) | unit | `uv run pytest services/api/tests/unit/test_openings_query.py -x` | ❌ W0 | ⬜ pending |
| API-05 | `GET /api/v1/games/{id}/pgn` returns PGN + Content-Disposition | integration | `uv run pytest services/api/tests/integration/test_pgn.py::test_single -x` | ❌ W0 | ⬜ pending |
| API-05 | `GET /api/v1/games/export.pgn` streams concatenated PGNs (filtered) | integration | `uv run pytest services/api/tests/integration/test_pgn.py::test_bulk -x` | ❌ W0 | ⬜ pending |
| API-05 | Bulk export hard-capped at 10k games | unit | same file | ❌ W0 | ⬜ pending |
| DASH-01 | `/live` renders tile per game, board FEN + eval bar correct | component | `cd services/dashboard && npm run test -- LivePage` | ❌ W0 | ⬜ pending |
| DASH-01 | `useLiveGames` hook polls at 1500ms | hook | `cd services/dashboard && npm run test -- useLiveGames` | ❌ W0 | ⬜ pending |
| DASH-02 | Replay controls (first/prev/next/last) move currentPly | component | `cd services/dashboard && npm run test -- ReplayControls` | ❌ W0 | ⬜ pending |
| DASH-02 | ChessBoardViewer renders correct FEN from props | component | `cd services/dashboard && npm run test -- ChessBoardViewer` | ❌ W0 | ⬜ pending |
| DASH-03 | Standings table sorts by rating desc, click re-sorts | component | `cd services/dashboard && npm run test -- StandingsPage` | ❌ W0 | ⬜ pending |
| DASH-04 | `/live` grid renders N tiles for N concurrent games | component | same as DASH-01 | — | ⬜ pending |
| DASH-05 | Cross-table matrix N×N cells with W/D/L per pair | component | `cd services/dashboard && npm run test -- CrossTablePage` | ❌ W0 | ⬜ pending |
| Matchmaker `/live-games` | Returns snapshot of active games (FEN + move_number) | unit | `cd services/matchmaker && uv run pytest tests/unit/test_live_registry.py -x` | ❌ W0 | ⬜ pending |
| Matchmaker `/live-games` | Registry adds on game start, removes on end | unit | same file | ❌ W0 | ⬜ pending |
| Istio HTTPRoute | `/api/*` → api service, `/` → dashboard | smoke | `make smoke-phase5` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `services/api/pyproject.toml` — pytest + pytest-asyncio + ruff + mypy in `[project.optional-dependencies].dev` (clone analyzer)
- [ ] `services/api/tests/__init__.py`
- [ ] `services/api/tests/conftest.py` — async `AsyncClient` fixture with `ASGITransport`; mocked `app.state.session_factory`
- [ ] `services/api/tests/unit/__init__.py`
- [ ] `services/api/tests/integration/__init__.py`
- [ ] `services/dashboard/package.json` — `"test": "vitest"` script + devDeps (vitest, @testing-library/react, @testing-library/jest-dom, jsdom)
- [ ] `services/dashboard/vite.config.ts` — `test` block with `environment: 'jsdom'`
- [ ] `services/dashboard/tests/setup.ts` — jest-dom matchers
- [ ] `services/matchmaker/tests/unit/test_live_registry.py` — stubs for LiveGameRegistry
- [ ] `Makefile` — `smoke-phase5` target curling Istio Gateway
- [ ] `uv sync --extra dev` runnable in `services/api/`
- [ ] `npm install` runnable in `services/dashboard/`

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Open `/live` in browser during active matchmaking; boards tick visibly | Phase 5 E2E | Requires human visual confirmation of responsive live updates | 1) `kubectl apply -f k8s/istio/httproute.yaml` 2) Port-forward or use Gateway IP 3) Open `http://$GATEWAY/live` while matchmaker is running a game 4) Verify at least one tile appears and FEN/move count change within ~3s |
| react-chessboard v5 `options` field names render correctly | DASH-02 | Storybook-documented API — wrapper component needs visual smoke check | Run dashboard locally, navigate to `/games/:id`, verify board renders, orientation toggles, pieces are draggable=false |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags (vitest `--run`, pytest no `--watch`)
- [ ] Feedback latency < 60s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
