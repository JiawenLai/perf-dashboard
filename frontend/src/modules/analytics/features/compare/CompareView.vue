<script setup lang="ts">
import { shallowRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { GitCompareArrows, Layers } from 'lucide-vue-next'
import RecordDetailDrawer from '@/modules/analytics/features/explorer/RecordDetailDrawer.vue'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import CompareCharts from './CompareCharts.vue'
import CompareDiffTable from './CompareDiffTable.vue'
import CompareRunMatrixDiff from './CompareRunMatrixDiff.vue'
import CompareSelectorPanel from './CompareSelectorPanel.vue'
import CompareSummaryCards from './CompareSummaryCards.vue'
import { useBaselineCompare } from './useBaselineCompare'

const route = useRoute()
const router = useRouter()

const initialBaseline = typeof route.query.baseline === 'string' ? route.query.baseline : undefined
const initialRunIds =
  typeof route.query.runs === 'string'
    ? route.query.runs.split(',').filter(Boolean)
    : []

type CompareMode = 'series' | 'matrix'
const compareMode = shallowRef<CompareMode>(route.query.mode === 'matrix' ? 'matrix' : 'series')
const inspectingRecord = shallowRef<PerfRecord | null>(null)

function setCompareMode(mode: CompareMode) {
  compareMode.value = mode
  router.replace({
    query: {
      ...route.query,
      mode: mode === 'series' ? undefined : mode,
    },
  })
}

const {
  visibleSeries,
  presets,
  baselineOnlyFilter,
  baselineKey,
  targetKeys,
  activePresetId,
  comparison,
  loadingSeries,
  loadingCompare,
  error,
  applyPreset,
  setBaseline,
  setTargetAt,
  addTargetSlot,
  removeTargetAt,
  swapBaselineAndFirstTarget,
} = useBaselineCompare({ initialBaselineKey: initialBaseline, initialRunIds })
</script>

<template>
  <div class="space-y-4">
    <!-- Mode Switcher: Single-Series Deep Compare vs Full-Run 2D Matrix Diff -->
    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)]">
      <div class="flex items-center gap-5" role="tablist" aria-label="对比模式切换">
        <button
          type="button"
          role="tab"
          :aria-selected="compareMode === 'series'"
          class="inline-flex items-center gap-1.5 border-b-2 pb-2.5 pt-1 text-xs font-semibold transition-colors"
          :class="
            compareMode === 'series'
              ? 'border-[var(--accent-cobalt)] text-[var(--ink-primary)]'
              : 'border-transparent text-[var(--ink-muted)] hover:text-[var(--ink-primary)]'
          "
          @click="setCompareMode('series')"
        >
          <GitCompareArrows class="h-3.5 w-3.5" />
          单曲线精细对比（1 基准 vs 1~3 目标）
        </button>

        <button
          type="button"
          role="tab"
          :aria-selected="compareMode === 'matrix'"
          class="inline-flex items-center gap-1.5 border-b-2 pb-2.5 pt-1 text-xs font-semibold transition-colors"
          :class="
            compareMode === 'matrix'
              ? 'border-[var(--accent-cobalt)] text-[var(--ink-primary)]'
              : 'border-transparent text-[var(--ink-muted)] hover:text-[var(--ink-primary)]'
          "
          @click="setCompareMode('matrix')"
        >
          <Layers class="h-3.5 w-3.5" />
          整轮矩阵 Diff（1K / 70K / 300K 全览）
        </button>
      </div>
    </div>

    <!-- MODE 2: Full-Run 2D Matrix Diff -->
    <CompareRunMatrixDiff
      v-if="compareMode === 'matrix'"
      :series="visibleSeries"
      :initial-run-a="initialRunIds[0]"
      :initial-run-b="initialRunIds[1]"
      @select-record="(r) => (inspectingRecord = r)"
    />

    <!-- MODE 1: Single-Series Multi-Target Compare -->
    <template v-else>
      <CompareSelectorPanel
        :series="visibleSeries"
        :presets="presets"
        :baseline-key="baselineKey"
        :target-keys="targetKeys"
        :active-preset-id="activePresetId"
        :baseline-only="baselineOnlyFilter"
        @apply-preset="applyPreset"
        @update:baseline-key="setBaseline"
        @set-target-at="setTargetAt"
        @add-target="addTargetSlot"
        @remove-target-at="removeTargetAt"
        @swap="swapBaselineAndFirstTarget"
        @update:baseline-only="(v) => (baselineOnlyFilter = v)"
      />

      <div
        v-if="error"
        role="alert"
        class="rounded-[var(--r-md)] border border-[var(--status-fail)] bg-[var(--status-fail-soft)] px-4 py-3 text-xs text-[var(--status-fail)]"
      >
        对比计算失败：{{ error }}
      </div>

      <div
        v-if="loadingSeries || (loadingCompare && !comparison)"
        class="bench-panel space-y-3 p-5"
      >
        <div class="skeleton-line h-5 w-48" />
        <div class="skeleton-line h-32 w-full" />
      </div>

      <template v-else-if="comparison">
        <CompareSummaryCards
          :baseline="comparison.baseline"
          :targets="comparison.targets"
          :summaries="comparison.summaries"
        />
        <CompareDiffTable
          :data="comparison"
          @select-record="(r) => (inspectingRecord = r)"
        />
        <CompareCharts :data="comparison" />
      </template>
    </template>

    <RecordDetailDrawer
      :record="inspectingRecord"
      @close="inspectingRecord = null"
    />
  </div>
</template>
