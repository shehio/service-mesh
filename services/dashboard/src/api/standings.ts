import { useQuery } from '@tanstack/react-query'

import type { StandingsRow } from '../types/api'
import { apiGet } from './client'

export function useStandings() {
  return useQuery<StandingsRow[]>({
    queryKey: ['standings'],
    queryFn: () => apiGet<StandingsRow[]>('/standings'),
    staleTime: 30_000,
  })
}
