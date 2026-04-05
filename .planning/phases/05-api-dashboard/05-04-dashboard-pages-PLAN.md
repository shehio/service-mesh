---
phase: 05-api-dashboard
plan: 04
type: execute
wave: 2
depends_on:
  - 05-03
files_modified:
  - services/dashboard/src/router.tsx
  - services/dashboard/src/pages/LivePage.tsx
  - services/dashboard/src/pages/GamesListPage.tsx
  - services/dashboard/src/pages/GameDetailPage.tsx
  - services/dashboard/src/pages/StandingsPage.tsx
  - services/dashboard/src/pages/CrossTablePage.tsx
  - services/dashboard/src/components/LiveGameTile.tsx
  - services/dashboard/src/components/ReplayControls.tsx
  - services/dashboard/src/components/EvalChart.tsx
  - services/dashboard/tests/components/LiveGameTile.test.tsx
  - services/dashboard/tests/components/ReplayControls.test.tsx
  - services/dashboard/tests/pages/LivePage.test.tsx
  - services/dashboard/tests/pages/StandingsPage.test.tsx
  - services/dashboard/tests/pages/CrossTablePage.test.tsx
  - services/dashboard/tests/pages/GameDetailPage.test.tsx
  - services/dashboard/tests/pages/GamesListPage.test.tsx
autonomous: true
requirements:
  - DASH-01
  - DASH-02
  - DASH-03
  - DASH-04
  - DASH-05

must_haves:
  truths:
    - "LivePage renders one <LiveGameTile /> per active game polled from /api/v1/live-games at 1500ms (DASH-01, DASH-04)"
    - "LiveGameTile displays a mini chessboard (ChessBoardViewer), engine names, move number, and eval bar driven by last_eval_cp"
    - "GamesListPage shows a paginated table with filters (engine, result, ECO, date range) and click-through to /games/:id (API-01 + DASH-02 entry)"
    - "GameDetailPage renders ChessBoardViewer + ReplayControls (first/prev/next/last) + move list + eval chart across moves (DASH-02)"
    - "StandingsPage renders a sortable table (default rank ASC) with columns: rank, name, rating, games, W/D/L (DASH-03)"
    - "CrossTablePage renders an N×N matrix of engines × engines with W-D-L per pair (DASH-05)"
    - "All 5 pages replace their PlaceholderPage usage in router.tsx"
    - "At least 7 Vitest tests exist covering LiveGameTile, ReplayControls, LivePage, StandingsPage, CrossTablePage, GameDetailPage, GamesListPage"
  artifacts:
    - path: "services/dashboard/src/pages/LivePage.tsx"
      provides: "Default landing route. Grid of LiveGameTile, empty state when no active games."
      contains: "useLiveGames"
    - path: "services/dashboard/src/components/LiveGameTile.tsx"
      provides: "Mini board + engine names + move number + EvalBar for a single LiveGame"
      contains: "ChessBoardViewer"
    - path: "services/dashboard/src/pages/GameDetailPage.tsx"
      provides: "Replay view with step-through controls, PGN download link, eval chart"
      contains: "ReplayControls"
    - path: "services/dashboard/src/components/ReplayControls.tsx"
      provides: "First/Prev/Next/Last buttons controlling currentPly state"
      contains: "onPlyChange"
    - path: "services/dashboard/src/components/EvalChart.tsx"
      provides: "Recharts LineChart plotting eval_cp vs move_number"
      contains: "LineChart"
    - path: "services/dashboard/src/pages/StandingsPage.tsx"
      provides: "Sortable standings table"
      contains: "useStandings"
    - path: "services/dashboard/src/pages/CrossTablePage.tsx"
      provides: "N×N matrix rendering CrossTableRow data"
      contains: "useCrossTable"
  key_links:
    - from: "services/dashboard/src/pages/LivePage.tsx"
      to: "services/dashboard/src/api/liveGames.ts"
      via: "useLiveGames hook"
      pattern: "useLiveGames"
    - from: "services/dashboard/src/pages/GameDetailPage.tsx"
      to: "services/dashboard/src/api/games.ts"
      via: "useGame hook"
      pattern: "useGame\\("
    - from: "services/dashboard/src/router.tsx"
      to: "services/dashboard/src/pages/*.tsx"
      via: "route element replacements"
      pattern: "LivePage|GamesListPage|GameDetailPage|StandingsPage|CrossTablePage"
---

<objective>
Implement all five real dashboard pages on top of the 05-03 scaffold, satisfying DASH-01 through DASH-05. This plan runs in Wave 2 parallel to 05-02 (api backend completion). It depends ONLY on 05-03 (scaffold + hooks + ChessBoardViewer + types) — it does NOT require the api service to actually be running or deployed. Mocked TanStack Query responses drive all tests.

Purpose: Deliver the user-facing dashboard. Each of the 5 routes gets a real implementation replacing the Wave 1 placeholder. Keep components small and testable — the scaffold in 05-03 already provides ChessBoardViewer, EvalBar, TopNav, Pagination.

Output:
- 5 page components: LivePage, GamesListPage, GameDetailPage, StandingsPage, CrossTablePage
- 3 supporting components: LiveGameTile, ReplayControls, EvalChart
- Router updated to wire real pages
- 7+ Vitest tests covering every page + new components
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@.planning/phases/05-api-dashboard/05-CONTEXT.md
@.planning/phases/05-api-dashboard/05-RESEARCH.md
@.planning/phases/05-api-dashboard/05-03-dashboard-scaffold-PLAN.md

