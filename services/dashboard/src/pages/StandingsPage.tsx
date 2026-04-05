import { useState } from 'react'

import { useStandings } from '../api/standings'
import type { StandingsRow } from '../types/api'

type SortKey =
  | 'rank'
  | 'name'
  | 'rating'
  | 'games_played'
  | 'wins'
  | 'draws'
  | 'losses'
type SortDir = 'asc' | 'desc'

const COLUMNS: { key: SortKey; label: string }[] = [
  { key: 'rank', label: 'Rank' },
  { key: 'name', label: 'Engine' },
  { key: 'rating', label: 'Rating' },
  { key: 'games_played', label: 'Games' },
  { key: 'wins', label: 'W' },
  { key: 'draws', label: 'D' },
  { key: 'losses', label: 'L' },
]

export function StandingsPage() {
  const { data, isPending, isError } = useStandings()
  const [sortKey, setSortKey] = useState<SortKey>('rank')
  const [sortDir, setSortDir] = useState<SortDir>('asc')

  if (isPending)
    return (
      <div className="p-6" data-testid="standings-loading">
        Loading...
      </div>
    )
  if (isError)
    return (
      <div className="p-6 text-red-600" data-testid="standings-error">
        Failed to load.
      </div>
    )

  const rows: StandingsRow[] = data ?? []
  const sorted = [...rows].sort((a, b) => {
    const av = a[sortKey]
    const bv = b[sortKey]
    if (av === bv) return 0
    const cmp = av > bv ? 1 : -1
    return sortDir === 'asc' ? cmp : -cmp
  })

  const onSort = (key: SortKey) => {
    if (key === sortKey) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortKey(key)
      setSortDir(key === 'rank' || key === 'name' ? 'asc' : 'desc')
    }
  }

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">Standings</h1>
      <table className="min-w-full bg-white border" data-testid="standings-table">
        <thead>
          <tr className="bg-gray-100">
            {COLUMNS.map((col) => (
              <th
                key={col.key}
                className="px-3 py-2 text-left cursor-pointer hover:bg-gray-200"
                onClick={() => onSort(col.key)}
                data-testid={`standings-col-${col.key}`}
              >
                {col.label}
                {sortKey === col.key && (sortDir === 'asc' ? ' ▲' : ' ▼')}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row) => (
            <tr
              key={row.name}
              className="border-t"
              data-testid={`standings-row-${row.name}`}
            >
              <td className="px-3 py-2">{row.rank}</td>
              <td className="px-3 py-2 font-semibold">{row.name}</td>
              <td className="px-3 py-2">{row.rating}</td>
              <td className="px-3 py-2">{row.games_played}</td>
              <td className="px-3 py-2">{row.wins}</td>
              <td className="px-3 py-2">{row.draws}</td>
              <td className="px-3 py-2">{row.losses}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
