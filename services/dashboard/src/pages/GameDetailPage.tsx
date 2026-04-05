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

  if (isPending)
    return (
      <div className="p-6" data-testid="game-loading">
        Loading game...
      </div>
    )
  if (isError || !game)
    return (
      <div className="p-6 text-red-600" data-testid="game-error">
        Failed to load game.
      </div>
    )

  const moves = game.moves
  const currentFen =
    currentPly < 0 ? STARTING_FEN : moves[currentPly]?.fen_after ?? STARTING_FEN

  return (
    <div className="p-6 grid grid-cols-1 lg:grid-cols-[1fr_1fr] gap-6">
      <div>
        <h1 className="text-2xl font-bold mb-2" data-testid="game-title">
          {game.white} vs {game.black}
        </h1>
        <div className="text-sm text-gray-600 mb-4">
          Result: <span className="font-semibold">{game.result}</span> · Termination:{' '}
          {game.termination} · ECO: {game.opening_eco ?? '—'}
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
        <ol
          className="text-sm space-y-1 max-h-96 overflow-y-auto"
          data-testid="move-list"
        >
          {moves.map((m, idx) => (
            <li
              key={idx}
              className={`cursor-pointer px-2 py-0.5 rounded ${
                idx === currentPly ? 'bg-yellow-100' : 'hover:bg-gray-100'
              }`}
              onClick={() => setCurrentPly(idx)}
              data-testid={`move-${idx}`}
            >
              {m.move_number}.{m.color === 'black' ? '..' : ''} {m.move_san}
              {m.eval_cp !== null && m.eval_cp !== undefined && (
                <span className="text-xs text-gray-500 ml-2">
                  ({(m.eval_cp / 100).toFixed(2)})
                </span>
              )}
            </li>
          ))}
        </ol>
      </div>
    </div>
  )
}
