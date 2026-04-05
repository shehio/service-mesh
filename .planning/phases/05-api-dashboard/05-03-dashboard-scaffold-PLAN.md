---
phase: 05-api-dashboard
plan: 03
type: execute
wave: 1
depends_on: []
files_modified:
  - services/dashboard/package.json
  - services/dashboard/tsconfig.json
  - services/dashboard/tsconfig.node.json
  - services/dashboard/vite.config.ts
  - services/dashboard/index.html
  - services/dashboard/src/main.tsx
  - services/dashboard/src/App.tsx
  - services/dashboard/src/router.tsx
  - services/dashboard/src/styles/index.css
  - services/dashboard/src/types/api.ts
  - services/dashboard/src/api/client.ts
  - services/dashboard/src/api/games.ts
  - services/dashboard/src/api/standings.ts
  - services/dashboard/src/api/crossTable.ts
  - services/dashboard/src/api/liveGames.ts
  - services/dashboard/src/components/TopNav.tsx
  - services/dashboard/src/components/ChessBoardViewer.tsx
  - services/dashboard/src/components/EvalBar.tsx
  - services/dashboard/src/components/Pagination.tsx
  - services/dashboard/src/pages/PlaceholderPage.tsx
  - services/dashboard/tests/setup.ts
  - services/dashboard/tests/components/ChessBoardViewer.test.tsx
  - services/dashboard/tests/components/EvalBar.test.tsx
  - services/dashboard/tests/components/TopNav.test.tsx
autonomous: true
requirements:
  - DASH-01
  - DASH-02
  - DASH-04

must_haves:
  truths:
    - "services/dashboard/ is a Vite 6 + React 19 + TypeScript 5 scaffold that builds without errors"
    - "Tailwind 4 is configured via @tailwindcss/vite plugin with @import \"tailwindcss\" in src/styles/index.css (Pitfall 6)"
    - "react-chessboard 5.10.0 is wrapped in src/components/ChessBoardViewer.tsx using the v5 `options` prop (Pitfall 1)"
    - "TanStack Query v5 QueryClientProvider wraps the app in src/main.tsx"
    - "react-router-dom v7 createBrowserRouter defines 5 placeholder routes: /live (default), /games, /games/:id, /standings, /cross-table"
    - "TopNav renders 4 nav links (Live, Games, Standings, Cross-table) with /live as default landing (D-07)"
    - "All api client hooks in src/api/*.ts call /api/v1/* paths (single-origin via Istio, D-03a)"
    - "Vitest 2.x/3.x + @testing-library/react + jsdom configured and 3 component tests pass"
  artifacts:
    - path: "services/dashboard/package.json"
      provides: "npm package with Vite 6, React 19.2, TypeScript 5, react-router-dom 7, @tanstack/react-query 5, react-chessboard 5.10.0, recharts 3, tailwindcss 4, @tailwindcss/vite, devDeps vitest + @testing-library/react + jsdom"
      contains: '"react-chessboard": "5.10.0"'
    - path: "services/dashboard/vite.config.ts"
      provides: "Vite config with @vitejs/plugin-react + @tailwindcss/vite plugins and test:{environment:'jsdom', setupFiles:'./tests/setup.ts'} block for Vitest"
      contains: "@tailwindcss/vite"
    - path: "services/dashboard/src/components/ChessBoardViewer.tsx"
      provides: "Thin wrapper around react-chessboard@5 using the single `options` prop — isolates v5 API (Pitfall 1)"
      contains: "options="
    - path: "services/dashboard/src/router.tsx"
      provides: "createBrowserRouter with 5 routes; placeholder pages rendered until 05-04 populates them"
      contains: "createBrowserRouter"
    - path: "services/dashboard/src/api/client.ts"
      provides: "fetch wrapper with base URL '/api/v1' and JSON error handling"
      contains: '"/api/v1"'
    - path: "services/dashboard/tests/setup.ts"
      provides: "Vitest + @testing-library/jest-dom matchers setup"
      contains: "@testing-library/jest-dom"
  key_links:
    - from: "services/dashboard/src/main.tsx"
      to: "services/dashboard/src/router.tsx"
      via: "RouterProvider"
      pattern: "RouterProvider"
    - from: "services/dashboard/src/main.tsx"
      to: "@tanstack/react-query"
      via: "QueryClientProvider"
      pattern: "QueryClientProvider"
    - from: "services/dashboard/src/api/*.ts"
      to: "Istio HTTPRoute /api/v1/*"
      via: "fetch('/api/v1/...')"
      pattern: "/api/v1"
---

<objective>
Stand up the `services/dashboard/` Vite 6 + React 19 + TypeScript 5 scaffold with Tailwind 4, TanStack Query v5, react-router-dom v7, react-chessboard v5, and Vitest. Runs in Wave 1 parallel to 05-01 (api scaffold). Delivers the router shell, api client layer, TypeScript types mirroring api Pydantic schemas, and the critical `ChessBoardViewer` wrapper that isolates the `react-chessboard` v5 options-prop API (Pitfall 1). Page implementations land in 05-04.

