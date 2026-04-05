import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, it, expect, vi, beforeEach } from 'vitest'

import type { GameDetail } from '../../src/types/api'

const mockUseGame = vi.fn()
vi.mock('../../src/api/games', async () => {
  const actual = await vi.importActual<typeof import('../../src/api/games')>(
    '../../src/api/games',
  )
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
      move_number: 1,
      color: 'white',
      move_uci: 'e2e4',
      move_san: 'e4',
      fen_after: 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1',
      eval_cp: 20,
      depth: 12,
      time_ms: 100,
    },
    {
      move_number: 1,
      color: 'black',
      move_uci: 'e7e5',
      move_san: 'e5',
      fen_after: 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2',
      eval_cp: 0,
      depth: 12,
      time_ms: 110,
    },
  ],
}

function renderWithRouter() {
  return render(
    <MemoryRouter initialEntries={['/games/abc-123']}>
      <Routes>
        <Route path="/games/:id" element={<GameDetailPage />} />
      </Routes>
    </MemoryRouter>,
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
    expect(screen.getByTestId('pgn-download-link')).toHaveAttribute(
      'href',
      '/api/v1/games/abc-123/pgn',
    )
  })

  it('renders loading state', () => {
    mockUseGame.mockReturnValue({ data: undefined, isPending: true, isError: false })
    renderWithRouter()
    expect(screen.getByTestId('game-loading')).toBeInTheDocument()
  })
})
