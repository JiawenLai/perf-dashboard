import type { RouteRecordRaw } from 'vue-router'
import type { ModuleNavGroup, PlatformModule } from '@/core/registry/types'
import { analyticsModule } from '@/modules/analytics/module'
import { platformModule } from '@/modules/platform/module'

/**
 * Central registry of all frontend platform modules.
 * To add a new capability (e.g. execution, assets, reporting), create
 * `src/modules/<name>/module.ts` and register it in this array.
 */
const MODULE_LIST: PlatformModule[] = [
  platformModule,
  analyticsModule,
]

export const registeredModules: PlatformModule[] = [...MODULE_LIST].sort(
  (a, b) => a.order - b.order,
)

export function collectModuleRoutes(): RouteRecordRaw[] {
  return registeredModules.flatMap((mod) => mod.routes)
}

export function collectNavGroups(): ModuleNavGroup[] {
  return registeredModules.map((mod) => mod.navGroup)
}

export function getModuleById(id: string): PlatformModule | undefined {
  return registeredModules.find((mod) => mod.id === id)
}
