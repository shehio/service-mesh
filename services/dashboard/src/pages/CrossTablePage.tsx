import { useCrossTable } from '../api/crossTable'
import type { CrossTableRow } from '../types/api'

export function CrossTablePage() {
  const { data, isPending, isError } = useCrossTable()

  if (isPending)
    return (
      <div className="p-6" data-testid="cross-loading">
        Loading...
      </div>
    )
  if (isError)
    return (
      <div className="p-6 text-red-600" data-testid="cross-error">
        Failed to load.
      </div>
    )

  const rows: CrossTableRow[] = data ?? []
  const engines = Array.from(new Set(rows.flatMap((r) => [r.white, r.black]))).sort()

  // Build a lookup map keyed by "white|black"
  const cellMap = new Map<string, CrossTableRow>()
  for (const r of rows) {
    cellMap.set(`${r.white}|${r.black}`, r)
  }

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">Cross-table</h1>
      <p className="text-sm text-gray-600 mb-2">
        Rows = white, columns = black. Cell shows W-D-L (from white's perspective).
      </p>
      <div className="overflow-x-auto">
        <table className="min-w-full bg-white border" data-testid="cross-table">
          <thead>
            <tr className="bg-gray-100">
              <th className="px-3 py-2 text-left">vs</th>
              {engines.map((e) => (
                <th
                  key={e}
                  className="px-3 py-2 text-center"
                  data-testid={`cross-col-${e}`}
                >
                  {e}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {engines.map((white) => (
              <tr key={white} className="border-t">
                <th
                  className="px-3 py-2 text-left bg-gray-50"
                  data-testid={`cross-row-${white}`}
                >
                  {white}
                </th>
                {engines.map((black) => {
                  const cellKey = `${white}-${black}`
                  if (white === black) {
                    return (
                      <td
                        key={black}
                        className="px-3 py-2 text-center text-gray-400"
                        data-testid={`cross-cell-${cellKey}`}
                      >
                        —
                      </td>
                    )
                  }
                  const cell = cellMap.get(`${white}|${black}`)
                  if (!cell) {
                    return (
                      <td
                        key={black}
                        className="px-3 py-2 text-center text-gray-300"
                        data-testid={`cross-cell-${cellKey}`}
                      >
                        —
                      </td>
                    )
                  }
                  return (
                    <td
                      key={black}
                      className="px-3 py-2 text-center text-sm"
                      data-testid={`cross-cell-${cellKey}`}
                    >
                      {cell.wins}-{cell.draws}-{cell.losses}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
