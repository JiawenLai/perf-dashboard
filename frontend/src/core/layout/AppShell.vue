<script setup lang="ts">
import { computed, onMounted, shallowRef, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { fetchVersionCounts } from '@/core/api/platformApi'
import { NButton, NEmpty, NSelect, NSkeleton } from 'naive-ui'
import {
  Activity,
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
const router = useRouter()
const {
  health,
  versions,
  versionReady,
  versionError,
  currentVersion,
  loading,
  theme,
  sidebarCollapsed,
  refreshPlatformState,
  toggleSidebar,
  toggleTheme,
} = usePlatformStore()

const versionOptions = computed(() => versions.value.map(value => ({ label: value, value })))
const validVersion = computed(() => versions.value.includes(currentVersion.value))
const counts = shallowRef<{ runs: number; benchmarks: number }>()
const viewKey = computed(() => {
  if (route.name === 'platform-overview') return 'overview'
  const mode = route.name === 'compare' ? route.query.base_version : ''
  return JSON.stringify([currentVersion.value, mode])
})

watch(currentVersion, async (version, _, onCleanup) => {
  counts.value = undefined
  if (!version || !validVersion.value) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  try {
    const data = await fetchVersionCounts(version, controller.signal)
    if (!controller.signal.aborted) counts.value = data
  } catch {
    // Keep health and version navigation available if counts cannot be loaded.
  }
}, { immediate: true })

function switchVersion(version: string) {
  if (version === currentVersion.value) return
  const query: LocationQueryRaw = { version }
  if (route.name === 'runs') {
    for (const key of ['deploy_mode', 'baseline', 'time', 'from', 'to', 'page_size', 'sort_by', 'sort_order']) {
      if (route.query[key]) query[key] = route.query[key]
    }
  }
  const path = route.params.runId ? '/' : route.path
  void router.push({ path, query })
}

function reloadVersions() {
  window.location.reload()
}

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
        <RouterLink :to="{ path: '/', query: { version: currentVersion } }" class="flex min-w-0 items-center gap-2.5">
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
            :to="{ path: item.to, query: { version: currentVersion } }"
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
            <!-- Compact DB Health Indicator -->
            <div
              class="hidden items-center gap-1.5 font-mono-num text-[11px] text-[var(--ink-secondary)] md:inline-flex"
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
              <span v-if="health?.mongodb_connected && counts">
                {{ counts.runs }} 轮 · {{ counts.benchmarks }} 点
              </span>
              <span v-else-if="health?.mongodb_connected">MongoDB 已连接</span>
              <span v-else>{{ loading ? '连接中…' : health ? '数据库未连接' : '状态未知' }}</span>
            </div>

            <span v-if="versions.length" class="hidden pl-2 text-xs text-[var(--ink-secondary)] sm:inline">版本</span>
            <NSelect
              v-if="versions.length"
              aria-label="选择压测版本"
              class="font-mono-num platform-version"
              style="width: clamp(132px, 16vw, 192px)"
              size="small"
              filterable
              placeholder="搜索版本"
              :value="validVersion ? currentVersion : null"
              :options="versionOptions"
              @update:value="switchVersion"
            />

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
        <NSkeleton v-if="!versionReady" height="130px" />
        <NEmpty v-else-if="versionError || !versions.length" class="py-16"
          :description="versionError ? '版本加载失败，' + versionError : '暂无带版本的压测轮次'">
          <template #extra><NButton size="small" @click="reloadVersions">重新加载</NButton></template>
        </NEmpty>
        <NEmpty v-else-if="!validVersion" class="py-16" description="链接中的版本不存在，请重新选择版本">
          <template #extra>
            <NButton size="small" @click="switchVersion(versions[0])">前往最近版本</NButton>
          </template>
        </NEmpty>
        <RouterView v-else :key="viewKey" />
      </main>
    </div>
  </div>
</template>
