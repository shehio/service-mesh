---
phase: 05-api-dashboard
plan: 03
subsystem: ui
tags: [vite, react, typescript, tailwind, vitest, tanstack-query, react-router, react-chessboard]

# Dependency graph
requires:
  - phase: 04-analytics-ratings
    provides: engine_ratings schema (mirrored as StandingsRow in types/api.ts)
provides:
  - Vite 6 + React 19.2 + TypeScript 5 dashboard scaffold that builds and tests green
  - Tailwind 4 via @tailwindcss/vite plugin only (no tailwind.config.js, Pitfall 6)
  - react-chessboard 5.10.0 isolated inside ChessBoardViewer.tsx behind single `options` prop (Pitfall 1)
  - Router shell with 5 placeholder routes (/live default, /games, /games/:id, /standings, /cross-table)
  - TanStack Query v5 hook layer (useGames, useGame, useStandings, useCrossTable, useLiveGames)
  - useLiveGames polls at 1500ms with refetchIntervalInBackground:false (Pitfall 5 guard)
  - fetch wrapper (apiGet) with /api/v1 single-origin base URL (D-03a)
  - TypeScript types mirroring api Pydantic schemas verbatim (GameSummary, GameDetail, PaginatedGames, StandingsRow, CrossTableRow, OpeningStatsRow, LiveGame, MoveOut)
  - Vitest 3 + @testing-library/react + jsdom infrastructure with 9 green component tests
  - Pagination component ready for GamesListPage wiring in 05-04
affects: [05-04-dashboard-pages, 05-05-deployment-verification]

# Tech tracking
tech-stack:
  added:
    - "vite@6.4.1"
    - "react@19.2.0 + react-dom@19.2.0"
    - "typescript@5.9.x"
    - "tailwindcss@4.2.x + @tailwindcss/vite@4.2.x"
    - "react-router-dom@7.x"
    - "@tanstack/react-query@5.96.x"
    - "react-chessboard@5.10.0 (exact pin)"
    - "recharts@3.8.x"
    - "vitest@3.2.4 + @testing-library/react@16 + jsdom@25"
    - "@testing-library/jest-dom@6 + @testing-library/user-event@14"
  patterns:
    - "Pitfall 1 isolation: react-chessboard v5 imported ONLY inside components/ChessBoardViewer.tsx behind an `options` prop"
    - "Pitfall 6 config: Tailwind 4 via @tailwindcss/vite plugin + `@import \"tailwindcss\"` in styles/index.css — NO tailwind.config.js, NO postcss.config.js"
    - "Pitfall 5 guard: useLiveGames sets refetchIntervalInBackground:false so the 1500ms poll auto-pauses on hidden tab"
    - "Single-origin API (D-03a): all hooks call `/api/v1/*` via apiGet wrapper — Istio HTTPRoute fans out at the edge"
    - "Router shell before pages: 05-03 mounts placeholder pages so 05-04 can swap in real components without touching router wiring"
    - "Types-before-hooks: src/types/api.ts mirrors services/api/src/schemas/*.py 1:1 so api + dashboard stay in lock-step contract-wise"

key-files:
  created:
    - "services/dashboard/package.json (Vite 6 + React 19 + TS 5 + Tailwind 4 + Vitest, react-chessboard@5.10.0 exact)"
    - "services/dashboard/vite.config.ts (react + tailwindcss plugins, vitest jsdom config, /api dev proxy)"
    - "services/dashboard/tsconfig.json + tsconfig.node.json (strict, vitest/globals + jest-dom types)"
    - "services/dashboard/index.html"
    - "services/dashboard/src/main.tsx (QueryClientProvider + RouterProvider)"
    - "services/dashboard/src/App.tsx (TopNav + Outlet layout)"
    - "services/dashboard/src/router.tsx (createBrowserRouter with 5 routes, /live default via Navigate)"
    - "services/dashboard/src/styles/index.css (@import \"tailwindcss\")"
    - "services/dashboard/src/types/api.ts (Pydantic schema mirrors)"
    - "services/dashboard/src/api/client.ts (apiGet + ApiError)"
    - "services/dashboard/src/api/games.ts (useGames, useGame, gamePgnUrl, bulkPgnExportUrl)"
    - "services/dashboard/src/api/standings.ts (useStandings)"
    - "services/dashboard/src/api/crossTable.ts (useCrossTable)"
    - "services/dashboard/src/api/liveGames.ts (useLiveGames 1500ms poll, Pitfall 5 guard)"
    - "services/dashboard/src/components/ChessBoardViewer.tsx (Pitfall 1 isolation point)"
    - "services/dashboard/src/components/EvalBar.tsx (clamps ±800, gray for null)"
    - "services/dashboard/src/components/TopNav.tsx (4 NavLinks, aria-current=page)"
    - "services/dashboard/src/components/Pagination.tsx (offset/limit controls for 05-04)"
    - "services/dashboard/src/pages/PlaceholderPage.tsx"
    - "services/dashboard/tests/setup.ts (jest-dom matchers)"
    - "services/dashboard/tests/components/ChessBoardViewer.test.tsx (2 tests)"
    - "services/dashboard/tests/components/EvalBar.test.tsx (4 tests)"
    - "services/dashboard/tests/components/TopNav.test.tsx (3 tests)"
  modified:
    - ".gitignore (added *.tsbuildinfo + services/dashboard/vite.config.js + services/dashboard/vite.config.d.ts)"

