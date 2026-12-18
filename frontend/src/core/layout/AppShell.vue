<script setup lang="ts">
import { computed, onMounted, shallowRef, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { NButton } from 'naive-ui'
import {
  Activity,
  Blocks,
  Database,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Sun,
  X,
} from 'lucide-vue-next'
import { collectNavGroups, getModuleById } from '@/core/registry'
import type { ModuleNavItem } from '@/core/registry/types'
import { usePlatformStore } from '@/core/state/platformStore'

const route = useRoute()
const {
  health,
  loading,
  platformInfo,
  theme,
  sidebarCollapsed,
  refreshPlatformState,
  toggleSidebar,
  toggleTheme,
} = usePlatformStore()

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
    <a class="skip-link" href="#main-content">跳至主内容</a>

    <!-- Mobile Sidebar Backdrop -->
    <div
      v-if="mobileNavOpen"
      class="fixed inset-0 z-40 bg-black/45 lg:hidden"
      @click="mobileNavOpen = false"
    />

    <!-- Compact Collapsible Left Rail -->
    <aside
      class="fixed inset-y-0 left-0 z-50 flex flex-col border-r border-[var(--border-hairline)] bg-[var(--bg-surface)] transition-[width,transform] duration-200 lg:sticky lg:top-0 lg:h-screen"
      :class="[
        sidebarCollapsed ? 'w-[60px]' : 'w-[204px]',
        mobileNavOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0',
      ]"
    >
      <!-- Brand -->
      <div class="flex h-13 items-center justify-between border-b border-[var(--border-hairline)] px-3">
        <RouterLink to="/" class="flex min-w-0 items-center gap-2.5">
          <div
            class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[var(--r-sm)] bg-[var(--ink-primary)] text-[var(--bg-surface)]"
          >
            <Activity class="h-3.5 w-3.5" />
          </div>
          <div v-if="!sidebarCollapsed" class="min-w-0">
            <div class="truncate font-display text-[13px] font-bold tracking-tight text-[var(--ink-primary)]">
              PERF//BENCH
            </div>
            <div class="truncate text-[10px] text-[var(--ink-muted)]">
              ACG / LLM 性能平台
            </div>
          </div>
        </RouterLink>

        <button
          type="button"
          class="rounded-[var(--r-sm)] p-1 text-[var(--ink-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)] lg:hidden"
          aria-label="关闭导航"
          @click="mobileNavOpen = false"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      <!-- Modular Navigation -->
      <nav class="flex-1 space-y-5 overflow-y-auto px-2 py-3.5" aria-label="平台主导航">
        <div v-for="group in navGroups" :key="group.id" class="space-y-0.5">
          <div
            v-if="!sidebarCollapsed"
            class="px-2.5 pb-1.5 text-[11px] font-medium text-[var(--ink-muted)]"
          >
            {{ group.label }}
          </div>
          <RouterLink
            v-for="item in group.items"
            :key="item.id"
            :to="item.to"
            :title="sidebarCollapsed ? item.label : undefined"
            :aria-current="isNavItemActive(item) ? 'page' : undefined"
            class="relative flex items-center gap-2.5 rounded-[var(--r-md)] px-2.5 py-2 text-[12.5px] font-medium transition-colors"
            :class="[
              sidebarCollapsed ? 'justify-center px-0' : '',
              isNavItemActive(item)
                ? 'bg-[var(--bg-subtle)] font-semibold text-[var(--ink-primary)]'
                : 'text-[var(--ink-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)]',
            ]"
          >
            <span
              v-if="isNavItemActive(item)"
              class="absolute bottom-1.5 left-0 top-1.5 w-[2.5px] rounded-r bg-[var(--accent-cobalt)]"
            />
            <component
              :is="item.icon"
              class="h-4 w-4 shrink-0"
              :class="isNavItemActive(item) ? 'text-[var(--accent-cobalt)]' : ''"
            />
            <span v-if="!sidebarCollapsed" class="truncate">{{ item.label }}</span>
            <span
              v-if="!sidebarCollapsed && item.badge"
              class="ml-auto rounded-[var(--r-sm)] bg-[var(--bg-muted)] px-1.5 py-0.5 font-mono-num text-[10px] text-[var(--ink-secondary)]"
            >
              {{ item.badge }}
            </span>
          </RouterLink>
        </div>
      </nav>

      <!-- Sidebar Footer: Collapse Toggle -->
      <div class="hidden border-t border-[var(--border-hairline)] p-2 lg:block">
        <button
          type="button"
          class="flex w-full items-center gap-2 rounded-[var(--r-md)] px-2.5 py-1.5 text-xs text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)]"
          :class="sidebarCollapsed ? 'justify-center px-0' : ''"
          :title="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
          :aria-label="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
          @click="toggleSidebar"
        >
          <PanelLeftOpen v-if="sidebarCollapsed" class="h-4 w-4" />
          <PanelLeftClose v-else class="h-4 w-4" />
          <span v-if="!sidebarCollapsed">收起侧边栏</span>
        </button>
      </div>
    </aside>

    <!-- Main Workspace Column -->
    <div class="flex min-w-0 flex-1 flex-col">
      <!-- Opaque 1px Hairline Topbar (zero blur, fixed rhythm) -->
      <header class="sticky top-0 z-30 border-b border-[var(--border-hairline)] bg-[var(--bg-surface)]">
        <div class="mx-auto flex h-13 max-w-[1600px] items-center justify-between gap-3 px-4 sm:px-6">
          <div class="flex min-w-0 items-center gap-2.5">
            <button
              type="button"
              class="rounded-[var(--r-sm)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-1.5 text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] lg:hidden"
              :aria-expanded="mobileNavOpen"
              aria-label="打开导航"
              @click="mobileNavOpen = true"
            >
              <Menu class="h-4 w-4" />
            </button>

            <div class="min-w-0">
              <div class="flex items-center gap-1.5">
                <span
                  v-if="currentModuleName && currentModuleName !== currentTitle"
                  class="hidden text-xs text-[var(--ink-muted)] sm:inline"
                >
                  {{ currentModuleName }} /
                </span>
                <span class="truncate text-[13.5px] font-semibold text-[var(--ink-primary)]">
                  {{ currentTitle }}
                </span>
              </div>
              <p v-if="currentSubtitle" class="hidden truncate text-[11px] text-[var(--ink-muted)] md:block">
                {{ currentSubtitle }}
              </p>
            </div>
          </div>

          <div class="flex shrink-0 items-center gap-2">
            <!-- Loaded Modules Link -->
            <RouterLink
              to="/platform"
              class="hidden items-center gap-1.5 rounded-[var(--r-sm)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 py-1 font-mono-num text-[11px] text-[var(--ink-secondary)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)] sm:inline-flex"
            >
              <Blocks class="h-3 w-3 text-[var(--accent-cobalt)]" />
              <span>{{ platformInfo?.modules.length ?? 1 }} 模块</span>
            </RouterLink>

            <!-- Compact DB Health Indicator -->
            <div
              class="inline-flex items-center gap-1.5 rounded-[var(--r-sm)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 py-1 font-mono-num text-[11px] text-[var(--ink-secondary)]"
            >
              <span
                class="h-1.5 w-1.5 rounded-full"
                :style="{
                  backgroundColor: health?.mongodb_connected
                    ? 'var(--status-pass)'
                    : 'var(--ink-muted)',
                }"
              />
              <Database class="h-3 w-3 text-[var(--ink-muted)]" />
              <span v-if="route.name === 'platform-overview' && health">
                <span class="hidden sm:inline">API 可用 · </span>MongoDB {{ health.mongodb_connected ? '已连接' : '未连接' }}
              </span>
              <span v-else-if="health?.mongodb_connected">
                {{ health.counts.perf_runs ?? 0 }} 轮 · {{ health.counts.perf_benchmarks ?? 0 }} 点
              </span>
              <span v-else>{{ loading ? '连接中…' : health ? '数据库未连接' : '状态未知' }}</span>
            </div>

            <!-- Light / Dark Theme Switch -->
            <NButton
              size="tiny"
              secondary
              :title="theme === 'light' ? '切换至暗色排障主题' : '切换至浅色精密主题'"
              :aria-label="theme === 'light' ? '切换至暗色排障主题' : '切换至浅色精密主题'"
              @click="toggleTheme"
            >
              <template #icon>
                <Moon v-if="theme === 'light'" class="h-3.5 w-3.5" />
                <Sun v-else class="h-3.5 w-3.5" />
              </template>
              <span class="hidden sm:inline">{{ theme === 'light' ? '暗色' : '浅色' }}</span>
            </NButton>
          </div>
        </div>
      </header>

      <main id="main-content" class="mx-auto w-full max-w-[1600px] flex-1 px-4 py-5 sm:px-6">
        <RouterView />
      </main>
    </div>
  </div>
</template>
