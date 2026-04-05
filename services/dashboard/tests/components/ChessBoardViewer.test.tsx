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