key-decisions:
  - "Pinned vitest@^3.0.0 instead of 4.x because vitest 4 peer-requires vite 7; vite 6 is what CLAUDE.md locks for this phase."
  - "react-chessboard@5.10.0 pinned EXACTLY (no caret) per CLAUDE.md — Pitfall 1 hinges on v5 `options` prop API, a caret would let a breaking v5.x.y land silently."
  - "Tailwind 4 configured via @tailwindcss/vite plugin only; no tailwind.config.js and no postcss.config.js. v4 reads config from CSS via @theme — Pitfall 6 is avoided structurally, not by convention."
  - "Router mounts 5 placeholder routes in 05-03 so 05-04 can focus on page components; /live is the default via a <Navigate replace> index child, matching D-07."
  - "useLiveGames uses refetchIntervalInBackground:false — polling auto-pauses when the tab is hidden, closing Pitfall 5 (battery/network drain on background tabs)."
  - "apiGet hardcodes /api/v1 and all hooks route through it — single origin per D-03a, so dashboard + api share origin via Istio HTTPRoute and avoid CORS entirely."
  - "TS types in src/types/api.ts mirror services/api/src/schemas/*.py verbatim (not generated from OpenAPI) — simpler, zero build-time coupling, drift detected by 05-04 integration tests."

patterns-established:
  - "Pitfall isolation: wherever CLAUDE.md flags a library pitfall (Pitfall 1: react-chessboard, Pitfall 6: Tailwind config), the fix is structural isolation — one file owns the API surface so the pitfall cannot leak."
  - "Config-as-code over config files: Tailwind 4 theme lives in @theme blocks in CSS; vitest config lives inside vite.config.ts; no separate .config.js files to sync."
  - "Placeholder routes before pages: scaffolding plans mount the full route graph against placeholder components so page plans can iterate without touching routing."
  - "TDD component pattern: RED commit with failing imports → GREEN commit with minimal component → no refactor commit if tests pass unchanged (commits 7c92902 and 337564c are the reference)."

requirements-completed: [DASH-01, DASH-02, DASH-04]

# Metrics
duration: ~80 min (wall clock across 2 agent sessions — original agent hit usage limit mid-Task 3, second agent resumed and closed out)
completed: 2026-04-05
---

# Phase 5 Plan 3: Dashboard Scaffold Summary

**Vite 6 + React 19.2 + TS 5 + Tailwind 4 dashboard scaffold with TanStack Query v5 hook layer, react-chessboard 5.10.0 isolated behind an `options`-prop wrapper, 5-route placeholder shell, and 9 green Vitest component tests.**

## Performance

- **Duration:** ~80 min wall clock (split across two agent sessions — original agent exhausted usage mid-Task 3, continuation agent closed it out)
- **Started:** 2026-04-05T14:50:13Z (first Task 1 commit)
- **Completed:** 2026-04-05T16:08:23Z (Task 3 commit, merged into `f626bbf`)
- **Tasks:** 3 of 3
- **Files created:** 24 (23 under `services/dashboard/`, plus `.gitignore` append)
- **Files modified:** 1 (`.gitignore`)

## Accomplishments

