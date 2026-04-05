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
  beforeEach(() => {
    mockUseCrossTable.mockReset()
  })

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
