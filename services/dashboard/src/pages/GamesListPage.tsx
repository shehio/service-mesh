import { useState } from 'react'
import { Link } from 'react-router-dom'

import { useGames, bulkPgnExportUrl } from '../api/games'
import type { GamesListFilters } from '../api/games'
import { Pagination } from '../components/Pagination'

export function GamesListPage() {
  const [filters, setFilters] = useState<GamesListFilters>({ offset: 0, limit: 25 })
  const { data, isPending, isError } = useGames(filters)

  if (isPending)
    return (
      <div className="p-6" data-testid="games-loading">
        Loading...
      </div>
    )
  if (isError)
    return (
      <div className="p-6 text-red-600" data-testid="games-error">
        Failed to load games.
      </div>
    )

  const list = data?.items ?? []
  const total = data?.total ?? 0

  const updateFilter = (patch: Partial<GamesListFilters>) =>
    setFilters((prev) => ({ ...prev, ...patch, offset: 0 }))

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-4">
        <h1 className="text-2xl font-bold">Games</h1>
        <a
          href={bulkPgnExportUrl(filters)}
          className="text-sm text-blue-600 hover:underline"
          data-testid="bulk-pgn-link"
        >
          Download all matching as PGN
        </a>
      </div>
      <div className="flex flex-wrap gap-3 mb-4" data-testid="games-filters">
        <input
          type="text"
          placeholder="Engine"
          value={filters.engine ?? ''}
          onChange={(e) => updateFilter({ engine: e.target.value || undefined })}
          className="px-3 py-1 border rounded"
        />
        <input
          type="text"
          placeholder="ECO"
          value={filters.opening_eco ?? ''}
          onChange={(e) => updateFilter({ opening_eco: e.target.value || undefined })}
          className="px-3 py-1 border rounded"
        />
        <select
          value={filters.result ?? ''}
          onChange={(e) => updateFilter({ result: e.target.value || undefined })}
          className="px-3 py-1 border rounded"
        >
          <option value="">Any result</option>
          <option value="1-0">1-0</option>
          <option value="0-1">0-1</option>
          <option value="1/2-1/2">1/2-1/2</option>
        </select>
        <input
          type="date"
          value={filters.date_from ?? ''}
          onChange={(e) => updateFilter({ date_from: e.target.value || undefined })}
          className="px-3 py-1 border rounded"
        />
        <input
          type="date"
          value={filters.date_to ?? ''}
          onChange={(e) => updateFilter({ date_to: e.target.value || undefined })}
          className="px-3 py-1 border rounded"
        />
      </div>
      <table className="min-w-full bg-white border" data-testid="games-table">
        <thead>
          <tr className="bg-gray-100">
            <th className="px-3 py-2 text-left">White</th>
            <th className="px-3 py-2 text-left">Black</th>
            <th className="px-3 py-2 text-left">Result</th>
            <th className="px-3 py-2 text-left">ECO</th>
            <th className="px-3 py-2 text-left">Moves</th>
            <th className="px-3 py-2 text-left">Completed</th>
          </tr>
        </thead>
        <tbody>
          {list.map((g) => (
            <tr key={g.id} className="border-t hover:bg-gray-50">
              <td className="px-3 py-2">
                <Link
                  to={`/games/${g.id}`}
                  className="text-blue-600 hover:underline"
                >
                  {g.white}
                </Link>
              </td>
              <td className="px-3 py-2">{g.black}</td>
              <td className="px-3 py-2">{g.result}</td>
              <td className="px-3 py-2">{g.opening_eco ?? '—'}</td>
              <td className="px-3 py-2">{g.move_count}</td>
              <td className="px-3 py-2 text-sm text-gray-600">
                {new Date(g.completed_at).toLocaleString()}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <Pagination
        offset={filters.offset ?? 0}
        limit={filters.limit ?? 25}
        total={total}
        onOffsetChange={(newOffset) =>
          setFilters((prev) => ({ ...prev, offset: newOffset }))
        }
      />
    </div>
  )
}
