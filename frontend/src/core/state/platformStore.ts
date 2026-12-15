import { readonly, shallowRef } from 'vue'
import { fetchHealth, fetchPlatformInfo } from '@/core/api/platformApi'
import type { HealthResponse, PlatformInfoResponse } from '@/shared/types/platform'

const health = shallowRef<HealthResponse | null>(null)
const platformInfo = shallowRef<PlatformInfoResponse | null>(null)
const loading = shallowRef(false)
const sidebarCollapsed = shallowRef(false)

async function refreshPlatformState(): Promise<void> {
  loading.value = true
  try {
    const [healthResult, infoResult] = await Promise.allSettled([
      fetchHealth(),
      fetchPlatformInfo(),
    ])
    health.value = healthResult.status === 'fulfilled' ? healthResult.value : null
    platformInfo.value = infoResult.status === 'fulfilled' ? infoResult.value : null
  } finally {
    loading.value = false
  }
}

function toggleSidebar(): void {
  sidebarCollapsed.value = !sidebarCollapsed.value
}

export function usePlatformStore() {
  return {
    health: readonly(health),
    platformInfo: readonly(platformInfo),
    loading: readonly(loading),
    sidebarCollapsed: readonly(sidebarCollapsed),
    refreshPlatformState,
    toggleSidebar,
  }
}
