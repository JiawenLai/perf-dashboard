<script setup lang="ts">
import { useRoute } from 'vue-router'
import CompareCharts from './CompareCharts.vue'
import CompareDiffTable from './CompareDiffTable.vue'
import CompareSelectorPanel from './CompareSelectorPanel.vue'
import CompareSummaryCards from './CompareSummaryCards.vue'
import { useBaselineCompare } from './useBaselineCompare'

const route = useRoute()
const initialBaseline = typeof route.query.baseline === 'string' ? route.query.baseline : undefined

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
  toggleTarget,
  swapBaselineAndFirstTarget,
} = useBaselineCompare(initialBaseline)
</script>

<template>
  <div class="space-y-4">
    <CompareSelectorPanel
      :series="visibleSeries"
      :presets="presets"
      :baseline-key="baselineKey"
      :target-keys="targetKeys"
      :active-preset-id="activePresetId"
      :baseline-only="baselineOnlyFilter"
      @apply-preset="applyPreset"
      @update:baseline-key="setBaseline"
      @toggle-target="toggleTarget"
      @swap="swapBaselineAndFirstTarget"
      @update:baseline-only="(v) => (baselineOnlyFilter = v)"
    />

    <div
      v-if="error"
      role="alert"
      class="rounded-lg border border-[var(--status-fail)] bg-[var(--status-fail-soft)] px-4 py-3 text-xs text-[var(--status-fail)]"
    >
      对比计算失败：{{ error }}
    </div>

    <div
      v-if="loadingSeries || (loadingCompare && !comparison)"
      class="bench-panel flex h-48 items-center justify-center text-xs text-[var(--ink-muted)]"
    >
      正在加载压测序列并计算基线差异…
    </div>

    <template v-else-if="comparison">
      <CompareSummaryCards
        :baseline="comparison.baseline"
        :summaries="comparison.summaries"
      />
      <CompareCharts :data="comparison" />
      <CompareDiffTable :data="comparison" />
    </template>
  </div>
</template>
