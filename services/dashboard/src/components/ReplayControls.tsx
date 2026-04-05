export interface ReplayControlsProps {
  currentPly: number // -1 means "start position, before any moves"
  totalPlies: number // number of moves in the game
  onPlyChange: (ply: number) => void
}

export function ReplayControls({
  currentPly,
  totalPlies,
  onPlyChange,
}: ReplayControlsProps) {
  const canPrev = currentPly > -1
  const canNext = currentPly < totalPlies - 1

  return (
    <div className="flex items-center gap-2 mt-3">
      <button
        type="button"
        onClick={() => onPlyChange(-1)}
        disabled={!canPrev}
        className="px-3 py-1 border rounded disabled:opacity-40"
        aria-label="First position"
      >
        ⏮
      </button>
      <button
        type="button"
        onClick={() => onPlyChange(Math.max(-1, currentPly - 1))}
        disabled={!canPrev}
        className="px-3 py-1 border rounded disabled:opacity-40"
        aria-label="Previous move"
      >
        ◀
      </button>
      <button
        type="button"
        onClick={() => onPlyChange(Math.min(totalPlies - 1, currentPly + 1))}
        disabled={!canNext}
        className="px-3 py-1 border rounded disabled:opacity-40"
        aria-label="Next move"
      >
        ▶
      </button>
      <button
        type="button"
        onClick={() => onPlyChange(totalPlies - 1)}
        disabled={!canNext}
        className="px-3 py-1 border rounded disabled:opacity-40"
        aria-label="Last position"
      >
        ⏭
      </button>
      <span className="text-sm text-gray-600 ml-2">
        {currentPly + 1} / {totalPlies}
      </span>
    </div>
  )
}