Purpose: Materialize a dashboard project that builds, tests, and can be extended by 05-04 without any more scaffolding. The 3 dimensions that commonly break Vite + React setups — Tailwind 4 config (Pitfall 6), react-chessboard v5 options prop (Pitfall 1), Vitest/Vite 6 peer compatibility — are each closed out by an explicit verification step.

Output:
- `services/dashboard/` package with locked versions (React 19.2.x, Vite 6.x, TypeScript 5.x, react-chessboard 5.10.0)
- Tailwind 4 via @tailwindcss/vite plugin
- Router shell with 5 placeholder routes + TopNav
- API client + types (LiveGame, GameSummary, GameDetail, StandingsRow, CrossTableRow)
- Vitest + @testing-library/react infrastructure
- Smoke tests for ChessBoardViewer, EvalBar, TopNav
- Verifiable state: `cd services/dashboard && npm install && npm run build` and `npm run test -- --run` both exit 0
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@.planning/PROJECT.md
@.planning/ROADMAP.md
@.planning/REQUIREMENTS.md
@.planning/phases/05-api-dashboard/05-CONTEXT.md
@.planning/phases/05-api-dashboard/05-RESEARCH.md
@.planning/phases/05-api-dashboard/05-VALIDATION.md
@CLAUDE.md

