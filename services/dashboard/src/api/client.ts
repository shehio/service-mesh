/**
 * Minimal fetch wrapper with /api/v1 base URL and JSON error handling.
 * Single origin via Istio HTTPRoute (D-03a).
 */

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

export async function apiGet<T>(
  path: string,
  searchParams?: Record<string, string | number | undefined>
): Promise<T> {
  let url = `/api/v1${path}`
  if (searchParams) {
    const params = new URLSearchParams()
    for (const [k, v] of Object.entries(searchParams)) {
      if (v !== undefined && v !== null && v !== '') {
        params.append(k, String(v))
      }
    }
    const qs = params.toString()
    if (qs) url += `?${qs}`
  }
  const res = await fetch(url)
  if (!res.ok) {
    throw new ApiError(res.status, `GET ${url} failed: ${res.status}`)
  }
  return (await res.json()) as T
}
