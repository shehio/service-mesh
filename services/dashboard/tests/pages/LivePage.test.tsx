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
        game_id: 'g-1',
        white: 'stockfish',
        black: 'lc0',
        fen: 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1',
        last_move_uci: 'e2e4',
        last_move_san: 'e4',
        move_number: 1,
        last_eval_cp: 20,
        started_at: '2026-04-05T12:00:00+00:00',
      },
      {
        game_id: 'g-2',
        white: 'ethereal',
        black: 'arasan',
        fen: 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1',
        last_move_uci: 'd2d4',
        last_move_san: 'd4',
        move_number: 1,
        last_eval_cp: -10,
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
