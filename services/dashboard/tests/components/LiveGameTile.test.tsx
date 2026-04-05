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
