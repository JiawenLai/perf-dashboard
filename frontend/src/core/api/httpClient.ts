export const API_V1_BASE = '/api/v1'

export class ApiError extends Error {
  readonly status: number
  readonly detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export type HeaderProvider = () => Record<string, string>

const headerProviders: HeaderProvider[] = []

/**
 * Register a global header provider (e.g. Auth Bearer token or X-Project-Id)
 * without modifying individual module API clients.
 */
export function registerHeaderProvider(provider: HeaderProvider): void {
  headerProviders.push(provider)
}

function buildHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra)
  for (const provider of headerProviders) {
    for (const [key, value] of Object.entries(provider())) {
      if (value && !headers.has(key)) {
        headers.set(key, value)
      }
    }
  }
  return headers
}

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const url = path.startsWith('http') || path.startsWith('/api') ? path : `${API_V1_BASE}${path}`
  const res = await fetch(url, {
    ...init,
    headers: buildHeaders(init?.headers),
  })

  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = (await res.json()) as { detail?: string }
      if (body.detail) detail = body.detail
    } catch {
      // Keep fallback status text
    }
    throw new ApiError(res.status, detail)
  }

  return (await res.json()) as T
}
