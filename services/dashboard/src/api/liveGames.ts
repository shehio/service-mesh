import { useQuery } from '@tanstack/react-query'

import type { LiveGame } from '../types/api'
import { apiGet } from './client'

export const LIVE_POLL_INTERVAL_MS = 1500 // CONTEXT.md D-04 default

export function useLiveGames() {
  return useQuery<LiveGame[]>({
    queryKey: ['live-games'],
    queryFn: () => apiGet<LiveGame[]>('/live-games'),
    refetchInterval: LIVE_POLL_INTERVAL_MS,
    refetchIntervalInBackground: false, // auto-pause on hidden tab (Pitfall 5 guard)
    staleTime: 0,
    refetchOnMount: 'always',
    placeholderData: (prev) => prev, // avoid flicker during refetch
  })
}
