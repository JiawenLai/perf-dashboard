import { requestJson } from '@/core/api/httpClient'
import type { HealthResponse, PlatformInfoResponse } from '@/shared/types/platform'

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health', { signal })
}

export function fetchPlatformInfo(signal?: AbortSignal): Promise<PlatformInfoResponse> {
  return requestJson<PlatformInfoResponse>('/platform/info', { signal })
}

export function fetchVersions(runId?: string) {
  const query = runId ? '?' + new URLSearchParams({ run_id: runId }) : ''
  return requestJson<{ versions: string[]; run_version: string | null }>(`/versions${query}`)
}

export function fetchVersionCounts(version: string, signal: AbortSignal) {
  const query = new URLSearchParams({ version })
  return requestJson<{ runs: number; benchmarks: number }>(`/versions/counts?${query}`, { signal })
}
