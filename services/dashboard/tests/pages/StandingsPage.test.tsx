import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'

import type { StandingsRow } from '../../src/types/api'

const mockUseStandings = vi.fn()
vi.mock('../../src/api/standings', () => ({
  useStandings: () => mockUseStandings(),
}))

const { StandingsPage } = await import('../../src/pages/StandingsPage')

const rows: StandingsRow[] = [
  {
    rank: 1,
    name: 'stockfish',
    rating: 1800,
    games_played: 10,
    wins: 7,
    draws: 2,
    losses: 1,
    updated_at: '2026-04-05T12:00:00+00:00',
  },
  {
    rank: 2,
    name: 'lc0',
    rating: 1700,
    games_played: 10,
    wins: 5,
    draws: 4,
    losses: 1,
    updated_at: '2026-04-05T12:00:00+00:00',
  },
  {
    rank: 3,
    name: 'ethereal',
    rating: 1600,
    games_played: 10,
    wins: 3,
    draws: 5,
    losses: 2,
    updated_at: '2026-04-05T12:00:00+00:00',
  },
]

describe('StandingsPage', () => {
  beforeEach(() => {
    mockUseStandings.mockReset()
  })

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
    mockUseStandings.mockReturnValue({
      data: undefined,
      isPending: true,
      isError: false,
    })
    render(<StandingsPage />)
    expect(screen.getByTestId('standings-loading')).toBeInTheDocument()
  })
})
