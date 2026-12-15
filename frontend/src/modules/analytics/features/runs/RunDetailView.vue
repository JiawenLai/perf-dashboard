<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  BookmarkCheck,
  BookmarkPlus,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  GitCompareArrows,
  RotateCcw,
  SlidersHorizontal,
  X,
} from 'lucide-vue-next'
import BaselineMarkModal from '@/modules/analytics/components/BaselineMarkModal.vue'
import ScenarioPivotMatrix from '@/modules/analytics/components/ScenarioPivotMatrix.vue'
import VerdictBanner from '@/modules/analytics/components/VerdictBanner.vue'
import AdvancedFilterPanel from '@/modules/analytics/features/explorer/AdvancedFilterPanel.vue'
import RecordDetailDrawer from '@/modules/analytics/features/explorer/RecordDetailDrawer.vue'
import RunTrendChart from '@/modules/analytics/features/explorer/RunTrendChart.vue'
import { useExplorerState } from '@/modules/analytics/features/explorer/useExplorerState'
import type { PerfRecord, SetRunBaselineResponse } from '@/modules/analytics/types/analytics'
import { formatRunTopologyCn } from '@/modules/analytics/utils/scenario'

const route = useRoute()
const router = useRouter()

const routeRunId = computed(() => String(route.params.runId ?? ''))

const {
  filters,
  runs,
  selectedRun,
  facets,
  response,
  loading,
  error,
  activeAdvancedPills,
  selectRun,
  refreshRuns,
  resetAdvancedFilters,
  toggleSort,
} = useExplorerState(routeRunId.value)

watch(routeRunId, (nextId) => {
  if (nextId) selectRun(nextId)
})

const showAdvanced = shallowRef(false)
const selectedRecord = shallowRef<PerfRecord | null>(null)
const showBaselineModal = shallowRef(false)
const noticeMessage = shallowRef<string | null>(null)

const reportTitle = computed(() => {
  if (!selectedRun.value) return routeRunId.value
  const r = selectedRun.value
  return `${r.primary_version ?? ''} ${formatRunTopologyCn(r)}压测报告`.trim()
})

const reportSubtitle = computed(() => {
  if (!selectedRun.value) return routeRunId.value
  const r = selectedRun.value
  const parts = [
    r.run_id,
    r.models.join(', '),
    r.primary_date_version ? `日期 ${r.primary_date_version}` : null,
    r.concurrencies.length > 0 ? `并发档位 C=${r.concurrencies.join('/')}` : null,
  ].filter(Boolean)
  return parts.join(' · ')
})

const baselineBadgeText = computed(() => {
  const r = selectedRun.value
  if (!r) return ''
  if (r.baseline) {
    const topo = r.node_counts.every((n) => n === 1) ? '单机' : '集群'
    return `${r.primary_version ?? ''} ${topo}基线`.trim()
  }
  return '普通轮次'
})

function goBackToList() {
  router.push({ name: 'runs' })
}

function goCompareThisRun() {
  router.push({ name: 'compare', query: { runs: routeRunId.value } })
}

function goCompareWithSeries(seriesKey: string) {
  router.push({ name: 'compare', query: { baseline: seriesKey } })
}

async function onBaselineUpdated(res: SetRunBaselineResponse) {
  showBaselineModal.value = false
  const topo = res.topology === 'single' ? '单机' : '集群'
  if (res.baseline) {
    const replacedText =
      res.replaced_run_ids.length > 0
        ? `（已自动替换原基线：${res.replaced_run_ids.join(', ')}）`
        : ''
    noticeMessage.value = `已将本轮标注为 ${res.version} ${topo}基线${replacedText}`
  } else {
    noticeMessage.value = '已取消本轮的基线标记'
  }
  await refreshRuns()
  window.setTimeout(() => {
    noticeMessage.value = null
  }, 4500)
}
</script>

