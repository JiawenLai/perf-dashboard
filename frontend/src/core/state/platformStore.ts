import { readonly, shallowRef } from 'vue'
import { fetchHealth, fetchPlatformInfo, fetchVersions } from '@/core/api/platformApi'
import type { HealthResponse, PlatformInfoResponse } from '@/shared/types/platform'

export type ThemeMode = 'light' | 'dark'

const THEME_STORAGE_KEY = 'perf-platform-theme'
const SIDEBAR_STORAGE_KEY = 'perf-platform-sidebar-collapsed'

function readInitialTheme(): ThemeMode {
  if (typeof window === 'undefined') return 'light'
  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY)
    return saved === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

function readInitialSidebar(): boolean {
  if (typeof window === 'undefined') return false
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

function applyThemeToDom(mode: ThemeMode): void {
  if (typeof document === 'undefined') return
  document.documentElement.setAttribute('data-theme', mode)
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) {
    meta.setAttribute('content', mode === 'dark' ? '#0b0e14' : '#f4f4f5')
  }
}

const health = shallowRef<HealthResponse | null>(null)
const platformInfo = shallowRef<PlatformInfoResponse | null>(null)
const loading = shallowRef(false)
const theme = shallowRef<ThemeMode>(readInitialTheme())
const sidebarCollapsed = shallowRef<boolean>(readInitialSidebar())

applyThemeToDom(theme.value)

let pendingHealth: Promise<void> | null = null

function refreshHealth(): Promise<void> {
  if (!pendingHealth) {
    pendingHealth = fetchHealth()
      .then(result => { health.value = result })
      .catch(() => { health.value = null })
      .finally(() => { pendingHealth = null })
  }
  return pendingHealth
}

async function refreshPlatformState(): Promise<void> {
  loading.value = true
  try {
    const [, infoResult] = await Promise.allSettled([
      refreshHealth(),
      fetchPlatformInfo(),
    ])
    platformInfo.value = infoResult.status === 'fulfilled' ? infoResult.value : null
  } finally {
    loading.value = false
  }
}

function toggleSidebar(): void {
  sidebarCollapsed.value = !sidebarCollapsed.value
  try {
    window.localStorage.setItem(SIDEBAR_STORAGE_KEY, sidebarCollapsed.value ? '1' : '0')
  } catch {
    // ignore storage errors
  }
}

function setTheme(next: ThemeMode): void {
  theme.value = next
  applyThemeToDom(next)
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, next)
  } catch {
    // ignore storage errors
  }
}

function toggleTheme(): void {
  setTheme(theme.value === 'light' ? 'dark' : 'light')
}

export function usePlatformStore() {
  return {
    versions: readonly(versions),
    currentVersion: readonly(currentVersion),
    versionError: readonly(versionError),
    versionReady: readonly(versionReady),
    health: readonly(health),
    platformInfo: readonly(platformInfo),
    loading: readonly(loading),
    theme: readonly(theme),
    sidebarCollapsed: readonly(sidebarCollapsed),
    refreshHealth,
    refreshPlatformState,
    toggleSidebar,
    setTheme,
    toggleTheme,
  }
}

// The URL owns the selection. A fresh visit without a version uses the most recent run.
const versions = shallowRef<string[]>([])
const currentVersion = shallowRef('')
const versionError = shallowRef('')
const versionReady = shallowRef(false)
let scopeController = new AbortController()

export async function loadVersions(runId?: string) {
  try {
    const result = await fetchVersions(runId)
    versions.value = result.versions
    versionError.value = ''
    return result.run_version ?? versions.value[0]
  } catch (err) {
    versionError.value = err instanceof Error ? err.message : '版本加载失败'
  } finally {
    versionReady.value = true
  }
}

export function selectVersion(version: string) {
  if (version === currentVersion.value) return
  scopeController.abort()
  scopeController = new AbortController()
  currentVersion.value = version
}

export function versionSignal() {
  return scopeController.signal
}