- Scaffolded `services/dashboard/` with locked versions: Vite 6.4.1, React 19.2, TypeScript 5.9, Tailwind 4.2 (via @tailwindcss/vite plugin only), TanStack Query 5.96, react-router-dom 7, react-chessboard 5.10.0 (exact pin), Recharts 3.8, Vitest 3.2.4 + @testing-library/react 16 + jsdom 25.
- Closed the three high-risk dimensions from RESEARCH.md up front:
  - **Pitfall 1 (react-chessboard v5)**: the library is imported in exactly one file (`components/ChessBoardViewer.tsx`), wrapped behind a single `options` prop, and runtime-verified by 2 rendering tests.
  - **Pitfall 6 (Tailwind 4 config)**: no `tailwind.config.js`, no `postcss.config.js`; plugin is wired in `vite.config.ts`, `@import "tailwindcss"` in `styles/index.css`, build produces a 7 KB gzipped CSS bundle.
  - **Pitfall 5 (background polling)**: `useLiveGames` sets `refetchIntervalInBackground: false` so the 1500 ms poll pauses when the tab is hidden.
- Delivered a full TanStack Query v5 hook layer (`useGames`, `useGame`, `useStandings`, `useCrossTable`, `useLiveGames`) plus `gamePgnUrl` / `bulkPgnExportUrl` helpers — 05-04 can wire pages without writing any data-fetch plumbing.
- Router shell mounts all 5 routes against `PlaceholderPage` so the navigation graph is live now and 05-04 only swaps in real page components.
- TypeScript types in `src/types/api.ts` mirror `services/api/src/schemas/games.py` and `ratings.py` verbatim — `GameSummary`, `GameDetail`, `PaginatedGames`, `MoveOut`, `StandingsRow`, `CrossTableRow`, `OpeningStatsRow`, plus the `LiveGame` contract from the plan `<interfaces>` block.
- Vitest + Testing Library infrastructure shipped with 9 green component tests (2 ChessBoardViewer rendering, 4 EvalBar clamp/null, 3 TopNav link+aria-current) and jest-dom matchers auto-loaded via `tests/setup.ts`.
- `npm run build` exits 0 (91 modules, 506 ms, `dist/index.html` + 315 KB JS + 7 KB CSS); `npm run test -- --run` exits 0 with 9/9 passing in ~700 ms.

## Task Commits

1. **Task 1: Vite 6 + React 19 + TS 5 + Tailwind 4 + Vitest scaffold** — `3b7565c` (feat)
2. **Task 2 RED: failing component tests** — `7c92902` (test)
3. **Task 2 GREEN: ChessBoardViewer / EvalBar / TopNav implementation** — `337564c` (feat)
4. **Task 3: Router shell + API client layer + types + placeholder pages** — `f626bbf` (see Deviations)

**Plan metadata commit:** pending at end of this SUMMARY (docs commit for SUMMARY + STATE + ROADMAP + REQUIREMENTS).

## Files Created/Modified

### Created
- `services/dashboard/package.json` — Vite 6 + React 19 + TS 5 + Tailwind 4 + Vitest 3; `react-chessboard: "5.10.0"` (exact)
- `services/dashboard/vite.config.ts` — plugins: `react()`, `tailwindcss()`; vitest jsdom config inline; dev proxy `/api → localhost:8080`
- `services/dashboard/tsconfig.json` + `tsconfig.node.json` — strict, `vitest/globals` + `@testing-library/jest-dom` types
- `services/dashboard/index.html`
- `services/dashboard/src/main.tsx` — `QueryClientProvider` + `RouterProvider` composition
- `services/dashboard/src/App.tsx` — layout shell with `<TopNav />` + `<Outlet />`
- `services/dashboard/src/router.tsx` — `createBrowserRouter` with 5 child routes, `/live` default via `<Navigate replace>` index route, catch-all `*`
- `services/dashboard/src/styles/index.css` — `@import "tailwindcss"` (Tailwind 4 entry)
- `services/dashboard/src/types/api.ts` — mirrors `services/api/src/schemas/*.py` (8 types)
- `services/dashboard/src/api/client.ts` — `apiGet<T>` + `ApiError`, `/api/v1` base URL
- `services/dashboard/src/api/games.ts` — `useGames`, `useGame`, `gamePgnUrl`, `bulkPgnExportUrl`
- `services/dashboard/src/api/standings.ts` — `useStandings` with 30s staleTime
- `services/dashboard/src/api/crossTable.ts` — `useCrossTable` with 30s staleTime
- `services/dashboard/src/api/liveGames.ts` — `useLiveGames` with 1500 ms poll + `refetchIntervalInBackground:false` + `placeholderData:(prev)=>prev`
- `services/dashboard/src/components/ChessBoardViewer.tsx` — **Pitfall 1 isolation point**, single `options` prop
- `services/dashboard/src/components/EvalBar.tsx` — clamps `eval_cp` to ±800, gray for null
- `services/dashboard/src/components/TopNav.tsx` — 4 `NavLink`s (/live, /games, /standings, /cross-table)
- `services/dashboard/src/components/Pagination.tsx` — offset/limit controls reserved for 05-04 `GamesListPage`
- `services/dashboard/src/pages/PlaceholderPage.tsx` — temporary landing component for every route
- `services/dashboard/tests/setup.ts` — `@testing-library/jest-dom` matchers
- `services/dashboard/tests/components/ChessBoardViewer.test.tsx` — 2 tests
- `services/dashboard/tests/components/EvalBar.test.tsx` — 4 tests
- `services/dashboard/tests/components/TopNav.test.tsx` — 3 tests

