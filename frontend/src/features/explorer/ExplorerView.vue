<script setup lang="ts">
import { shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import type { PerfRecord } from '@/types/perf'
import ExplorerCharts from './ExplorerCharts.vue'
import FilterWorkbench from './FilterWorkbench.vue'
import RecordDetailDrawer from './RecordDetailDrawer.vue'
import RecordsTable from './RecordsTable.vue'
import TelemetrySummaryStrip from './TelemetrySummaryStrip.vue'
import { useExplorerState } from './useExplorerState'

const router = useRouter()
const {
  filters,
  facets,
  response,
  loading,
  error,
  activePills,
  setScope,
  resetFilters,
  toggleSort,
} = useExplorerState()

const selectedRecord = shallowRef<PerfRecord | null>(null)

function goCompareWithBaseline(seriesKey: string) {
  router.push({ name: 'compare', query: { baseline: seriesKey } })
}
</script>

<template>
  <div class="space-y-4">
    <FilterWorkbench
      :filters="filters"
      :facets="facets"
      :active-pills="activePills"
      @update:scope="setScope"
      @reset="resetFilters(true)"
    />

    <div
      v-if="error"
      role="alert"
      class="rounded-lg border border-[var(--status-fail)] bg-[var(--status-fail-soft)] px-4 py-3 text-xs text-[var(--status-fail)]"
    >
      查询失败：{{ error }}
    </div>

    <TelemetrySummaryStrip :summary="response?.summary ?? null" :loading="loading" />

    <ExplorerCharts
      :series="response?.series ?? []"
      :records="response?.records ?? []"
    />

    <RecordsTable
      :records="response?.records ?? []"
      :sort-by="filters.sortBy"
      :sort-order="filters.sortOrder"
      @sort="toggleSort"
      @select="(r) => (selectedRecord = r)"
      @compare-series="goCompareWithBaseline"
    />

    <RecordDetailDrawer
      :record="selectedRecord"
      @close="selectedRecord = null"
    />
  </div>
</template>
