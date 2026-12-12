<script setup lang="ts">
import { onMounted, shallowRef } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { Activity, Database, GitCompareArrows, SlidersHorizontal } from 'lucide-vue-next'
import { fetchHealth } from '@/api/perfApi'
import type { HealthResponse } from '@/types/perf'

const route = useRoute()
const health = shallowRef<HealthResponse | null>(null)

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
    <header class="sticky top-0 z-40 border-b border-[var(--border-hairline)] bg-white/95 backdrop-blur-xs">
      <div class="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
        <div class="flex items-center gap-3">
          <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--accent-cobalt)] text-white shadow-xs">
            <Activity class="h-4 w-4" />
          </div>
          <div>
            <div class="flex items-center gap-2">
              <span class="font-display text-sm font-bold tracking-tight text-[var(--ink-primary)]">
                PERF//BENCH
              </span>
              <span class="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-mono-num text-[10px] font-semibold text-[var(--ink-secondary)]">
                ACG TELEMETRY
              </span>
            </div>
            <p class="text-[11px] text-[var(--ink-muted)]">
              LLM 推理网关压测多维分析与基线对比平台
            </p>
          </div>
        </div>

        <nav class="flex items-center gap-1 rounded-lg bg-[var(--bg-subtle)] p-1">
          <RouterLink
            to="/"
            class="inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-all"
            :class="
              route.name === 'explorer'
                ? 'bg-white text-[var(--accent-cobalt)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
          >
            <SlidersHorizontal class="h-3.5 w-3.5" />
            多维过滤与探索
          </RouterLink>
          <RouterLink
            to="/compare"
            class="inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-all"
            :class="
              route.name === 'compare'
                ? 'bg-white text-[var(--accent-cobalt)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
          >
            <GitCompareArrows class="h-3.5 w-3.5" />
            基线对比工作台
          </RouterLink>
        </nav>

        <div class="flex items-center gap-2">
          <div
            class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono-num text-[11px]"
            :class="
              health?.mongodb_connected
                ? 'border-[var(--status-pass)]/30 bg-[var(--status-pass-soft)] text-[var(--status-pass)]'
                : 'border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[var(--ink-muted)]'
            "
          >
            <Database class="h-3 w-3" />
            <span v-if="health?.mongodb_connected">
              {{ health.database }} · {{ health.counts.perf_latency ?? 0 }} docs
            </span>
            <span v-else>MongoDB 连接中…</span>
          </div>
        </div>
      </div>
    </header>

    <main class="mx-auto max-w-[1440px] px-4 py-5 sm:px-6">
      <RouterView />
    </main>
  </div>
</template>
