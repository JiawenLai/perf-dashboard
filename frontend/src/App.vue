<script setup lang="ts">
import { onMounted, shallowRef } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { Activity, BookmarkCheck, Database, GitCompareArrows, Layers } from 'lucide-vue-next'
import { fetchHealth } from '@/api/perfApi'
import type { HealthResponse } from '@/types/perf'

const route = useRoute()
const health = shallowRef<HealthResponse | null>(null)

const navItems = [
  { to: '/', name: 'runs', label: '测试轮次', icon: Layers },
  { to: '/baselines', name: 'baselines', label: '基线版本', icon: BookmarkCheck },
  { to: '/compare', name: 'compare', label: '轮次对比', icon: GitCompareArrows },
] as const

function isNavActive(name: string): boolean {
  if (name === 'runs') {
    return route.name === 'runs' || route.name === 'run-detail'
  }
  return route.name === name
}

onMounted(async () => {
  try {
    health.value = await fetchHealth()
  } catch {
    health.value = null
  }
})
</script>

<template>
  <div class="min-h-screen bench-grid-bg">
    <header class="sticky top-0 z-40 border-b border-[var(--border-hairline)]/80 bg-[var(--bg-canvas)]/90 backdrop-blur-md">
      <div class="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <!-- Brand -->
        <div class="flex items-center gap-2.5">
          <div class="flex h-8 w-8 items-center justify-center rounded-xl bg-[var(--ink-primary)] text-white shadow-xs">
            <Activity class="h-4 w-4" />
          </div>
          <div class="flex items-baseline gap-2">
            <span class="font-display text-sm font-bold tracking-tight text-[var(--ink-primary)]">
              PERF//BENCH
            </span>
            <span class="hidden text-xs text-[var(--ink-muted)] sm:inline">
              ACG 性能压测报告平台
            </span>
          </div>
        </div>

        <!-- Style C Segmented Nav -->
        <nav class="seg-track inline-flex items-center gap-0.5" aria-label="主导航">
          <RouterLink
            v-for="item in navItems"
            :key="item.name"
            :to="item.to"
            class="inline-flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-xs font-semibold transition-all"
            :class="
              isNavActive(item.name)
                ? 'bg-white text-[var(--ink-primary)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
          >
            <component :is="item.icon" class="h-3.5 w-3.5" />
            {{ item.label }}
          </RouterLink>
        </nav>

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
    </header>

    <main class="mx-auto max-w-[1320px] px-4 py-5 sm:px-6">
      <RouterView />
    </main>
  </div>
</template>