<interfaces>
<!-- TypeScript types that MUST mirror the Pydantic response models in services/api/src/schemas/*.
     The executor should copy these verbatim into services/dashboard/src/types/api.ts. -->

```typescript
// services/dashboard/src/types/api.ts — mirrors services/api/src/schemas/*.py

export type GameResult = "1-0" | "0-1" | "1/2-1/2" | "*"
export type MoveColor = "white" | "black"

export interface MoveOut {
  move_number: number
  color: MoveColor
  move_uci: string
  move_san: string
  fen_after: string
  eval_cp: number | null
  depth: number
  time_ms: number
}

export interface GameSummary {
  id: string
  white: string
  black: string
  result: GameResult
  termination: string
  move_count: number
  opening_eco: string | null
  started_at: string   // ISO8601
  completed_at: string
}

export interface GameDetail extends GameSummary {
  pgn: string
  time_control: Record<string, unknown> | null
  moves: MoveOut[]
}

export interface PaginatedGames {
  items: GameSummary[]
  total: number
  offset: number
  limit: number
}

export interface StandingsRow {
  rank: number
  name: string
  rating: number
  games_played: number
  wins: number
  draws: number
  losses: number
  updated_at: string
}

export interface CrossTableRow {
  white: string
  black: string
  wins: number
  draws: number
  losses: number
  games: number
}

export interface OpeningStatsRow {
  opening_eco: string
  engine: string
  wins: number
  draws: number
  losses: number
  games: number
}

export interface LiveGame {
  game_id: string
  white: string
  black: string
  fen: string
  last_move_uci: string | null
  last_move_san: string | null
  move_number: number
  last_eval_cp: number | null
  started_at: string
}
```

API base URL: `/api/v1` (single origin per D-03a — Istio HTTPRoute routes /api/* to api service, /* to dashboard nginx).
</interfaces>
</context>

<tasks>

<task type="auto">
  <name>Task 1: Vite 6 + React 19 + TS 5 + Tailwind 4 + Vitest scaffold</name>
  <files>
    services/dashboard/package.json,
    services/dashboard/tsconfig.json,
    services/dashboard/tsconfig.node.json,
    services/dashboard/vite.config.ts,
    services/dashboard/index.html,
    services/dashboard/src/main.tsx,
    services/dashboard/src/styles/index.css,
    services/dashboard/tests/setup.ts
  </files>
  <read_first>
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Core — Dashboard (Node 22 / Browser)" (locked versions)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pitfall 6: Vite 6 + Tailwind 4 Config Mismatch"
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Tertiary confidence — Vitest 4.x compat with Vite 6" (VERIFY before pinning)
    - CLAUDE.md §Web Dashboard (Frontend) — locked versions
    - .planning/phases/05-api-dashboard/05-VALIDATION.md §"Wave 0 Requirements" (dashboard section)
  </read_first>
  <action>
    Create `services/dashboard/package.json` with locked versions per CLAUDE.md + RESEARCH.md. IMPORTANT: verify Vitest compatibility with Vite 6 BEFORE pinning — if `vitest@3.x` satisfies Vite 6 peer range, prefer 3.x; if Vitest 4.x requires Vite 7, fall back to `vitest@^2.1.0`. The commands to verify are:
    ```bash
    npm view vitest@3 peerDependencies
    npm view vitest@2 peerDependencies
    ```

    Start with this scaffold, then downgrade Vitest if peer incompat is found at `npm install` time:
    ```json
    {
      "name": "dashboard",
      "version": "0.1.0",
      "private": true,
      "type": "module",
      "scripts": {
        "dev": "vite",
        "build": "tsc -b && vite build",
        "preview": "vite preview",
        "test": "vitest",
        "lint": "tsc -b --noEmit"
      },
      "dependencies": {
        "react": "^19.2.0",
        "react-dom": "^19.2.0",
        "react-router-dom": "^7.14.0",
        "@tanstack/react-query": "^5.96.0",
        "react-chessboard": "5.10.0",
        "recharts": "^3.8.0"
      },
      "devDependencies": {
        "@types/react": "^19.2.0",
        "@types/react-dom": "^19.2.0",
        "@vitejs/plugin-react": "^4.3.0",
        "typescript": "^5.9.0",
        "vite": "^6.3.0",
        "tailwindcss": "^4.2.0",
        "@tailwindcss/vite": "^4.2.0",
        "vitest": "^3.0.0",
        "@testing-library/react": "^16.0.0",
        "@testing-library/jest-dom": "^6.6.0",
        "@testing-library/user-event": "^14.5.0",
        "jsdom": "^25.0.0"
      }
    }
    ```
    **Pin exactly `"react-chessboard": "5.10.0"`** (no caret — this is the CLAUDE.md lock and the version Pitfall 1 references).

    Create `services/dashboard/tsconfig.json`:
    ```json
    {
      "compilerOptions": {
        "target": "ES2022",
        "lib": ["ES2022", "DOM", "DOM.Iterable"],
        "module": "ESNext",
        "skipLibCheck": true,
        "moduleResolution": "bundler",
        "allowImportingTsExtensions": true,
        "resolveJsonModule": true,
        "isolatedModules": true,
        "noEmit": true,
        "jsx": "react-jsx",
        "strict": true,
        "noUnusedLocals": true,
        "noUnusedParameters": true,
        "noFallthroughCasesInSwitch": true,
        "types": ["vitest/globals", "@testing-library/jest-dom"]
      },
      "include": ["src", "tests"],
      "references": [{ "path": "./tsconfig.node.json" }]
    }
    ```

    Create `services/dashboard/tsconfig.node.json`:
    ```json
    {
      "compilerOptions": {
        "composite": true,
        "skipLibCheck": true,
        "module": "ESNext",
        "moduleResolution": "bundler",
        "allowSyntheticDefaultImports": true,
        "strict": true
      },
      "include": ["vite.config.ts"]
    }
    ```

    Create `services/dashboard/vite.config.ts` with the Tailwind 4 plugin (Pitfall 6 — do NOT add tailwind.config.js or postcss.config.js):
    ```typescript
    /// <reference types="vitest" />
    import { defineConfig } from 'vite'
    import react from '@vitejs/plugin-react'
    import tailwindcss from '@tailwindcss/vite'

    export default defineConfig({
      plugins: [react(), tailwindcss()],
      server: {
        port: 5173,
        proxy: {
          // Dev-only convenience: proxy /api/* to a local api service if running
          '/api': {
            target: 'http://localhost:8080',
            changeOrigin: true,
          },
        },
      },
      test: {
        environment: 'jsdom',
        setupFiles: './tests/setup.ts',
        globals: true,
        css: true,
      },
    })
    ```

    Create `services/dashboard/index.html`:
    ```html
    <!doctype html>
    <html lang="en">
      <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>Chess Engine Arena</title>
      </head>
      <body>
        <div id="root"></div>
        <script type="module" src="/src/main.tsx"></script>
      </body>
    </html>
    ```

    Create `services/dashboard/src/styles/index.css` with ONLY the Tailwind 4 import (Pitfall 6):
    ```css
    @import "tailwindcss";
    ```

    Create `services/dashboard/src/main.tsx`:
    ```tsx
    import React from 'react'
    import ReactDOM from 'react-dom/client'
    import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
    import { RouterProvider } from 'react-router-dom'

    import { router } from './router'
    import './styles/index.css'

    const queryClient = new QueryClient({
      defaultOptions: {
        queries: {
          retry: 1,
          refetchOnWindowFocus: false,
        },
      },
    })

    ReactDOM.createRoot(document.getElementById('root')!).render(
      <React.StrictMode>
        <QueryClientProvider client={queryClient}>
          <RouterProvider router={router} />
        </QueryClientProvider>
      </React.StrictMode>
    )
    ```

    Create `services/dashboard/tests/setup.ts`:
    ```typescript
    import '@testing-library/jest-dom/vitest'
    import { cleanup } from '@testing-library/react'
    import { afterEach } from 'vitest'

    afterEach(() => {
      cleanup()
    })
    ```

    Run `cd services/dashboard && npm install`. If peer-dep errors on `vitest@3`, edit package.json to `"vitest": "^2.1.0"` and re-run. Then run `npm run build` — it will fail because main.tsx imports `./router` which doesn't exist yet (Task 2). That's expected and the build gate moves to Task 2 completion.

    This task ends with: `npm install` succeeds, `node_modules/` populated, `node_modules/react-chessboard/package.json` version is `5.10.0` verified.
  </action>
  <verify>
    <automated>cd services/dashboard && npm install 2>&1 | tail -5; test -f services/dashboard/package.json && echo "pkg_ok"; test -f services/dashboard/vite.config.ts && echo "vite_ok"; test -f services/dashboard/src/styles/index.css && echo "css_ok"; node -e "console.log(require('./services/dashboard/node_modules/react-chessboard/package.json').version)"; grep -c "5.10.0" services/dashboard/package.json; grep -c "@tailwindcss/vite" services/dashboard/vite.config.ts</automated>
  </verify>
  <acceptance_criteria>
    - `services/dashboard/package.json` exists and contains `"react-chessboard": "5.10.0"` (exact pin, no caret)
    - `services/dashboard/package.json` contains `"vite": "^6.3.0"` (or any 6.x), `"react": "^19.2.0"`, `"typescript": "^5.9.0"`
    - `services/dashboard/package.json` has `"@tailwindcss/vite"` in devDependencies
    - `services/dashboard/vite.config.ts` imports `tailwindcss` from `@tailwindcss/vite` and includes it in `plugins: []`
    - `services/dashboard/src/styles/index.css` contains `@import "tailwindcss";` as its ONLY line (no `@tailwind base/components/utilities`)
    - `services/dashboard/vite.config.ts` has a `test:` block with `environment: 'jsdom'` and `setupFiles: './tests/setup.ts'`
    - `services/dashboard/tests/setup.ts` imports `@testing-library/jest-dom/vitest`
    - `cd services/dashboard && npm install` exits 0
    - `node_modules/react-chessboard/package.json` reports version `5.10.0` exactly
    - NO `tailwind.config.js` file exists (Pitfall 6 — v4 doesn't need it)
    - NO `postcss.config.js` file exists (Pitfall 6 — v4 plugin handles it)
  </acceptance_criteria>
  <done>Dashboard project materialized, npm deps installed, Vite 6 + Tailwind 4 + Vitest configured. Pitfall 6 verified by grep. react-chessboard 5.10.0 exact-pinned. Ready for router + components (Task 2).</done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: ChessBoardViewer wrapper + EvalBar + TopNav with component tests</name>
  <files>
    services/dashboard/src/components/ChessBoardViewer.tsx,
    services/dashboard/src/components/EvalBar.tsx,
    services/dashboard/src/components/TopNav.tsx,
    services/dashboard/tests/components/ChessBoardViewer.test.tsx,
    services/dashboard/tests/components/EvalBar.test.tsx,
    services/dashboard/tests/components/TopNav.test.tsx
  </files>
  <read_first>
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pitfall 1: react-chessboard v5 options Prop Breaking Change"
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pattern 9: Live Games Polling" (EvalBar reference code)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pattern 10: Chessboard Replay via react-chessboard v5 (options prop)"
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Open Question 1" — ChessBoardViewer wrapper strategy
    - .planning/phases/05-api-dashboard/05-CONTEXT.md §D-07 — nav structure "Live | Games | Standings | Cross-table"
    - services/dashboard/node_modules/react-chessboard/dist/index.d.ts — inspect ACTUAL exported types before writing the wrapper (verify the `options` prop field names at runtime)
  </read_first>
  <behavior>
    - Test 1 (ChessBoardViewer): renders without throwing when passed `fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"` (starting FEN). The DOM contains a `<div>` tree (react-chessboard renders piece images — assert on container presence, not specific piece markers, to avoid tight coupling to v5 internals).
    - Test 2 (ChessBoardViewer): accepts `readOnly={true}` and passes `allowDragging: false` to the underlying `<Chessboard options={...} />`
    - Test 3 (EvalBar): `<EvalBar evalCp={null} />` renders a neutral gray bar (class contains "bg-gray")
    - Test 4 (EvalBar): `<EvalBar evalCp={400} />` renders with the white fill at 75% width (clamp range ±800: (400+800)/1600 = 0.75 → "75%")
    - Test 5 (EvalBar): `<EvalBar evalCp={-800} />` clamps to 0% white
    - Test 6 (TopNav): renders 4 nav links with text "Live", "Games", "Standings", "Cross-table" — each as a `<a>` or `NavLink` pointing to `/live`, `/games`, `/standings`, `/cross-table`
    - Test 7 (TopNav): the "Live" link has an `aria-current` attribute of "page" when the route matches `/live` (NavLink default)
  </behavior>
  <action>
    **Step A: Inspect react-chessboard v5 exports.**

    Run `cat services/dashboard/node_modules/react-chessboard/dist/index.d.ts | head -80` to see the actual TypeScript signatures for `Chessboard` and `ChessboardOptions`. Write down the option field names. Common v5 fields (confirmed from GitHub README): `position` (FEN string). Likely names for "read-only" mode based on the naming convention and Storybook: `allowDragging`, `showNotation`, `boardOrientation`, `id`. If the actual type file uses different names (e.g. `arePiecesDraggable` from v4 still present), use what the type declaration shows.

    **Step B: Create `services/dashboard/src/components/ChessBoardViewer.tsx`** — thin wrapper hiding the v5 options prop shape:
    ```tsx
    /**
     * ChessBoardViewer — isolates react-chessboard v5 from the rest of the app.
     *
     * PITFALL 1: react-chessboard v5 uses a single `options` prop. Do NOT
     * write <Chessboard position={fen} />. Always: <Chessboard options={{...}} />.
     * This wrapper is the single place the rest of the codebase touches
     * react-chessboard — if v5 field names change in a minor update, only
     * this file needs editing.
     */
    import { Chessboard } from 'react-chessboard'

    export interface ChessBoardViewerProps {
      fen: string
      readOnly?: boolean
      orientation?: 'white' | 'black'
      id?: string
    }

    export function ChessBoardViewer({
      fen,
      readOnly = true,
      orientation = 'white',
      id,
    }: ChessBoardViewerProps) {
      const options = {
        position: fen,
        allowDragging: !readOnly,
        showNotation: true,
        boardOrientation: orientation,
        ...(id ? { id } : {}),
      }
      // The `as any` cast isolates any v5 option field-name drift to this
      // single wrapper. If the real v5 field is `arePiecesDraggable` instead
      // of `allowDragging`, change it here only.
      return <Chessboard options={options as any} />
    }
    ```
    If inspection of `node_modules/react-chessboard/dist/index.d.ts` reveals different field names (e.g. `arePiecesDraggable`, `draggable`, `interactive`), use those instead and remove the `as any` cast. The acceptance criterion is that the wrapper builds successfully, the test renders it without runtime error, and the `options` prop pattern is used (not individual top-level props).

    **Step C: Create `services/dashboard/src/components/EvalBar.tsx`** (RESEARCH.md Pattern 9):
    ```tsx
    /**
     * EvalBar — CSS gradient driven by eval_cp, clamped to ±800 cp.
     * Pure presentational; no dependencies.
     */
    export interface EvalBarProps {
      evalCp: number | null
    }

    export function EvalBar({ evalCp }: EvalBarProps) {
      if (evalCp === null || evalCp === undefined) {
        return <div data-testid="eval-bar-neutral" className="w-full h-2 bg-gray-300" />
      }
      const clamped = Math.max(-800, Math.min(800, evalCp))
      const whitePct = ((clamped + 800) / 1600) * 100
      return (
        <div data-testid="eval-bar" className="w-full h-2 bg-black">
          <div
            data-testid="eval-bar-white"
            className="h-full bg-white transition-all duration-200"
            style={{ width: `${whitePct}%` }}
          />
        </div>
      )
    }
    ```

    **Step D: Create `services/dashboard/src/components/TopNav.tsx`** (CONTEXT.md D-07):
    ```tsx
    import { NavLink } from 'react-router-dom'

    const NAV_ITEMS = [
      { to: '/live', label: 'Live' },
      { to: '/games', label: 'Games' },
      { to: '/standings', label: 'Standings' },
      { to: '/cross-table', label: 'Cross-table' },
    ] as const

    export function TopNav() {
      return (
        <nav className="flex items-center gap-6 px-6 py-4 bg-gray-900 text-white" aria-label="Main">
          <span className="font-bold text-lg">Chess Engine Arena</span>
          <ul className="flex gap-4">
            {NAV_ITEMS.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  className={({ isActive }) =>
                    isActive ? 'text-yellow-300 font-semibold' : 'text-gray-300 hover:text-white'
                  }
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      )
    }
    ```

    **Step E: Create `services/dashboard/tests/components/ChessBoardViewer.test.tsx`:**
    ```tsx
    import { render } from '@testing-library/react'
    import { describe, it, expect } from 'vitest'

    import { ChessBoardViewer } from '../../src/components/ChessBoardViewer'

    describe('ChessBoardViewer', () => {
      it('renders with starting FEN without throwing', () => {
        const startFen = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
        const { container } = render(<ChessBoardViewer fen={startFen} />)
        expect(container.firstChild).toBeTruthy()
      })

      it('renders with a midgame FEN', () => {
        const midFen = 'r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3'
        const { container } = render(<ChessBoardViewer fen={midFen} readOnly />)
        expect(container.firstChild).toBeTruthy()
      })
    })
    ```

    **Step F: Create `services/dashboard/tests/components/EvalBar.test.tsx`:**
    ```tsx
    import { render, screen } from '@testing-library/react'
    import { describe, it, expect } from 'vitest'

    import { EvalBar } from '../../src/components/EvalBar'

    describe('EvalBar', () => {
      it('renders neutral bar when eval is null', () => {
        render(<EvalBar evalCp={null} />)
        expect(screen.getByTestId('eval-bar-neutral')).toBeInTheDocument()
      })

      it('renders 75% white width for eval_cp=400', () => {
        render(<EvalBar evalCp={400} />)
        const whiteDiv = screen.getByTestId('eval-bar-white')
        expect(whiteDiv.style.width).toBe('75%')
      })

      it('clamps eval_cp=-800 to 0% white width', () => {
        render(<EvalBar evalCp={-800} />)
        const whiteDiv = screen.getByTestId('eval-bar-white')
        expect(whiteDiv.style.width).toBe('0%')
      })

      it('clamps eval_cp=1500 to 100% white width (max)', () => {
        render(<EvalBar evalCp={1500} />)
        const whiteDiv = screen.getByTestId('eval-bar-white')
        expect(whiteDiv.style.width).toBe('100%')
      })
    })
    ```

    **Step G: Create `services/dashboard/tests/components/TopNav.test.tsx`:**
    ```tsx
    import { render, screen } from '@testing-library/react'
    import { MemoryRouter } from 'react-router-dom'
    import { describe, it, expect } from 'vitest'

    import { TopNav } from '../../src/components/TopNav'

    function renderAt(path: string) {
      return render(
        <MemoryRouter initialEntries={[path]}>
          <TopNav />
        </MemoryRouter>
      )
    }

    describe('TopNav', () => {
      it('renders all four nav links', () => {
        renderAt('/live')
        expect(screen.getByRole('link', { name: 'Live' })).toHaveAttribute('href', '/live')
        expect(screen.getByRole('link', { name: 'Games' })).toHaveAttribute('href', '/games')
        expect(screen.getByRole('link', { name: 'Standings' })).toHaveAttribute('href', '/standings')
        expect(screen.getByRole('link', { name: 'Cross-table' })).toHaveAttribute('href', '/cross-table')
      })

      it('marks active link with aria-current=page when on /live', () => {
        renderAt('/live')
        expect(screen.getByRole('link', { name: 'Live' })).toHaveAttribute('aria-current', 'page')
      })

      it('marks active link with aria-current=page when on /games', () => {
        renderAt('/games')
        expect(screen.getByRole('link', { name: 'Games' })).toHaveAttribute('aria-current', 'page')
      })
    })
    ```

    Run `cd services/dashboard && npm run test -- --run`. All 9 tests (2 ChessBoardViewer + 4 EvalBar + 3 TopNav) must pass.
  </action>
  <verify>
    <automated>cd services/dashboard && npm run test -- --run 2>&1 | tail -20; grep -c "options=" services/dashboard/src/components/ChessBoardViewer.tsx; grep -c "react-chessboard" services/dashboard/src/components/ChessBoardViewer.tsx; grep -c "NavLink" services/dashboard/src/components/TopNav.tsx</automated>
  </verify>
  <acceptance_criteria>
    - `services/dashboard/src/components/ChessBoardViewer.tsx` uses `<Chessboard options={...} />` (Pitfall 1) — single `options` prop, no v4-style individual props
    - `services/dashboard/src/components/EvalBar.tsx` accepts `evalCp: number | null` and renders gray bar for null
    - `services/dashboard/src/components/TopNav.tsx` uses `NavLink` from `react-router-dom` and renders exactly 4 links with labels "Live", "Games", "Standings", "Cross-table"
    - `services/dashboard/src/components/TopNav.tsx` nav hrefs are `/live`, `/games`, `/standings`, `/cross-table` (not `/crosstable`, not `/standing`)
    - `cd services/dashboard && npm run test -- --run` exits 0 with 9 tests passing
    - The 2 ChessBoardViewer tests render without throwing (confirms Pitfall 1 correct usage at runtime)
  </acceptance_criteria>
  <done>Three foundational components shipped with test coverage. Pitfall 1 (react-chessboard v5 options prop) is isolated inside ChessBoardViewer.tsx and runtime-verified. EvalBar math (clamp ±800, width %) verified. TopNav href paths match the router scheme (Task 3).</done>
</task>

<task type="auto">
  <name>Task 3: Router shell + API client + types + placeholder pages</name>
  <files>
    services/dashboard/src/router.tsx,
    services/dashboard/src/App.tsx,
    services/dashboard/src/types/api.ts,
    services/dashboard/src/api/client.ts,
    services/dashboard/src/api/games.ts,
    services/dashboard/src/api/standings.ts,
    services/dashboard/src/api/crossTable.ts,
    services/dashboard/src/api/liveGames.ts,
    services/dashboard/src/pages/PlaceholderPage.tsx,
    services/dashboard/src/components/Pagination.tsx
  </files>
  <read_first>
    - services/dashboard/src/main.tsx (needs ./router export)
    - services/dashboard/src/components/TopNav.tsx (used in App.tsx layout)
    - .planning/phases/05-api-dashboard/05-CONTEXT.md §D-06 (5 routes), §D-03a (single origin /api/v1/*)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Recommended Project Structure" (dashboard tree)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pattern 9: Live Games Polling via TanStack Query v5"
  </read_first>
  <action>
    **Step A: Create `services/dashboard/src/types/api.ts`** — mirror the api service Pydantic models verbatim. Copy the `<interfaces>` block from this plan's context section into the file.

    **Step B: Create `services/dashboard/src/api/client.ts`:**
    ```typescript
    /**
     * Minimal fetch wrapper with /api/v1 base URL and JSON error handling.
     * Single origin via Istio HTTPRoute (D-03a).
     */

    export class ApiError extends Error {
      constructor(public status: number, message: string) {
        super(message)
        this.name = 'ApiError'
      }
    }

    export async function apiGet<T>(path: string, searchParams?: Record<string, string | number | undefined>): Promise<T> {
      let url = `/api/v1${path}`
      if (searchParams) {
        const params = new URLSearchParams()
        for (const [k, v] of Object.entries(searchParams)) {
          if (v !== undefined && v !== null && v !== '') {
            params.append(k, String(v))
          }
        }
        const qs = params.toString()
        if (qs) url += `?${qs}`
      }
      const res = await fetch(url)
      if (!res.ok) {
        throw new ApiError(res.status, `GET ${url} failed: ${res.status}`)
      }
      return (await res.json()) as T
    }
    ```

    **Step C: Create `services/dashboard/src/api/games.ts`:**
    ```typescript
    import { useQuery } from '@tanstack/react-query'

    import type { GameDetail, PaginatedGames } from '../types/api'
    import { apiGet } from './client'

    export interface GamesListFilters {
      engine?: string
      date_from?: string
      date_to?: string
      opening_eco?: string
      result?: string
      offset?: number
      limit?: number
    }

    export function useGames(filters: GamesListFilters = {}) {
      return useQuery<PaginatedGames>({
        queryKey: ['games', filters],
        queryFn: () => apiGet<PaginatedGames>('/games', filters as Record<string, string | number | undefined>),
      })
    }

    export function useGame(id: string | undefined) {
      return useQuery<GameDetail>({
        queryKey: ['game', id],
        queryFn: () => apiGet<GameDetail>(`/games/${id}`),
        enabled: !!id,
      })
    }

    export function gamePgnUrl(id: string): string {
      return `/api/v1/games/${id}/pgn`
    }

    export function bulkPgnExportUrl(filters: GamesListFilters = {}): string {
      const params = new URLSearchParams()
      for (const [k, v] of Object.entries(filters)) {
        if (v !== undefined && v !== null && v !== '') params.append(k, String(v))
      }
      const qs = params.toString()
      return `/api/v1/games/export.pgn${qs ? `?${qs}` : ''}`
    }
    ```

    **Step D: Create `services/dashboard/src/api/standings.ts`:**
    ```typescript
    import { useQuery } from '@tanstack/react-query'

    import type { StandingsRow } from '../types/api'
    import { apiGet } from './client'

    export function useStandings() {
      return useQuery<StandingsRow[]>({
        queryKey: ['standings'],
        queryFn: () => apiGet<StandingsRow[]>('/standings'),
        staleTime: 30_000,
      })
    }
    ```

    **Step E: Create `services/dashboard/src/api/crossTable.ts`:**
    ```typescript
    import { useQuery } from '@tanstack/react-query'

    import type { CrossTableRow } from '../types/api'
    import { apiGet } from './client'

    export function useCrossTable() {
      return useQuery<CrossTableRow[]>({
        queryKey: ['cross-table'],
        queryFn: () => apiGet<CrossTableRow[]>('/cross-table'),
        staleTime: 30_000,
      })
    }
    ```

    **Step F: Create `services/dashboard/src/api/liveGames.ts`** (RESEARCH.md Pattern 9, Pitfall 5):
    ```typescript
    import { useQuery } from '@tanstack/react-query'

    import type { LiveGame } from '../types/api'
    import { apiGet } from './client'

    export const LIVE_POLL_INTERVAL_MS = 1500  // CONTEXT.md D-04 default

    export function useLiveGames() {
      return useQuery<LiveGame[]>({
        queryKey: ['live-games'],
        queryFn: () => apiGet<LiveGame[]>('/live-games'),
        refetchInterval: LIVE_POLL_INTERVAL_MS,
        refetchIntervalInBackground: false,  // auto-pause on hidden tab (Pitfall 5 guard)
        staleTime: 0,
        refetchOnMount: 'always',
        placeholderData: (prev) => prev,  // avoid flicker during refetch
      })
    }
    ```

    **Step G: Create `services/dashboard/src/pages/PlaceholderPage.tsx`:**
    ```tsx
    /**
     * Placeholder page — replaced by real page components in plan 05-04.
     * Exists so the router can mount 5 routes in Wave 1 and 05-04 can run
     * tests against the router shell without needing real data hooks.
     */
    export function PlaceholderPage({ title }: { title: string }) {
      return (
        <div className="p-6">
          <h1 className="text-2xl font-bold">{title}</h1>
          <p className="text-gray-600 mt-2">This page will be implemented in plan 05-04.</p>
        </div>
      )
    }
    ```

    **Step H: Create `services/dashboard/src/components/Pagination.tsx`:**
    ```tsx
    /**
     * Simple offset/limit pagination controls used by GamesListPage in 05-04.
     * Kept here in the scaffold plan so 05-04 can focus on page wiring.
     */
    export interface PaginationProps {
      offset: number
      limit: number
      total: number
      onOffsetChange: (newOffset: number) => void
    }

    export function Pagination({ offset, limit, total, onOffsetChange }: PaginationProps) {
      const currentPage = Math.floor(offset / limit) + 1
      const totalPages = Math.max(1, Math.ceil(total / limit))
      const canPrev = offset > 0
      const canNext = offset + limit < total

      return (
        <div className="flex items-center gap-4 mt-4">
          <button
            type="button"
            disabled={!canPrev}
            onClick={() => onOffsetChange(Math.max(0, offset - limit))}
            className="px-3 py-1 border rounded disabled:opacity-40"
          >
            Prev
          </button>
          <span className="text-sm text-gray-600">
            Page {currentPage} of {totalPages} ({total} total)
          </span>
          <button
            type="button"
            disabled={!canNext}
            onClick={() => onOffsetChange(offset + limit)}
            className="px-3 py-1 border rounded disabled:opacity-40"
          >
            Next
          </button>
        </div>
      )
    }
    ```

    **Step I: Create `services/dashboard/src/App.tsx`** (shared layout with TopNav + Outlet):
    ```tsx
    import { Outlet } from 'react-router-dom'

    import { TopNav } from './components/TopNav'

    export function App() {
      return (
        <div className="min-h-screen bg-gray-50">
          <TopNav />
          <main>
            <Outlet />
          </main>
        </div>
      )
    }
    ```

    **Step J: Create `services/dashboard/src/router.tsx`** — 5 placeholder routes with App as layout, `/live` as default (`index: true`):
    ```tsx
    import { createBrowserRouter, Navigate } from 'react-router-dom'

    import { App } from './App'
    import { PlaceholderPage } from './pages/PlaceholderPage'

    export const router = createBrowserRouter([
      {
        path: '/',
        element: <App />,
        children: [
          { index: true, element: <Navigate to="/live" replace /> },
          { path: 'live', element: <PlaceholderPage title="Live Games" /> },
          { path: 'games', element: <PlaceholderPage title="Games" /> },
          { path: 'games/:id', element: <PlaceholderPage title="Game Detail" /> },
          { path: 'standings', element: <PlaceholderPage title="Standings" /> },
          { path: 'cross-table', element: <PlaceholderPage title="Cross-table" /> },
          { path: '*', element: <PlaceholderPage title="Not Found" /> },
        ],
      },
    ])
    ```

    Run `cd services/dashboard && npm run build`. The build must succeed now that `./router` exists. Then run `npm run test -- --run` — all 9 tests from Task 2 still pass.
  </action>
  <verify>
    <automated>cd services/dashboard && npm run build 2>&1 | tail -15; cd services/dashboard && npm run test -- --run 2>&1 | tail -10; grep -c "createBrowserRouter" services/dashboard/src/router.tsx; grep -c "/live" services/dashboard/src/router.tsx; grep -c "/api/v1" services/dashboard/src/api/client.ts; grep -c "refetchInterval" services/dashboard/src/api/liveGames.ts</automated>
  </verify>
  <acceptance_criteria>
    - `services/dashboard/src/router.tsx` uses `createBrowserRouter` and defines at least 5 child routes: `live`, `games`, `games/:id`, `standings`, `cross-table`
    - `services/dashboard/src/router.tsx` has an index redirect to `/live` (default landing per D-07)
    - `services/dashboard/src/api/client.ts` contains the literal string `/api/v1` (single origin per D-03a)
    - `services/dashboard/src/api/liveGames.ts` contains `refetchInterval: LIVE_POLL_INTERVAL_MS` and `refetchIntervalInBackground: false`
    - `services/dashboard/src/types/api.ts` exports `LiveGame`, `GameSummary`, `GameDetail`, `PaginatedGames`, `StandingsRow`, `CrossTableRow`, `OpeningStatsRow`
    - `services/dashboard/src/App.tsx` renders `<TopNav />` + `<Outlet />`
    - `cd services/dashboard && npm run build` exits 0 (TypeScript compiles cleanly, Vite produces `dist/`)
    - `cd services/dashboard && npm run test -- --run` exits 0 (9 tests still pass)
    - `services/dashboard/dist/index.html` exists after build
  </acceptance_criteria>
  <done>Router shell with 5 placeholder routes + default redirect. Full api client hook layer (useGames, useGame, useStandings, useCrossTable, useLiveGames) + TypeScript types mirroring api schemas. Build succeeds, tests pass. 05-04 can now focus purely on page components with no setup work.</done>
</task>

</tasks>

<verification>
```bash
cd services/dashboard && npm install
cd services/dashboard && npm run build      # dist/ created
cd services/dashboard && npm run test -- --run    # 9 tests pass

# Sanity checks
grep -c "5.10.0" services/dashboard/package.json                  # 1 (react-chessboard exact)
grep -c "@tailwindcss/vite" services/dashboard/vite.config.ts     # 1
grep -c "createBrowserRouter" services/dashboard/src/router.tsx   # 1
grep -c "options=" services/dashboard/src/components/ChessBoardViewer.tsx  # >= 1
test ! -f services/dashboard/tailwind.config.js && echo "pitfall6_ok"  # must not exist
```
</verification>

<success_criteria>
- Dashboard project scaffolded with Vite 6 + React 19.2 + TypeScript 5 + Tailwind 4
- `npm install` + `npm run build` + `npm run test -- --run` all succeed
- react-chessboard 5.10.0 isolated inside `ChessBoardViewer.tsx` with `options` prop (Pitfall 1)
- Tailwind 4 via @tailwindcss/vite plugin only (no `tailwind.config.js`, Pitfall 6)
- Router shell with 5 routes + default redirect to `/live` (D-07)
- Full api hook layer exposes `useGames`, `useGame`, `useStandings`, `useCrossTable`, `useLiveGames`
- `useLiveGames` polls at 1500ms with `refetchIntervalInBackground: false` (D-04, Pitfall 5)
- 9 Vitest component tests pass (ChessBoardViewer 2 + EvalBar 4 + TopNav 3)
- TypeScript types mirror api Pydantic schemas exactly
</success_criteria>

<output>
Create `.planning/phases/05-api-dashboard/05-03-SUMMARY.md` documenting:
- npm deps installed + exact versions (verify `vitest` + `vite` combo worked)
- Pitfall 1 verification: react-chessboard imported ONLY in ChessBoardViewer.tsx
- Pitfall 6 verification: no tailwind.config.js, no postcss.config.js
- Component test count and any flakes
- Any deviations from RESEARCH.md Patterns 9/10
</output>