### Modified
- `.gitignore` — added `*.tsbuildinfo`, `services/dashboard/vite.config.js`, `services/dashboard/vite.config.d.ts` (all generated by `tsc -b`)

## Decisions Made

- **Vitest 3.x not 4.x**: Vitest 4 peer-requires Vite 7; Vite 6 is what CLAUDE.md locks for Phase 5. Downgraded to Vitest 3.2.4 before first install to avoid peer warnings.
- **react-chessboard exact pin**: Pitfall 1 depends on the v5 `options` prop API. A caret would let a breaking 5.x.y land silently on any `npm install`. Exact pin is the lock.
- **Tailwind 4 via plugin only**: no `tailwind.config.js`, no `postcss.config.js`. Theme lives in CSS `@theme` blocks (none needed yet). This closes Pitfall 6 structurally, not by convention — the files don't exist, so they can't drift.
- **Placeholder routes before pages**: router mounts all 5 routes in 05-03 so 05-04 can focus purely on page components. `<Navigate to="/live" replace>` on the index route enforces D-07 (live as default landing).
- **refetchIntervalInBackground: false on useLiveGames**: the 1500 ms live poll pauses when the tab is hidden. Closes Pitfall 5 (battery/network drain on background tabs) without additional visibility logic.
- **Types mirrored, not generated**: `src/types/api.ts` is a hand-written 1:1 mirror of `services/api/src/schemas/*.py`, not an OpenAPI-generated client. Simpler, zero build-time coupling; any drift will surface during 05-04 integration tests.
- **apiGet hardcodes `/api/v1`**: single origin per D-03a. Dashboard and api share origin via Istio HTTPRoute, so CORS is avoided entirely.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added `.gitignore` entries for `tsc -b` build artifacts**
- **Found during:** Task 3 (Router shell + API client layer)
- **Issue:** `tsc -b && vite build` from the Task 1 `build` script emits `tsconfig.tsbuildinfo`, `tsconfig.node.tsbuildinfo`, `vite.config.js`, and `vite.config.d.ts` into the dashboard root. These are generated incremental build outputs that must not be committed. The scaffold plan didn't anticipate them because `tsc -b` was only listed in the `build` script, not exercised during Task 1 verification.
- **Fix:** Deleted the four build artifacts and appended three patterns to `.gitignore`: `*.tsbuildinfo` (root-wide for any future TS workspaces), `services/dashboard/vite.config.js`, `services/dashboard/vite.config.d.ts` (the compiled siblings of the TS config file).
- **Files modified:** `.gitignore`
- **Verification:** After `npm run build` the repo was clean — no untracked files under `services/dashboard/` other than the intended new sources.
- **Committed in:** `f626bbf` (see deviation 2 for commit-message attribution issue)

