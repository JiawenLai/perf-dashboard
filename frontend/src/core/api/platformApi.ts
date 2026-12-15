import { requestJson } from '@/core/api/httpClient'
import type { HealthResponse, PlatformInfoResponse } from '@/shared/types/platform'

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health', { signal })
}

export function fetchPlatformInfo(signal?: AbortSignal): Promise<PlatformInfoResponse> {
  return requestJson<PlatformInfoResponse>('/platform/info', { signal })
}