<interfaces>
<!-- Hook return shapes from 05-03 api/*.ts — the executor should use these directly -->

From services/dashboard/src/api/liveGames.ts:
```typescript
export function useLiveGames(): UseQueryResult<LiveGame[]>
```

From services/dashboard/src/api/games.ts:
```typescript
export function useGames(filters: GamesListFilters): UseQueryResult<PaginatedGames>
export function useGame(id: string | undefined): UseQueryResult<GameDetail>
export function gamePgnUrl(id: string): string
```

From services/dashboard/src/api/standings.ts:
```typescript
export function useStandings(): UseQueryResult<StandingsRow[]>
```

From services/dashboard/src/api/crossTable.ts:
```typescript
export function useCrossTable(): UseQueryResult<CrossTableRow[]>
```

From services/dashboard/src/components (05-03):
- `<ChessBoardViewer fen={string} readOnly={boolean} orientation="white"|"black" />`
- `<EvalBar evalCp={number | null} />`
- `<Pagination offset={} limit={} total={} onOffsetChange={(n) => void} />`

LiveGame type (see services/dashboard/src/types/api.ts):
```typescript
{ game_id, white, black, fen, last_move_uci, last_move_san, move_number, last_eval_cp, started_at }
```

GameDetail.moves array is ordered `move_number, color` by the api service (per 05-01 Task 3). Each MoveOut has `fen_after` — this is what drives replay. No chess.js needed (RESEARCH.md Open Question 2).
</interfaces>
</context>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: LivePage + LiveGameTile (DASH-01, DASH-04)</name>
  <files>
    services/dashboard/src/components/LiveGameTile.tsx,
    services/dashboard/src/pages/LivePage.tsx,
    services/dashboard/tests/components/LiveGameTile.test.tsx,
    services/dashboard/tests/pages/LivePage.test.tsx
  </files>
  <read_first>
    - services/dashboard/src/api/liveGames.ts (useLiveGames hook)
    - services/dashboard/src/types/api.ts (LiveGame interface)
    - services/dashboard/src/components/ChessBoardViewer.tsx
    - services/dashboard/src/components/EvalBar.tsx
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Pattern 9 (Live Games Polling)
    - .planning/phases/05-api-dashboard/05-CONTEXT.md §D-06 #1 (responsive grid of mini-boards)
  </read_first>
  <behavior>
    - Test 1 (LiveGameTile): renders engine names, move number, and ChessBoardViewer given a sample LiveGame
    - Test 2 (LiveGameTile): renders EvalBar with last_eval_cp value
    - Test 3 (LivePage): with mocked useLiveGames returning 2 games, renders 2 LiveGameTile instances
    - Test 4 (LivePage): with mocked useLiveGames returning [], renders an empty-state message ("No active games")
    - Test 5 (LivePage): with mocked useLiveGames isPending=true, renders a loading indicator
  </behavior>
  <action>
    **Step A: Create `services/dashboard/src/components/LiveGameTile.tsx`:**
    ```tsx
    import type { LiveGame } from '../types/api'
    import { ChessBoardViewer } from './ChessBoardViewer'
    import { EvalBar } from './EvalBar'

    export interface LiveGameTileProps {
      game: LiveGame
    }

    export function LiveGameTile({ game }: LiveGameTileProps) {
      return (
        <div className="border rounded-lg p-4 bg-white shadow-sm" data-testid={`live-tile-${game.game_id}`}>
          <div className="flex justify-between items-center mb-2">
            <div className="text-sm font-semibold text-gray-800">
              <span data-testid="live-tile-white">{game.white}</span>
              <span className="mx-2 text-gray-400">vs</span>
              <span data-testid="live-tile-black">{game.black}</span>
            </div>
            <span className="text-xs text-gray-500" data-testid="live-tile-move">
              Move {game.move_number}
            </span>
          </div>
          <div className="aspect-square max-w-[280px]">
            <ChessBoardViewer fen={game.fen} readOnly id={`board-${game.game_id}`} />
          </div>
          <div className="mt-3">
            <EvalBar evalCp={game.last_eval_cp} />
          </div>
          {game.last_move_san && (
            <div className="text-xs text-gray-600 mt-2" data-testid="live-tile-last-move">
              Last: {game.last_move_san}
            </div>
          )}
        </div>
      )
    }
    ```

    **Step B: Create `services/dashboard/src/pages/LivePage.tsx`:**
    ```tsx
    import { useLiveGames } from '../api/liveGames'
    import { LiveGameTile } from '../components/LiveGameTile'

    export function LivePage() {
      const { data: games, isPending, isError } = useLiveGames()

      if (isPending) {
        return (
          <div className="p-6 text-gray-600" data-testid="live-loading">
            Loading live games...
          </div>
        )
      }
      if (isError) {
        return (
          <div className="p-6 text-red-600" data-testid="live-error">
            Failed to load live games.
          </div>
        )
      }

      const list = games ?? []
      if (list.length === 0) {
        return (
          <div className="p-6" data-testid="live-empty">
            <h1 className="text-2xl font-bold mb-2">Live Games</h1>
            <p className="text-gray-600">No active games right now. Matchmaker is between rounds.</p>
          </div>
        )
      }

      return (
        <div className="p-6">
          <h1 className="text-2xl font-bold mb-4">
            Live Games <span className="text-sm font-normal text-gray-500">({list.length} active)</span>
          </h1>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4" data-testid="live-grid">
            {list.map((g) => (
              <LiveGameTile key={g.game_id} game={g} />
            ))}
          </div>
        </div>
      )
    }
    ```

    **Step C: Create `services/dashboard/tests/components/LiveGameTile.test.tsx`:**
    ```tsx
    import { render, screen } from '@testing-library/react'
    import { describe, it, expect } from 'vitest'

    import { LiveGameTile } from '../../src/components/LiveGameTile'
    import type { LiveGame } from '../../src/types/api'

    const sampleGame: LiveGame = {
      game_id: 'g-abc',
      white: 'stockfish',
      black: 'lc0',
      fen: 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1',
      last_move_uci: 'e2e4',
      last_move_san: 'e4',
      move_number: 1,
      last_eval_cp: 20,
      started_at: '2026-04-05T12:00:00+00:00',
    }

    describe('LiveGameTile', () => {
      it('renders engine names and move number', () => {
        render(<LiveGameTile game={sampleGame} />)
        expect(screen.getByTestId('live-tile-white')).toHaveTextContent('stockfish')
        expect(screen.getByTestId('live-tile-black')).toHaveTextContent('lc0')
        expect(screen.getByTestId('live-tile-move')).toHaveTextContent('Move 1')
      })

      it('renders last move SAN when present', () => {
        render(<LiveGameTile game={sampleGame} />)
        expect(screen.getByTestId('live-tile-last-move')).toHaveTextContent('Last: e4')
      })

      it('includes the chessboard tile container', () => {
        render(<LiveGameTile game={sampleGame} />)
        expect(screen.getByTestId('live-tile-g-abc')).toBeInTheDocument()
      })
    })
    ```

    **Step D: Create `services/dashboard/tests/pages/LivePage.test.tsx`** — use `vi.mock` to mock the `useLiveGames` hook so the test doesn't rely on network/QueryClient setup:
    ```tsx
    import { render, screen } from '@testing-library/react'
    import { describe, it, expect, vi, beforeEach } from 'vitest'

    import type { LiveGame } from '../../src/types/api'

    const mockUseLiveGames = vi.fn()
    vi.mock('../../src/api/liveGames', () => ({
      useLiveGames: () => mockUseLiveGames(),
      LIVE_POLL_INTERVAL_MS: 1500,
    }))

    // Import AFTER vi.mock so the mock is applied
    const { LivePage } = await import('../../src/pages/LivePage')

    describe('LivePage', () => {
      beforeEach(() => {
        mockUseLiveGames.mockReset()
      })

      it('renders loading state', () => {
        mockUseLiveGames.mockReturnValue({ data: undefined, isPending: true, isError: false })
        render(<LivePage />)
        expect(screen.getByTestId('live-loading')).toBeInTheDocument()
      })

      it('renders empty state when no active games', () => {
        mockUseLiveGames.mockReturnValue({ data: [], isPending: false, isError: false })
        render(<LivePage />)
        expect(screen.getByTestId('live-empty')).toBeInTheDocument()
      })

      it('renders one tile per active game', () => {
        const games: LiveGame[] = [
          {
            game_id: 'g-1', white: 'stockfish', black: 'lc0',
            fen: 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1',
            last_move_uci: 'e2e4', last_move_san: 'e4', move_number: 1, last_eval_cp: 20,
            started_at: '2026-04-05T12:00:00+00:00',
          },
          {
            game_id: 'g-2', white: 'ethereal', black: 'arasan',
            fen: 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1',
            last_move_uci: 'd2d4', last_move_san: 'd4', move_number: 1, last_eval_cp: -10,
            started_at: '2026-04-05T12:01:00+00:00',
          },
        ]
        mockUseLiveGames.mockReturnValue({ data: games, isPending: false, isError: false })
        render(<LivePage />)
        expect(screen.getByTestId('live-tile-g-1')).toBeInTheDocument()
        expect(screen.getByTestId('live-tile-g-2')).toBeInTheDocument()
      })

      it('renders error state', () => {
        mockUseLiveGames.mockReturnValue({ data: undefined, isPending: false, isError: true })
        render(<LivePage />)
        expect(screen.getByTestId('live-error')).toBeInTheDocument()
      })
    })
    ```
  </action>
  <verify>
    <automated>cd services/dashboard && npm run test -- --run tests/components/LiveGameTile.test.tsx tests/pages/LivePage.test.tsx 2>&1 | tail -15; grep -c "useLiveGames" services/dashboard/src/pages/LivePage.tsx; grep -c "LiveGameTile" services/dashboard/src/pages/LivePage.tsx</automated>
  </verify>
  <acceptance_criteria>
    - `services/dashboard/src/components/LiveGameTile.tsx` imports `ChessBoardViewer` and `EvalBar` and renders both
    - `services/dashboard/src/pages/LivePage.tsx` imports and calls `useLiveGames()` and maps results to `<LiveGameTile />`
    - `services/dashboard/src/pages/LivePage.tsx` has empty, loading, and error states (3 distinct branches)
    - LivePage grid uses Tailwind responsive classes: `grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4`
    - `cd services/dashboard && npm run test -- --run` passes new tests (at least 7 new: 3 LiveGameTile + 4 LivePage)
  </acceptance_criteria>
  <done>Live view shipped. DASH-01 + DASH-04 satisfied. Polling + rendering + empty/loading/error states tested.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: GamesListPage + GameDetailPage + ReplayControls + EvalChart (DASH-02)</name>
  <files>
    services/dashboard/src/components/ReplayControls.tsx,
    services/dashboard/src/components/EvalChart.tsx,
    services/dashboard/src/pages/GamesListPage.tsx,
    services/dashboard/src/pages/GameDetailPage.tsx,
    services/dashboard/tests/components/ReplayControls.test.tsx,
    services/dashboard/tests/pages/GamesListPage.test.tsx,
    services/dashboard/tests/pages/GameDetailPage.test.tsx
  </files>
  <read_first>
    - services/dashboard/src/api/games.ts (useGames, useGame, gamePgnUrl, bulkPgnExportUrl)
    - services/dashboard/src/types/api.ts (GameDetail, MoveOut, PaginatedGames, GameSummary)
    - services/dashboard/src/components/ChessBoardViewer.tsx
    - services/dashboard/src/components/Pagination.tsx
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Pattern 10 (Chessboard Replay — use fen_after per move, NO chess.js needed)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Open Question 2 (no chess.js)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §Open Question 4 (zip move pairs in React, API returns flat array)
  </read_first>
  <behavior>
    - Test 1 (ReplayControls): click "Next" calls onPlyChange with currentPly+1
    - Test 2 (ReplayControls): click "Prev" calls onPlyChange with currentPly-1 (floored at -1 for start position)
    - Test 3 (ReplayControls): click "First" calls onPlyChange with -1
    - Test 4 (ReplayControls): click "Last" calls onPlyChange with moves.length-1
    - Test 5 (GameDetailPage): given a mocked useGame returning a GameDetail with 4 moves, renders ChessBoardViewer, move list, and PGN download link
    - Test 6 (GamesListPage): given a mocked useGames returning 3 items, renders 3 rows in the table and a Pagination component
  </behavior>
  <action>
    **Step A: Create `services/dashboard/src/components/ReplayControls.tsx`:**
    ```tsx
    export interface ReplayControlsProps {
      currentPly: number   // -1 means "start position, before any moves"
      totalPlies: number   // number of moves in the game
      onPlyChange: (ply: number) => void
    }

    export function ReplayControls({ currentPly, totalPlies, onPlyChange }: ReplayControlsProps) {
      const canPrev = currentPly > -1
      const canNext = currentPly < totalPlies - 1

      return (
        <div className="flex items-center gap-2 mt-3">
          <button
            type="button"
            onClick={() => onPlyChange(-1)}
            disabled={!canPrev}
            className="px-3 py-1 border rounded disabled:opacity-40"
            aria-label="First position"
          >
            ⏮
          </button>
          <button
            type="button"
            onClick={() => onPlyChange(Math.max(-1, currentPly - 1))}
            disabled={!canPrev}
            className="px-3 py-1 border rounded disabled:opacity-40"
            aria-label="Previous move"
          >
            ◀
          </button>
          <button
            type="button"
            onClick={() => onPlyChange(Math.min(totalPlies - 1, currentPly + 1))}
            disabled={!canNext}
            className="px-3 py-1 border rounded disabled:opacity-40"
            aria-label="Next move"
          >
            ▶
          </button>
          <button
            type="button"
            onClick={() => onPlyChange(totalPlies - 1)}
            disabled={!canNext}
            className="px-3 py-1 border rounded disabled:opacity-40"
            aria-label="Last position"
          >
            ⏭
          </button>
          <span className="text-sm text-gray-600 ml-2">
            {currentPly + 1} / {totalPlies}
          </span>
        </div>
      )
    }
    ```

    **Step B: Create `services/dashboard/src/components/EvalChart.tsx`:**
    ```tsx
    import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts'

    import type { MoveOut } from '../types/api'

    export interface EvalChartProps {
      moves: MoveOut[]
    }

    export function EvalChart({ moves }: EvalChartProps) {
      const data = moves
        .filter((m) => m.eval_cp !== null && m.eval_cp !== undefined)
        .map((m, idx) => ({
          ply: idx + 1,
          move_number: m.move_number,
          eval_cp: m.eval_cp!,
        }))

      if (data.length === 0) {
        return <div className="text-sm text-gray-500 p-2">No eval data available</div>
      }

      return (
        <div className="w-full h-48" data-testid="eval-chart">
          <ResponsiveContainer>
            <LineChart data={data}>
              <XAxis dataKey="ply" label={{ value: 'Ply', position: 'insideBottom', offset: -2 }} />
              <YAxis domain={[-800, 800]} label={{ value: 'Eval (cp)', angle: -90, position: 'insideLeft' }} />
              <Tooltip />
              <ReferenceLine y={0} stroke="#999" strokeDasharray="3 3" />
              <Line type="monotone" dataKey="eval_cp" stroke="#2563eb" dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )
    }
    ```

    **Step C: Create `services/dashboard/src/pages/GamesListPage.tsx`:**
    ```tsx
    import { useState } from 'react'
    import { Link } from 'react-router-dom'

    import { useGames, bulkPgnExportUrl } from '../api/games'
    import type { GamesListFilters } from '../api/games'
    import { Pagination } from '../components/Pagination'

    export function GamesListPage() {
      const [filters, setFilters] = useState<GamesListFilters>({ offset: 0, limit: 25 })
      const { data, isPending, isError } = useGames(filters)

      if (isPending) return <div className="p-6" data-testid="games-loading">Loading...</div>
      if (isError) return <div className="p-6 text-red-600" data-testid="games-error">Failed to load games.</div>

      const list = data?.items ?? []
      const total = data?.total ?? 0

      const updateFilter = (patch: Partial<GamesListFilters>) =>
        setFilters((prev) => ({ ...prev, ...patch, offset: 0 }))

      return (
        <div className="p-6">
          <div className="flex justify-between items-center mb-4">
            <h1 className="text-2xl font-bold">Games</h1>
            <a
              href={bulkPgnExportUrl(filters)}
              className="text-sm text-blue-600 hover:underline"
              data-testid="bulk-pgn-link"
            >
              Download all matching as PGN
            </a>
          </div>
          <div className="flex flex-wrap gap-3 mb-4" data-testid="games-filters">
            <input
              type="text" placeholder="Engine" value={filters.engine ?? ''}
              onChange={(e) => updateFilter({ engine: e.target.value || undefined })}
              className="px-3 py-1 border rounded"
            />
            <input
              type="text" placeholder="ECO" value={filters.opening_eco ?? ''}
              onChange={(e) => updateFilter({ opening_eco: e.target.value || undefined })}
              className="px-3 py-1 border rounded"
            />
            <select
              value={filters.result ?? ''}
              onChange={(e) => updateFilter({ result: e.target.value || undefined })}
              className="px-3 py-1 border rounded"
            >
              <option value="">Any result</option>
              <option value="1-0">1-0</option>
              <option value="0-1">0-1</option>
              <option value="1/2-1/2">1/2-1/2</option>
            </select>
            <input
              type="date" value={filters.date_from ?? ''}
              onChange={(e) => updateFilter({ date_from: e.target.value || undefined })}
              className="px-3 py-1 border rounded"
            />
            <input
              type="date" value={filters.date_to ?? ''}
              onChange={(e) => updateFilter({ date_to: e.target.value || undefined })}
              className="px-3 py-1 border rounded"
            />
          </div>
          <table className="min-w-full bg-white border" data-testid="games-table">
            <thead>
              <tr className="bg-gray-100">
                <th className="px-3 py-2 text-left">White</th>
                <th className="px-3 py-2 text-left">Black</th>
                <th className="px-3 py-2 text-left">Result</th>
                <th className="px-3 py-2 text-left">ECO</th>
                <th className="px-3 py-2 text-left">Moves</th>
                <th className="px-3 py-2 text-left">Completed</th>
              </tr>
            </thead>
            <tbody>
              {list.map((g) => (
                <tr key={g.id} className="border-t hover:bg-gray-50">
                  <td className="px-3 py-2">
                    <Link to={`/games/${g.id}`} className="text-blue-600 hover:underline">{g.white}</Link>
                  </td>
                  <td className="px-3 py-2">{g.black}</td>
                  <td className="px-3 py-2">{g.result}</td>
                  <td className="px-3 py-2">{g.opening_eco ?? '—'}</td>
                  <td className="px-3 py-2">{g.move_count}</td>
                  <td className="px-3 py-2 text-sm text-gray-600">{new Date(g.completed_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            offset={filters.offset ?? 0}
            limit={filters.limit ?? 25}
            total={total}
            onOffsetChange={(newOffset) => setFilters((prev) => ({ ...prev, offset: newOffset }))}
          />
        </div>
      )
    }
    ```

    **Step D: Create `services/dashboard/src/pages/GameDetailPage.tsx`:**
    ```tsx
    import { useState } from 'react'
    import { useParams } from 'react-router-dom'

    import { useGame, gamePgnUrl } from '../api/games'
    import { ChessBoardViewer } from '../components/ChessBoardViewer'
    import { ReplayControls } from '../components/ReplayControls'
    import { EvalChart } from '../components/EvalChart'

    const STARTING_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

    export function GameDetailPage() {
      const { id } = useParams<{ id: string }>()
      const { data: game, isPending, isError } = useGame(id)
      const [currentPly, setCurrentPly] = useState(-1)

      if (isPending) return <div className="p-6" data-testid="game-loading">Loading game...</div>
      if (isError || !game) return <div className="p-6 text-red-600" data-testid="game-error">Failed to load game.</div>

      const moves = game.moves
      const currentFen = currentPly < 0 ? STARTING_FEN : moves[currentPly]?.fen_after ?? STARTING_FEN

      return (
        <div className="p-6 grid grid-cols-1 lg:grid-cols-[1fr_1fr] gap-6">
          <div>
            <h1 className="text-2xl font-bold mb-2" data-testid="game-title">
              {game.white} vs {game.black}
            </h1>
            <div className="text-sm text-gray-600 mb-4">
              Result: <span className="font-semibold">{game.result}</span> ·
              Termination: {game.termination} ·
              ECO: {game.opening_eco ?? '—'}
            </div>
            <div className="max-w-[480px]">
              <ChessBoardViewer fen={currentFen} readOnly />
            </div>
            <ReplayControls
              currentPly={currentPly}
              totalPlies={moves.length}
              onPlyChange={setCurrentPly}
            />
            <a
              href={gamePgnUrl(game.id)}
              className="inline-block mt-4 text-sm text-blue-600 hover:underline"
              data-testid="pgn-download-link"
            >
              Download PGN
            </a>
          </div>
          <div>
            <h2 className="text-lg font-semibold mb-2">Evaluation</h2>
            <EvalChart moves={moves} />
            <h2 className="text-lg font-semibold mb-2 mt-4">Moves</h2>
            <ol className="text-sm space-y-1 max-h-96 overflow-y-auto" data-testid="move-list">
              {moves.map((m, idx) => (
                <li
                  key={idx}
                  className={`cursor-pointer px-2 py-0.5 rounded ${idx === currentPly ? 'bg-yellow-100' : 'hover:bg-gray-100'}`}
                  onClick={() => setCurrentPly(idx)}
                  data-testid={`move-${idx}`}
                >
                  {m.move_number}.{m.color === 'black' ? '..' : ''} {m.move_san}
                  {m.eval_cp !== null && m.eval_cp !== undefined && (
                    <span className="text-xs text-gray-500 ml-2">({(m.eval_cp / 100).toFixed(2)})</span>
                  )}
                </li>
              ))}
            </ol>
          </div>
        </div>
      )
    }
    ```

    **Step E: Create `services/dashboard/tests/components/ReplayControls.test.tsx`:**
    ```tsx
    import { render, screen, fireEvent } from '@testing-library/react'
    import { describe, it, expect, vi } from 'vitest'

    import { ReplayControls } from '../../src/components/ReplayControls'

    describe('ReplayControls', () => {
      it('Next calls onPlyChange with currentPly+1', () => {
        const onPlyChange = vi.fn()
        render(<ReplayControls currentPly={2} totalPlies={10} onPlyChange={onPlyChange} />)
        fireEvent.click(screen.getByLabelText('Next move'))
        expect(onPlyChange).toHaveBeenCalledWith(3)
      })

      it('Prev calls onPlyChange with currentPly-1', () => {
        const onPlyChange = vi.fn()
        render(<ReplayControls currentPly={5} totalPlies={10} onPlyChange={onPlyChange} />)
        fireEvent.click(screen.getByLabelText('Previous move'))
        expect(onPlyChange).toHaveBeenCalledWith(4)
      })

      it('First calls onPlyChange with -1', () => {
        const onPlyChange = vi.fn()
        render(<ReplayControls currentPly={5} totalPlies={10} onPlyChange={onPlyChange} />)
        fireEvent.click(screen.getByLabelText('First position'))
        expect(onPlyChange).toHaveBeenCalledWith(-1)
      })

      it('Last calls onPlyChange with totalPlies-1', () => {
        const onPlyChange = vi.fn()
        render(<ReplayControls currentPly={2} totalPlies={10} onPlyChange={onPlyChange} />)
        fireEvent.click(screen.getByLabelText('Last position'))
        expect(onPlyChange).toHaveBeenCalledWith(9)
      })

      it('Prev and First are disabled at start (-1)', () => {
        render(<ReplayControls currentPly={-1} totalPlies={10} onPlyChange={vi.fn()} />)
        expect(screen.getByLabelText('Previous move')).toBeDisabled()
        expect(screen.getByLabelText('First position')).toBeDisabled()
      })

      it('Next and Last are disabled at end', () => {
        render(<ReplayControls currentPly={9} totalPlies={10} onPlyChange={vi.fn()} />)
        expect(screen.getByLabelText('Next move')).toBeDisabled()
        expect(screen.getByLabelText('Last position')).toBeDisabled()
      })
    })
    ```

    **Step F: Create `services/dashboard/tests/pages/GameDetailPage.test.tsx`:**
    ```tsx
    import { render, screen } from '@testing-library/react'
    import { MemoryRouter, Route, Routes } from 'react-router-dom'
    import { describe, it, expect, vi, beforeEach } from 'vitest'

    import type { GameDetail } from '../../src/types/api'

    const mockUseGame = vi.fn()
    vi.mock('../../src/api/games', async () => {
      const actual = await vi.importActual<typeof import('../../src/api/games')>('../../src/api/games')
      return {
        ...actual,
        useGame: () => mockUseGame(),
        gamePgnUrl: (id: string) => `/api/v1/games/${id}/pgn`,
      }
    })

    const { GameDetailPage } = await import('../../src/pages/GameDetailPage')

    const sampleGame: GameDetail = {
      id: 'abc-123',
      white: 'stockfish',
      black: 'lc0',
      result: '1-0',
      termination: 'checkmate',
      move_count: 2,
      opening_eco: 'C20',
      started_at: '2026-04-05T12:00:00+00:00',
      completed_at: '2026-04-05T12:05:00+00:00',
      pgn: '[Event "Test"]\n\n1. e4 e5 1-0',
      time_control: { mode: 'fixed', movetime: 1000 },
      moves: [
        {
          move_number: 1, color: 'white', move_uci: 'e2e4', move_san: 'e4',
          fen_after: 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1',
          eval_cp: 20, depth: 12, time_ms: 100,
        },
        {
          move_number: 1, color: 'black', move_uci: 'e7e5', move_san: 'e5',
          fen_after: 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2',
          eval_cp: 0, depth: 12, time_ms: 110,
        },
      ],
    }

    function renderWithRouter() {
      return render(
        <MemoryRouter initialEntries={['/games/abc-123']}>
          <Routes>
            <Route path="/games/:id" element={<GameDetailPage />} />
          </Routes>
        </MemoryRouter>
      )
    }

    describe('GameDetailPage', () => {
      beforeEach(() => {
        mockUseGame.mockReset()
      })

      it('renders game metadata and move list', () => {
        mockUseGame.mockReturnValue({ data: sampleGame, isPending: false, isError: false })
        renderWithRouter()
        expect(screen.getByTestId('game-title')).toHaveTextContent('stockfish vs lc0')
        expect(screen.getByTestId('move-0')).toHaveTextContent('e4')
        expect(screen.getByTestId('move-1')).toHaveTextContent('e5')
      })

      it('has a PGN download link pointing to /api/v1/games/{id}/pgn', () => {
        mockUseGame.mockReturnValue({ data: sampleGame, isPending: false, isError: false })
        renderWithRouter()
        expect(screen.getByTestId('pgn-download-link')).toHaveAttribute('href', '/api/v1/games/abc-123/pgn')
      })

      it('renders loading state', () => {
        mockUseGame.mockReturnValue({ data: undefined, isPending: true, isError: false })
        renderWithRouter()
        expect(screen.getByTestId('game-loading')).toBeInTheDocument()
      })
    })
    ```

    **Step G: Create `services/dashboard/tests/pages/GamesListPage.test.tsx`:**
    ```tsx
    import { render, screen } from '@testing-library/react'
    import { MemoryRouter } from 'react-router-dom'
    import { describe, it, expect, vi, beforeEach } from 'vitest'

    import type { PaginatedGames } from '../../src/types/api'

    const mockUseGames = vi.fn()
    vi.mock('../../src/api/games', async () => {
      const actual = await vi.importActual<typeof import('../../src/api/games')>('../../src/api/games')
      return {
        ...actual,
        useGames: () => mockUseGames(),
        bulkPgnExportUrl: () => '/api/v1/games/export.pgn',
      }
    })

    const { GamesListPage } = await import('../../src/pages/GamesListPage')

    const samplePage: PaginatedGames = {
      total: 3, offset: 0, limit: 25,
      items: [
        { id: '1', white: 'stockfish', black: 'lc0', result: '1-0', termination: 'checkmate', move_count: 40, opening_eco: 'C20', started_at: '2026-04-05T12:00:00+00:00', completed_at: '2026-04-05T12:05:00+00:00' },
        { id: '2', white: 'lc0', black: 'ethereal', result: '1/2-1/2', termination: 'stalemate', move_count: 60, opening_eco: 'B20', started_at: '2026-04-05T12:06:00+00:00', completed_at: '2026-04-05T12:11:00+00:00' },
        { id: '3', white: 'arasan', black: 'stockfish', result: '0-1', termination: 'resign_adjudication', move_count: 35, opening_eco: 'E00', started_at: '2026-04-05T12:12:00+00:00', completed_at: '2026-04-05T12:17:00+00:00' },
      ],
    }

    describe('GamesListPage', () => {
      beforeEach(() => { mockUseGames.mockReset() })

      it('renders a row for each game and a bulk PGN link', () => {
        mockUseGames.mockReturnValue({ data: samplePage, isPending: false, isError: false })
        render(<MemoryRouter><GamesListPage /></MemoryRouter>)
        const rows = screen.getByTestId('games-table').querySelectorAll('tbody tr')
        expect(rows.length).toBe(3)
        expect(screen.getByTestId('bulk-pgn-link')).toHaveAttribute('href', '/api/v1/games/export.pgn')
      })

      it('renders loading state', () => {
        mockUseGames.mockReturnValue({ data: undefined, isPending: true, isError: false })
        render(<MemoryRouter><GamesListPage /></MemoryRouter>)
        expect(screen.getByTestId('games-loading')).toBeInTheDocument()
      })
    })
    ```

    Run `cd services/dashboard && npm run test -- --run`. All tests (Wave 1 + Wave 2 so far) must pass.
  </action>
  <verify>
    <automated>cd services/dashboard && npm run test -- --run 2>&1 | tail -20; grep -c "useGame" services/dashboard/src/pages/GameDetailPage.tsx; grep -c "ReplayControls" services/dashboard/src/pages/GameDetailPage.tsx; grep -c "bulkPgnExportUrl" services/dashboard/src/pages/GamesListPage.tsx</automated>
  </verify>
  <acceptance_criteria>
    - `services/dashboard/src/components/ReplayControls.tsx` defines 4 buttons (First, Prev, Next, Last) with aria-labels
    - `services/dashboard/src/components/EvalChart.tsx` uses `recharts` and renders a `LineChart`
    - `services/dashboard/src/pages/GamesListPage.tsx` renders a filter bar (engine, ECO, result, date_from, date_to), a table, and a Pagination component
    - `services/dashboard/src/pages/GamesListPage.tsx` contains a link to `bulkPgnExportUrl(filters)` for bulk PGN download
    - `services/dashboard/src/pages/GameDetailPage.tsx` uses `useParams<{ id: string }>()`, calls `useGame(id)`, renders `<ChessBoardViewer />`, `<ReplayControls />`, `<EvalChart />`, move list, and PGN download link
    - `services/dashboard/src/pages/GameDetailPage.tsx` wires `currentPly` state to the ChessBoardViewer fen (starts at -1 for starting position)
    - Tests: ReplayControls 6 tests, GameDetailPage 3 tests, GamesListPage 2 tests — all pass
    - `cd services/dashboard && npm run test -- --run` exits 0 (full suite)
  </acceptance_criteria>
  <done>DASH-02 satisfied: games browsable via filtered list, individual games replayable with step controls + eval chart + PGN download. Tests cover navigation + rendering + state updates.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 3: StandingsPage + CrossTablePage + router wiring (DASH-03, DASH-05)</name>
  <files>
    services/dashboard/src/pages/StandingsPage.tsx,
    services/dashboard/src/pages/CrossTablePage.tsx,
    services/dashboard/src/router.tsx,
    services/dashboard/tests/pages/StandingsPage.test.tsx,
    services/dashboard/tests/pages/CrossTablePage.test.tsx
  </files>
  <read_first>
    - services/dashboard/src/api/standings.ts (useStandings)
    - services/dashboard/src/api/crossTable.ts (useCrossTable)
    - services/dashboard/src/types/api.ts (StandingsRow, CrossTableRow)
    - services/dashboard/src/router.tsx (current placeholder wiring)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pattern 11: Standings Table + Cross-Table Rendering"
    - .planning/phases/05-api-dashboard/05-CONTEXT.md §D-05 (current standings only, no history)
  </read_first>
  <behavior>
    - Test 1 (StandingsPage): given a mocked useStandings returning 3 rows, renders 3 `<tr>` rows with rank 1, 2, 3 in the default order
    - Test 2 (StandingsPage): clicking a column header toggles sort order (e.g. click "Wins" — rows re-order by wins desc)
    - Test 3 (CrossTablePage): given useCrossTable returning N pair rows, renders an N-engine matrix with a cell per (row, col) pair
    - Test 4 (CrossTablePage): diagonal cells (engine vs itself) show a dash
  </behavior>
  <action>
    **Step A: Create `services/dashboard/src/pages/StandingsPage.tsx`:**
    ```tsx
    import { useState } from 'react'

    import { useStandings } from '../api/standings'
    import type { StandingsRow } from '../types/api'

    type SortKey = 'rank' | 'name' | 'rating' | 'games_played' | 'wins' | 'draws' | 'losses'
    type SortDir = 'asc' | 'desc'

    const COLUMNS: { key: SortKey; label: string }[] = [
      { key: 'rank', label: 'Rank' },
      { key: 'name', label: 'Engine' },
      { key: 'rating', label: 'Rating' },
      { key: 'games_played', label: 'Games' },
      { key: 'wins', label: 'W' },
      { key: 'draws', label: 'D' },
      { key: 'losses', label: 'L' },
    ]

    export function StandingsPage() {
      const { data, isPending, isError } = useStandings()
      const [sortKey, setSortKey] = useState<SortKey>('rank')
      const [sortDir, setSortDir] = useState<SortDir>('asc')

      if (isPending) return <div className="p-6" data-testid="standings-loading">Loading...</div>
      if (isError) return <div className="p-6 text-red-600" data-testid="standings-error">Failed to load.</div>

      const rows: StandingsRow[] = data ?? []
      const sorted = [...rows].sort((a, b) => {
        const av = a[sortKey]
        const bv = b[sortKey]
        if (av === bv) return 0
        const cmp = av > bv ? 1 : -1
        return sortDir === 'asc' ? cmp : -cmp
      })

      const onSort = (key: SortKey) => {
        if (key === sortKey) setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
        else {
          setSortKey(key)
          setSortDir(key === 'rank' || key === 'name' ? 'asc' : 'desc')
        }
      }

      return (
        <div className="p-6">
          <h1 className="text-2xl font-bold mb-4">Standings</h1>
          <table className="min-w-full bg-white border" data-testid="standings-table">
            <thead>
              <tr className="bg-gray-100">
                {COLUMNS.map((col) => (
                  <th
                    key={col.key}
                    className="px-3 py-2 text-left cursor-pointer hover:bg-gray-200"
                    onClick={() => onSort(col.key)}
                    data-testid={`standings-col-${col.key}`}
                  >
                    {col.label}{sortKey === col.key && (sortDir === 'asc' ? ' ▲' : ' ▼')}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((row) => (
                <tr key={row.name} className="border-t" data-testid={`standings-row-${row.name}`}>
                  <td className="px-3 py-2">{row.rank}</td>
                  <td className="px-3 py-2 font-semibold">{row.name}</td>
                  <td className="px-3 py-2">{row.rating}</td>
                  <td className="px-3 py-2">{row.games_played}</td>
                  <td className="px-3 py-2">{row.wins}</td>
                  <td className="px-3 py-2">{row.draws}</td>
                  <td className="px-3 py-2">{row.losses}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )
    }
    ```

    **Step B: Create `services/dashboard/src/pages/CrossTablePage.tsx`:**
    ```tsx
    import { useCrossTable } from '../api/crossTable'
    import type { CrossTableRow } from '../types/api'

    export function CrossTablePage() {
      const { data, isPending, isError } = useCrossTable()

      if (isPending) return <div className="p-6" data-testid="cross-loading">Loading...</div>
      if (isError) return <div className="p-6 text-red-600" data-testid="cross-error">Failed to load.</div>

      const rows: CrossTableRow[] = data ?? []
      const engines = Array.from(new Set(rows.flatMap((r) => [r.white, r.black]))).sort()

      // Build a lookup map keyed by "white|black"
      const cellMap = new Map<string, CrossTableRow>()
      for (const r of rows) {
        cellMap.set(`${r.white}|${r.black}`, r)
      }

      return (
        <div className="p-6">
          <h1 className="text-2xl font-bold mb-4">Cross-table</h1>
          <p className="text-sm text-gray-600 mb-2">
            Rows = white, columns = black. Cell shows W-D-L (from white's perspective).
          </p>
          <div className="overflow-x-auto">
            <table className="min-w-full bg-white border" data-testid="cross-table">
              <thead>
                <tr className="bg-gray-100">
                  <th className="px-3 py-2 text-left">vs</th>
                  {engines.map((e) => (
                    <th key={e} className="px-3 py-2 text-center" data-testid={`cross-col-${e}`}>{e}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {engines.map((white) => (
                  <tr key={white} className="border-t">
                    <th className="px-3 py-2 text-left bg-gray-50" data-testid={`cross-row-${white}`}>{white}</th>
                    {engines.map((black) => {
                      const cellKey = `${white}-${black}`
                      if (white === black) {
                        return (
                          <td key={black} className="px-3 py-2 text-center text-gray-400" data-testid={`cross-cell-${cellKey}`}>
                            —
                          </td>
                        )
                      }
                      const cell = cellMap.get(`${white}|${black}`)
                      if (!cell) {
                        return (
                          <td key={black} className="px-3 py-2 text-center text-gray-300" data-testid={`cross-cell-${cellKey}`}>
                            —
                          </td>
                        )
                      }
                      return (
                        <td key={black} className="px-3 py-2 text-center text-sm" data-testid={`cross-cell-${cellKey}`}>
                          {cell.wins}-{cell.draws}-{cell.losses}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )
    }
    ```

    **Step C: Update `services/dashboard/src/router.tsx`** to wire the real pages (replacing PlaceholderPage for all 5 routes):
    ```tsx
    import { createBrowserRouter, Navigate } from 'react-router-dom'

    import { App } from './App'
    import { LivePage } from './pages/LivePage'
    import { GamesListPage } from './pages/GamesListPage'
    import { GameDetailPage } from './pages/GameDetailPage'
    import { StandingsPage } from './pages/StandingsPage'
    import { CrossTablePage } from './pages/CrossTablePage'
    import { PlaceholderPage } from './pages/PlaceholderPage'

    export const router = createBrowserRouter([
      {
        path: '/',
        element: <App />,
        children: [
          { index: true, element: <Navigate to="/live" replace /> },
          { path: 'live', element: <LivePage /> },
          { path: 'games', element: <GamesListPage /> },
          { path: 'games/:id', element: <GameDetailPage /> },
          { path: 'standings', element: <StandingsPage /> },
          { path: 'cross-table', element: <CrossTablePage /> },
          { path: '*', element: <PlaceholderPage title="Not Found" /> },
        ],
      },
    ])
    ```

    **Step D: Create `services/dashboard/tests/pages/StandingsPage.test.tsx`:**
    ```tsx
    import { render, screen, fireEvent } from '@testing-library/react'
    import { describe, it, expect, vi, beforeEach } from 'vitest'

    import type { StandingsRow } from '../../src/types/api'

    const mockUseStandings = vi.fn()
    vi.mock('../../src/api/standings', () => ({
      useStandings: () => mockUseStandings(),
    }))

    const { StandingsPage } = await import('../../src/pages/StandingsPage')

    const rows: StandingsRow[] = [
      { rank: 1, name: 'stockfish', rating: 1800, games_played: 10, wins: 7, draws: 2, losses: 1, updated_at: '2026-04-05T12:00:00+00:00' },
      { rank: 2, name: 'lc0', rating: 1700, games_played: 10, wins: 5, draws: 4, losses: 1, updated_at: '2026-04-05T12:00:00+00:00' },
      { rank: 3, name: 'ethereal', rating: 1600, games_played: 10, wins: 3, draws: 5, losses: 2, updated_at: '2026-04-05T12:00:00+00:00' },
    ]

    describe('StandingsPage', () => {
      beforeEach(() => { mockUseStandings.mockReset() })

      it('renders rows in default rank order', () => {
        mockUseStandings.mockReturnValue({ data: rows, isPending: false, isError: false })
        render(<StandingsPage />)
        expect(screen.getByTestId('standings-row-stockfish')).toBeInTheDocument()
        expect(screen.getByTestId('standings-row-lc0')).toBeInTheDocument()
        expect(screen.getByTestId('standings-row-ethereal')).toBeInTheDocument()
      })

      it('resorts when clicking the wins column', () => {
        mockUseStandings.mockReturnValue({ data: rows, isPending: false, isError: false })
        render(<StandingsPage />)
        fireEvent.click(screen.getByTestId('standings-col-wins'))
        // After click, sortKey=wins sortDir=desc → stockfish first (7 wins)
        const tbody = screen.getByTestId('standings-table').querySelector('tbody')
        const firstRow = tbody?.querySelector('tr')
        expect(firstRow?.textContent).toContain('stockfish')
      })

      it('renders loading state', () => {
        mockUseStandings.mockReturnValue({ data: undefined, isPending: true, isError: false })
        render(<StandingsPage />)
        expect(screen.getByTestId('standings-loading')).toBeInTheDocument()
      })
    })
    ```

    **Step E: Create `services/dashboard/tests/pages/CrossTablePage.test.tsx`:**
    ```tsx
    import { render, screen } from '@testing-library/react'
    import { describe, it, expect, vi, beforeEach } from 'vitest'

    import type { CrossTableRow } from '../../src/types/api'

    const mockUseCrossTable = vi.fn()
    vi.mock('../../src/api/crossTable', () => ({
      useCrossTable: () => mockUseCrossTable(),
    }))

    const { CrossTablePage } = await import('../../src/pages/CrossTablePage')

    const rows: CrossTableRow[] = [
      { white: 'stockfish', black: 'lc0', wins: 3, draws: 1, losses: 1, games: 5 },
      { white: 'lc0', black: 'stockfish', wins: 2, draws: 2, losses: 1, games: 5 },
    ]

    describe('CrossTablePage', () => {
      beforeEach(() => { mockUseCrossTable.mockReset() })

      it('renders a matrix with W-D-L cells for each pair', () => {
        mockUseCrossTable.mockReturnValue({ data: rows, isPending: false, isError: false })
        render(<CrossTablePage />)
        expect(screen.getByTestId('cross-cell-stockfish-lc0')).toHaveTextContent('3-1-1')
        expect(screen.getByTestId('cross-cell-lc0-stockfish')).toHaveTextContent('2-2-1')
      })

      it('renders a dash on the diagonal', () => {
        mockUseCrossTable.mockReturnValue({ data: rows, isPending: false, isError: false })
        render(<CrossTablePage />)
        expect(screen.getByTestId('cross-cell-stockfish-stockfish')).toHaveTextContent('—')
        expect(screen.getByTestId('cross-cell-lc0-lc0')).toHaveTextContent('—')
      })
    })
    ```

    Run `cd services/dashboard && npm run test -- --run && npm run build`. Both must succeed.
  </action>
  <verify>
    <automated>cd services/dashboard && npm run test -- --run 2>&1 | tail -20; cd services/dashboard && npm run build 2>&1 | tail -10; grep -c "LivePage" services/dashboard/src/router.tsx; grep -c "CrossTablePage" services/dashboard/src/router.tsx; grep -c "StandingsPage" services/dashboard/src/router.tsx</automated>
  </verify>
  <acceptance_criteria>
    - `services/dashboard/src/pages/StandingsPage.tsx` renders a table with columns Rank, Engine, Rating, Games, W, D, L
    - `services/dashboard/src/pages/StandingsPage.tsx` supports click-to-sort on all columns via `onSort(key)`
    - `services/dashboard/src/pages/CrossTablePage.tsx` builds a 2D matrix from the flat `CrossTableRow[]` using `cellMap`
    - `services/dashboard/src/pages/CrossTablePage.tsx` renders diagonal cells with a dash
    - `services/dashboard/src/router.tsx` imports and uses `LivePage`, `GamesListPage`, `GameDetailPage`, `StandingsPage`, `CrossTablePage` — PlaceholderPage only remains on the `*` catch-all
    - `cd services/dashboard && npm run test -- --run` exits 0 (all tests pass — Wave 1 + all Wave 2)
    - `cd services/dashboard && npm run build` exits 0 (dist/ produced)
  </acceptance_criteria>
  <done>DASH-03 + DASH-05 satisfied. All 5 real pages wired into the router. Build green, tests green. Dashboard is feature-complete pending deployment (05-05).</done>
</task>

</tasks>

<verification>
```bash
cd services/dashboard && npm run test -- --run       # all tests pass
cd services/dashboard && npm run build               # dist/ created

# Sanity checks
grep -c "LivePage" services/dashboard/src/router.tsx       # 1
grep -c "GamesListPage" services/dashboard/src/router.tsx  # 1
grep -c "GameDetailPage" services/dashboard/src/router.tsx # 1
grep -c "StandingsPage" services/dashboard/src/router.tsx  # 1
grep -c "CrossTablePage" services/dashboard/src/router.tsx # 1
grep -c "PlaceholderPage" services/dashboard/src/router.tsx  # 1 (catch-all only)
```
</verification>

<success_criteria>
- All 5 real pages shipped: LivePage, GamesListPage, GameDetailPage, StandingsPage, CrossTablePage
- Supporting components: LiveGameTile, ReplayControls, EvalChart
- Router wires every route to its real component
- DASH-01, DASH-02, DASH-03, DASH-04, DASH-05 all satisfied via page-level tests
- `npm run build` succeeds
- 15+ total Vitest tests passing (Wave 1: 9; Wave 2: 7+ more from this plan)
</success_criteria>

<output>
Create `.planning/phases/05-api-dashboard/05-04-SUMMARY.md` documenting:
- Page components shipped and which DASH requirement each satisfies
- Test count per page
- Any deviations from RESEARCH.md Patterns 9/10/11
- Confirmation that chess.js was NOT added (Open Question 2 answered: not needed)
</output>