**2. [Rule 1 - Bug] Task 3 files committed under parallel 05-01 agent's commit message due to index race**
- **Found during:** Task 3 final commit step
- **Issue:** The parallel Wave-1 agent working on `05-01` ran `git commit` (with a staging pattern that swept the entire index, not per-file) at 17:08:23 while this executor's Task 3 files were already staged in the index waiting for a per-file `git commit`. The 05-01 agent's commit `f626bbf` therefore captured both its own 05-01 test files AND all of this plan's Task 3 dashboard files + the `.gitignore` changes. The commit's subject line (`test(05-01): add failing tests for PG-backed routers`) only describes 05-01's work, not the 05-03 portion that was folded in.
- **Fix:** Documented the contents here rather than amending/rewriting. Amending `f626bbf` would rewrite a commit owned by the still-running 05-01 agent and violate the "no destructive git" rule. All Task 3 files are present in the tree at the correct content (verified via `git show f626bbf -- services/dashboard/...`), the build is green, and all 9 tests pass.
- **Files modified:** Task 3 files landed in tree — see "Files Created" list above. Commit `f626bbf` contains all 10 new `services/dashboard/src/**` files plus `.gitignore` in addition to its own 7 `services/api/tests/**` files.
- **Verification:**
  - `git show f626bbf --stat` confirms all 17 files
  - `git show f626bbf -- services/dashboard/src/router.tsx` matches the plan source verbatim
  - `cd services/dashboard && npm run build` exits 0
  - `cd services/dashboard && npm run test -- --run` exits 9/9 passing
- **Committed in:** `f626bbf` (mixed 05-01 + 05-03 commit — see note below)

> **Process note for future multi-agent waves:** When two executors stage files in the same working tree concurrently, whichever agent calls `git commit` first sweeps the entire index. The individual-file `git add` discipline is necessary but not sufficient — the commit itself is the race window. Options for future waves: (a) give each parallel agent its own git worktree, (b) serialize the commit step through a file lock, or (c) have executors call `git commit -- <paths>` instead of `git commit` so the commit is scoped to explicit paths even if other files are staged. Option (c) is the cheapest retrofit.

---

**Total deviations:** 2 auto-fixed (1 blocking infrastructure gap, 1 bug from parallel-agent index race)
**Impact on plan:** Both deviations are infrastructure/process issues, not scope changes. All plan acceptance criteria are met; the deliverables are byte-for-byte what the plan specified. The only user-visible impact is that Task 3's commit message is attributed to `05-01` in git history — code content and tree state are unaffected.

## Issues Encountered

- **Original agent hit usage limit mid-Task 3.** Tasks 1 and 2 had been committed cleanly (`3b7565c`, `7c92902`, `337564c`) and Task 3 files were created on disk but not yet committed. A second executor agent (this one) picked up with a structured continuation prompt listing the already-committed work and the in-progress files. All in-progress files were inspected file-by-file against the plan and matched the plan specifications exactly — no rework needed, only verification, build artifact cleanup, and commit.
- **Parallel agent commit race** (see Deviation 2). Resolved by documentation rather than history rewrite since a live agent owns the other half of the mixed commit.

## User Setup Required

None — all infrastructure is code-only and runs inside `services/dashboard/` via `npm install`.

## Next Phase Readiness

- **Ready for 05-04 (dashboard-pages):** The full TanStack Query hook layer, router shell, types, Pagination, and ChessBoardViewer are in place. 05-04 can focus purely on page components (LivePage, GamesListPage, GameDetailPage, StandingsPage, CrossTablePage) by swapping `PlaceholderPage` entries in `router.tsx`.
- **Ready for 05-01 contract joins:** `src/types/api.ts` mirrors `services/api/src/schemas/*.py`. Once 05-01 ships `/api/v1/games`, `/standings`, `/cross-table`, and `/live-games` endpoints the dashboard hooks should work against them without any dashboard-side changes.
- **Blockers for 05-04:** None.
- **Known follow-ups:**
  - Add a lightweight CI check (or a pre-commit hook for the dashboard package) that runs `npm run build && npm run test -- --run` so Pitfall 1 / Pitfall 6 regressions surface immediately.
  - Consider moving to `git worktree`-per-agent or scoped `git commit -- <paths>` for future parallel waves to prevent index races like Deviation 2.

---
*Phase: 05-api-dashboard*
*Completed: 2026-04-05*

## Self-Check: PASSED

All 10 Task 3 source files verified present on disk at expected paths. All 4 task commits (`3b7565c`, `7c92902`, `337564c`, `f626bbf`) present in `git log --all`. Build and test suite both green against committed tree.
