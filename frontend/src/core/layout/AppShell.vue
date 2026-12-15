<script setup lang="ts">
import { computed, onMounted, shallowRef, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import {
  Activity,
  Blocks,
  Database,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-vue-next'
import { collectNavGroups, getModuleById } from '@/core/registry'
import type { ModuleNavItem } from '@/core/registry/types'
import { usePlatformStore } from '@/core/state/platformStore'

const route = useRoute()
const { health, platformInfo, sidebarCollapsed, refreshPlatformState, toggleSidebar } =
  usePlatformStore()

const mobileNavOpen = shallowRef(false)
const navGroups = collectNavGroups()

const currentTitle = computed(() => (route.meta.title as string | undefined) ?? '性能测试平台')
const currentSubtitle = computed(() => (route.meta.subtitle as string | undefined) ?? '')
const currentModuleName = computed(() => {
  const modId = route.meta.moduleId as string | undefined
  return modId ? (getModuleById(modId)?.name ?? '') : ''
})

function isNavItemActive(item: ModuleNavItem): boolean {
  if (item.isActive) return item.isActive(route)
  if (item.matchRouteNames?.length) {
    return item.matchRouteNames.includes(String(route.name ?? ''))
  }
  return route.path === item.to
}

watch(
  () => route.fullPath,
  () => {
    mobileNavOpen.value = false
  },
)

onMounted(() => {
  void refreshPlatformState()
})
</script>

<template>
  <div class="flex min-h-screen bench-grid-bg">
    <!-- Mobile Sidebar Backdrop -->
    <div
      v-if="mobileNavOpen"
      class="fixed inset-0 z-40 bg-slate-900/35 backdrop-blur-[1px] lg:hidden"
      @click="mobileNavOpen = false"
    />

    <!-- Sidebar -->
    <aside
      class="fixed inset-y-0 left-0 z-50 flex flex-col border-r border-[var(--border-hairline)] bg-[var(--bg-surface)] transition-all duration-200 lg:sticky lg:top-0 lg:h-screen"
      :class="[
        sidebarCollapsed ? 'w-[68px]' : 'w-[232px]',
        mobileNavOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0',
      ]"
    >
      <!-- Brand -->
      <div class="flex h-14 items-center justify-between border-b border-[var(--border-hairline)] px-3.5">
        <RouterLink to="/" class="flex min-w-0 items-center gap-2.5">
          <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--ink-primary)] text-white shadow-xs">
            <Activity class="h-4 w-4" />
          </div>
          <div v-if="!sidebarCollapsed" class="min-w-0">
            <div class="truncate font-display text-sm font-bold tracking-tight text-[var(--ink-primary)]">
              PERF//BENCH
            </div>
            <div class="truncate text-[10px] text-[var(--ink-muted)]">
              性能测试与分析平台
            </div>
          </div>
        </RouterLink>

        <button
          type="button"
          class="rounded-lg p-1 text-[var(--ink-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)] lg:hidden"
          aria-label="关闭导航"
          @click="mobileNavOpen = false"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      <!-- Modular Navigation -->
      <nav class="flex-1 space-y-5 overflow-y-auto px-2.5 py-4" aria-label="平台主导航">
        <div v-for="group in navGroups" :key="group.id" class="space-y-1">
          <div
            v-if="!sidebarCollapsed"
            class="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]"
          >
            {{ group.label }}
          </div>
          <RouterLink
            v-for="item in group.items"
            :key="item.id"
            :to="item.to"
            :title="sidebarCollapsed ? item.label : undefined"
            class="flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs font-medium transition-all"
            :class="[
              sidebarCollapsed ? 'justify-center' : '',
              isNavItemActive(item)
                ? 'bg-[var(--ink-primary)] text-white shadow-xs'
                : 'text-[var(--ink-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)]',
            ]"
          >
            <component :is="item.icon" class="h-4 w-4 shrink-0" />
            <span v-if="!sidebarCollapsed" class="truncate">{{ item.label }}</span>
            <span
              v-if="!sidebarCollapsed && item.badge"
              class="ml-auto rounded-md bg-white/15 px-1.5 py-0.5 font-mono-num text-[10px]"
            >
              {{ item.badge }}
            </span>
          </RouterLink>
        </div>
      </nav>

      <!-- Sidebar Footer: Collapse Toggle -->
      <div class="hidden border-t border-[var(--border-hairline)] p-2.5 lg:block">
        <button
          type="button"
          class="flex w-full items-center gap-2 rounded-xl px-2.5 py-2 text-xs text-[var(--ink-muted)] transition hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)]"
          :class="sidebarCollapsed ? 'justify-center' : ''"
          :title="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
          @click="toggleSidebar"
        >
          <PanelLeftOpen v-if="sidebarCollapsed" class="h-4 w-4" />
          <PanelLeftClose v-else class="h-4 w-4" />
          <span v-if="!sidebarCollapsed">收起导航</span>
        </button>
      </div>
    </aside>

    <!-- Main Workspace Column -->
    <div class="flex min-w-0 flex-1 flex-col">
      <header class="sticky top-0 z-30 border-b border-[var(--border-hairline)]/85 bg-[var(--bg-canvas)]/90 backdrop-blur-md">
        <div class="mx-auto flex h-14 max-w-[1400px] items-center justify-between gap-3 px-4 sm:px-6">
          <div class="flex min-w-0 items-center gap-3">
            <button
              type="button"
              class="rounded-lg border border-[var(--border-hairline)] bg-white p-1.5 text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] lg:hidden"
              aria-label="打开导航"
              @click="mobileNavOpen = true"
            >
              <Menu class="h-4 w-4" />
            </button>

            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <span
                  v-if="currentModuleName && currentModuleName !== currentTitle"
                  class="hidden text-xs text-[var(--ink-muted)] sm:inline"
                >
                  {{ currentModuleName }} /
                </span>
                <h1 class="truncate text-sm font-semibold text-[var(--ink-primary)]">
                  {{ currentTitle }}
                </h1>
              </div>
              <p v-if="currentSubtitle" class="hidden truncate text-[11px] text-[var(--ink-muted)] md:block">
                {{ currentSubtitle }}
              </p>
            </div>
          </div>

          <div class="flex shrink-0 items-center gap-2">
            <!-- Loaded Modules Pill -->
            <RouterLink
              to="/platform"
              class="hidden items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-white px-3 py-1 font-mono-num text-[11px] text-[var(--ink-secondary)] transition hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)] sm:inline-flex"
            >
              <Blocks class="h-3 w-3 text-[var(--accent-cobalt)]" />
              <span>{{ platformInfo?.modules.length ?? 1 }} 模块</span>
            </RouterLink>

            <!-- Compact DB Status -->
            <div
              class="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-mono-num text-[11px]"
              :class="
                health?.mongodb_connected
                  ? 'border-[var(--status-pass)]/25 bg-white text-[var(--status-pass)]'
                  : 'border-[var(--border-hairline)] bg-white text-[var(--ink-muted)]'
              "
            >
              <Database class="h-3 w-3" />
              <span v-if="health?.mongodb_connected">
                {{ health.database }} · {{ health.counts.perf_latency ?? 0 }} 条
              </span>
              <span v-else>连接中…</span>
            </div>
          </div>
        </div>
      </header>

      <main class="mx-auto w-full max-w-[1400px] flex-1 px-4 py-5 sm:px-6">
        <RouterView />
      </main>
    </div>
  </div>
</template>
