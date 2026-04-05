import { useLiveGames } from '../api/liveGames'
import { LiveGameTile } from '../components/LiveGameTile'

export function LivePage() {
  const { data: games, isPending, isError } = useLiveGames()

  if (isPending) {
    return (
      <div className="p-6 text-gray-600" data-testid="live-loading">
        Loading live games...
      </div>
    )
  }
  if (isError) {
    return (
      <div className="p-6 text-red-600" data-testid="live-error">
        Failed to load live games.
      </div>
    )
  }

  const list = games ?? []
  if (list.length === 0) {
    return (
      <div className="p-6" data-testid="live-empty">
        <h1 className="text-2xl font-bold mb-2">Live Games</h1>
        <p className="text-gray-600">
          No active games right now. Matchmaker is between rounds.
        </p>
      </div>
    )
  }

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">
        Live Games{' '}
        <span className="text-sm font-normal text-gray-500">
          ({list.length} active)
        </span>
      </h1>
      <div
        className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"
        data-testid="live-grid"
      >
        {list.map((g) => (
          <LiveGameTile key={g.game_id} game={g} />
        ))}
      </div>
    </div>
  )
}
