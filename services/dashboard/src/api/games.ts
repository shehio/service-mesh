import { useQuery } from '@tanstack/react-query'

import type { GameDetail, PaginatedGames } from '../types/api'
import { apiGet } from './client'

export interface GamesListFilters {
  engine?: string
  date_from?: string
  date_to?: string
  opening_eco?: string
  result?: string
  offset?: number
  limit?: number
}

export function useGames(filters: GamesListFilters = {}) {
  return useQuery<PaginatedGames>({
    queryKey: ['games', filters],
    queryFn: () =>
      apiGet<PaginatedGames>('/games', filters as Record<string, string | number | undefined>),
  })
}

export function useGame(id: string | undefined) {
  return useQuery<GameDetail>({
    queryKey: ['game', id],
    queryFn: () => apiGet<GameDetail>(`/games/${id}`),
    enabled: !!id,
  })
}

export function gamePgnUrl(id: string): string {
  return `/api/v1/games/${id}/pgn`
}

export function bulkPgnExportUrl(filters: GamesListFilters = {}): string {
  const params = new URLSearchParams()
  for (const [k, v] of Object.entries(filters)) {
    if (v !== undefined && v !== null && v !== '') params.append(k, String(v))
  }
  const qs = params.toString()
  return `/api/v1/games/export.pgn${qs ? `?${qs}` : ''}`
}
