import type { LiveGame } from '../types/api'
import { ChessBoardViewer } from './ChessBoardViewer'
import { EvalBar } from './EvalBar'

export interface LiveGameTileProps {
  game: LiveGame
}

export function LiveGameTile({ game }: LiveGameTileProps) {
  return (
    <div
      className="border rounded-lg p-4 bg-white shadow-sm"
      data-testid={`live-tile-${game.game_id}`}
    >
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
