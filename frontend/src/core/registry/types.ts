import type { Component } from 'vue'
import type { RouteLocationNormalizedLoaded, RouteRecordRaw } from 'vue-router'

export interface ModuleNavItem {
  id: string
  label: string
  to: string
  icon: Component
  description?: string
  badge?: string
  /** Route names that should highlight this nav item */
  matchRouteNames?: string[]
  isActive?: (route: RouteLocationNormalizedLoaded) => boolean
}

export interface ModuleNavGroup {
  id: string
  label: string
  items: ModuleNavItem[]
}

export interface PlatformModule {
  id: string
  name: string
  description: string
  order: number
  status: 'active' | 'beta' | 'planned'
  overview?: Component
  navGroup: ModuleNavGroup
  routes: RouteRecordRaw[]
}
