import { useQuery } from '@tanstack/react-query'

import type { CrossTableRow } from '../types/api'
import { apiGet } from './client'

export function useCrossTable() {
  return useQuery<CrossTableRow[]>({
    queryKey: ['cross-table'],
    queryFn: () => apiGet<CrossTableRow[]>('/cross-table'),
    staleTime: 30_000,
  })
}
