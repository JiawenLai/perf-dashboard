<script setup lang="ts">
import { useRoute } from 'vue-router'
import CompareCharts from './CompareCharts.vue'
import CompareDiffTable from './CompareDiffTable.vue'
import CompareSelectorPanel from './CompareSelectorPanel.vue'
import CompareSummaryCards from './CompareSummaryCards.vue'
import { useBaselineCompare } from './useBaselineCompare'

const route = useRoute()
const initialBaseline = typeof route.query.baseline === 'string' ? route.query.baseline : undefined
const initialRunIds =
  typeof route.query.runs === 'string'
    ? route.query.runs.split(',').filter(Boolean)
    : []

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
      class="rounded-xl border border-[var(--status-fail)] bg-[var(--status-fail-soft)] px-4 py-3 text-xs text-[var(--status-fail)]"
    >
      对比计算失败：{{ error }}
    </div>

    <div
      v-if="loadingSeries || (loadingCompare && !comparison)"
      class="bench-panel flex h-48 items-center justify-center text-xs text-[var(--ink-muted)]"
    >
      正在加载测试轮次并计算差异…
    </div>

    <template v-else-if="comparison">
      <CompareSummaryCards
        :baseline="comparison.baseline"
        :targets="comparison.targets"
        :summaries="comparison.summaries"
      />
      <CompareDiffTable :data="comparison" />
      <CompareCharts :data="comparison" />
    </template>
  </div>
</template>
