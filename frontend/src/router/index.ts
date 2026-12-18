import { loadVersions, selectVersion, usePlatformStore } from '@/core/state/platformStore'
import { createRouter, createWebHistory, type LocationQueryRaw } from 'vue-router'
import { collectModuleRoutes } from '@/core/registry'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    ...collectModuleRoutes(),
    {
      path: '/:pathMatch(.*)*',
      redirect: '/',
    },
  ],
})

router.beforeEach(async (to, from) => {
  const explicit = typeof to.query.version === 'string' ? to.query.version : ''
  const { versionReady, versions, currentVersion } = usePlatformStore()
  let fallback = currentVersion.value
  if (!versionReady.value) {
    // Legacy detail links predate the version query and can identify their run directly.
    const runId = !explicit && typeof to.params.runId === 'string' ? to.params.runId : undefined
    fallback = (await loadVersions(runId)) ?? ''
  }
  if (!versions.value.length) return
  const version = explicit || fallback || versions.value[0]
  const base = to.query.base_version
  const invalidBase = to.name === 'compare' && base != null &&
    (typeof base !== 'string' || base === version || !versions.value.includes(base))
  if (!explicit || invalidBase) {
    const query: LocationQueryRaw = { ...to.query, version }
    if (invalidBase) {
      delete query.base_version
      delete query.a
      delete query.b
    }
    return { path: to.path, query, hash: to.hash, replace: from.name == null }
  }
})

router.afterEach((to, _from, failure) => {
  if (!failure) selectVersion(typeof to.query.version === 'string' ? to.query.version : '')
})
