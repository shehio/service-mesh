import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, it, expect, vi, beforeEach } from 'vitest'

import type { PaginatedGames } from '../../src/types/api'

const mockUseGames = vi.fn()
vi.mock('../../src/api/games', async () => {
  const actual = await vi.importActual<typeof import('../../src/api/games')>(
    '../../src/api/games',
  )
  return {
    ...actual,
    useGames: () => mockUseGames(),
    bulkPgnExportUrl: () => '/api/v1/games/export.pgn',
  }
})

const { GamesListPage } = await import('../../src/pages/GamesListPage')

const samplePage: PaginatedGames = {
  total: 3,
  offset: 0,
  limit: 25,
  items: [
    {
      id: '1',
      white: 'stockfish',
      black: 'lc0',
      result: '1-0',
      termination: 'checkmate',
      move_count: 40,
      opening_eco: 'C20',
      started_at: '2026-04-05T12:00:00+00:00',
      completed_at: '2026-04-05T12:05:00+00:00',
    },
    {
      id: '2',
      white: 'lc0',
      black: 'ethereal',
      result: '1/2-1/2',
      termination: 'stalemate',
      move_count: 60,
      opening_eco: 'B20',
      started_at: '2026-04-05T12:06:00+00:00',
      completed_at: '2026-04-05T12:11:00+00:00',
    },
    {
      id: '3',
      white: 'arasan',
      black: 'stockfish',
      result: '0-1',
      termination: 'resign_adjudication',
      move_count: 35,
      opening_eco: 'E00',
      started_at: '2026-04-05T12:12:00+00:00',
      completed_at: '2026-04-05T12:17:00+00:00',
    },
  ],
}

describe('GamesListPage', () => {
  beforeEach(() => {
    mockUseGames.mockReset()
  })

  it('renders a row for each game and a bulk PGN link', () => {
    mockUseGames.mockReturnValue({ data: samplePage, isPending: false, isError: false })
    render(
      <MemoryRouter>
        <GamesListPage />
      </MemoryRouter>,
    )
    const rows = screen.getByTestId('games-table').querySelectorAll('tbody tr')
    expect(rows.length).toBe(3)
    expect(screen.getByTestId('bulk-pgn-link')).toHaveAttribute(
      'href',
      '/api/v1/games/export.pgn',
    )
  })

  it('renders loading state', () => {
    mockUseGames.mockReturnValue({ data: undefined, isPending: true, isError: false })
    render(
      <MemoryRouter>
        <GamesListPage />
      </MemoryRouter>,
    )
    expect(screen.getByTestId('games-loading')).toBeInTheDocument()
  })
})