<template>
  <div class="space-y-4">
    <!-- Pure, Minimal Top Navigation & Action Bar -->
    <section class="space-y-2.5">
      <div class="flex flex-wrap items-center justify-between gap-2.5">
        <div class="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-hairline)] bg-white px-3 py-1.5 text-xs font-semibold text-[var(--ink-secondary)] shadow-xs transition-colors hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)]"
            @click="goBackToList"
          >
            <ArrowLeft class="h-3.5 w-3.5" />
            返回轮次列表
          </button>

          <span class="font-mono-num text-xs font-semibold text-[var(--ink-muted)]">
            {{ routeRunId }}
          </span>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <button
            v-if="selectedRun"
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold shadow-xs transition-colors"
            :class="
              selectedRun.baseline
                ? 'border-[var(--accent-amber)]/45 bg-[var(--accent-amber-soft)] text-[var(--accent-amber)] hover:opacity-90'
                : 'border-[var(--border-hairline)] bg-white text-[var(--ink-primary)] hover:border-[var(--accent-amber)] hover:text-[var(--accent-amber)]'
            "
            @click="showBaselineModal = true"
          >
            <BookmarkCheck v-if="selectedRun.baseline" class="h-3.5 w-3.5" />
            <BookmarkPlus v-else class="h-3.5 w-3.5" />
            {{ selectedRun.baseline ? '取消基线' : '设为基线' }}
          </button>

          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl bg-[var(--ink-primary)] px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition-opacity hover:opacity-90"
            @click="goCompareThisRun"
          >
            <GitCompareArrows class="h-3.5 w-3.5" />
            拿本轮去对比
          </button>

          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-medium shadow-xs transition-colors"
            :class="
              showAdvanced || activeAdvancedPills.length > 0
                ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)] text-[var(--accent-cobalt)]'
                : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)]'
            "
            :aria-expanded="showAdvanced"
            @click="showAdvanced = !showAdvanced"
          >
            <SlidersHorizontal class="h-3.5 w-3.5" />
            高级筛选
            <span
              v-if="activeAdvancedPills.length > 0"
              class="rounded-full bg-[var(--accent-cobalt)] px-1.5 py-0.2 font-mono-num text-[10px] font-semibold text-white"
            >
              {{ activeAdvancedPills.length }}
            </span>
            <ChevronUp v-if="showAdvanced" class="h-3.5 w-3.5" />
            <ChevronDown v-else class="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <!-- Active Advanced Filter Pills -->
      <div
        v-if="activeAdvancedPills.length > 0"
        class="flex flex-wrap items-center gap-1.5 rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2"
      >
        <span class="text-[11px] text-[var(--ink-muted)]">已启用筛选：</span>
        <button
          v-for="pill in activeAdvancedPills"
          :key="pill.key"
          type="button"
          class="inline-flex items-center gap-1 rounded-md bg-[var(--accent-cobalt-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt)] hover:text-white"
          @click="pill.clear()"
        >
          <span>{{ pill.label }}</span>
          <X class="h-3 w-3" />
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] text-[var(--ink-muted)] hover:text-[var(--status-fail)]"
          @click="resetAdvancedFilters"
        >
          <RotateCcw class="h-3 w-3" />
          重置
        </button>
      </div>

      <!-- Collapsible Advanced Filter Drawer -->
      <div v-if="showAdvanced" class="bench-panel px-4 pb-4 pt-1">
        <AdvancedFilterPanel
          :filters="filters"
          :facets="facets"
          :active-count="activeAdvancedPills.length"
          hide-scope
          hide-baseline
          hide-version
          @reset="resetAdvancedFilters"
        />
      </div>
    </section>

    <div
      v-if="noticeMessage"
      class="flex items-center gap-2 rounded-xl border border-[var(--status-pass)]/30 bg-[var(--status-pass-soft)] px-4 py-2.5 text-xs font-medium text-[var(--status-pass)]"
    >
      <CheckCircle2 class="h-4 w-4 shrink-0" />
      <span>{{ noticeMessage }}</span>
    </div>

    <div
      v-if="error"
      role="alert"
      class="rounded-xl border border-[var(--status-fail)] bg-[var(--status-fail-soft)] px-4 py-3 text-xs text-[var(--status-fail)]"
    >
      查询失败：{{ error }}
    </div>

    <!-- 1. Verdict Hero Banner -->
    <VerdictBanner
      :title="reportTitle"
      :subtitle="reportSubtitle"
      :badge-text="baselineBadgeText"
      :badge-tone="selectedRun?.baseline ? 'baseline' : 'neutral'"
      :summary="response?.summary ?? null"
      :records="response?.records ?? []"
      :loading="loading"
    />

    <!-- 2. Horizontal Scenario Pivot Matrix / Sortable Table -->
    <ScenarioPivotMatrix
      :records="response?.records ?? []"
      :sort-by="filters.sortBy"
      :sort-order="filters.sortOrder"
      :report-name="reportTitle"
      default-mode="matrix"
      @sort="toggleSort"
      @select="(r) => (selectedRecord = r)"
      @compare-series="goCompareWithSeries"
    />

    <!-- 3. Trend Chart -->
    <RunTrendChart
      :series="response?.series ?? []"
      :records="response?.records ?? []"
      single-run-mode
      title="并发扩展趋势"
    />

    <RecordDetailDrawer
      :record="selectedRecord"
      @close="selectedRecord = null"
    />

    <BaselineMarkModal
      :run="showBaselineModal ? selectedRun : null"
      :all-runs="runs"
      @close="showBaselineModal = false"
      @updated="onBaselineUpdated"
    />
  </div>
</template>
