/**
 * Simple offset/limit pagination controls used by GamesListPage in 05-04.
 * Kept here in the scaffold plan so 05-04 can focus on page wiring.
 */
export interface PaginationProps {
  offset: number
  limit: number
  total: number
  onOffsetChange: (newOffset: number) => void
}

export function Pagination({ offset, limit, total, onOffsetChange }: PaginationProps) {
  const currentPage = Math.floor(offset / limit) + 1
  const totalPages = Math.max(1, Math.ceil(total / limit))
  const canPrev = offset > 0
  const canNext = offset + limit < total

  return (
    <div className="flex items-center gap-4 mt-4">
      <button
        type="button"
        disabled={!canPrev}
        onClick={() => onOffsetChange(Math.max(0, offset - limit))}
        className="px-3 py-1 border rounded disabled:opacity-40"
      >
        Prev
      </button>
      <span className="text-sm text-gray-600">
        Page {currentPage} of {totalPages} ({total} total)
      </span>
      <button
        type="button"
        disabled={!canNext}
        onClick={() => onOffsetChange(offset + limit)}
        className="px-3 py-1 border rounded disabled:opacity-40"
      >
        Next
      </button>
    </div>
  )
}
