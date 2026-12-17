<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NSelect,
  NTab,
  NTabs,
  type SelectOption,
  useMessage,
} from 'naive-ui'
import {
  ArrowLeft,
  BookmarkCheck,
  BookmarkPlus,
  Gauge,
  GitCompareArrows,
  Layers,
  List,
  TrendingUp,
} from 'lucide-vue-next'
import BaselineMarkModal from '@/modules/analytics/components/BaselineMarkModal.vue'
import CapacityHeatmapMatrix from '@/modules/analytics/components/CapacityHeatmapMatrix.vue'
import RunOverviewTable from '@/modules/analytics/components/RunOverviewTable.vue'
import ScenarioPivotMatrix from '@/modules/analytics/components/ScenarioPivotMatrix.vue'
import VerdictBanner from '@/modules/analytics/components/VerdictBanner.vue'
import RecordsTable from '@/modules/analytics/features/explorer/RecordsTable.vue'
import RunTrendChart from '@/modules/analytics/features/explorer/RunTrendChart.vue'
import { useExplorerState } from '@/modules/analytics/features/explorer/useExplorerState'
import type { PerfRecord, SetRunBaselineResponse } from '@/modules/analytics/types/analytics'
import {
  formatDeployModeCn,
  formatRunTopologyCn,
  formatTestModeCn,
} from '@/modules/analytics/utils/scenario'

const route = useRoute()
const router = useRouter()
const message = useMessage()

const routeRunId = computed(() => String(route.params.runId ?? ''))

type WorkspaceTab = 'overview' | 'table' | 'matrix' | 'trends'

function parseInitialTab(): WorkspaceTab {
  const q = route.query.view
  if (q === 'overview' || q === 'table' || q === 'matrix' || q === 'trends') {
    return q
  }
  return 'overview'
}

const activeWorkspace = shallowRef<WorkspaceTab>(parseInitialTab())

const {
  runs,
  selectedRun,
  response,
  loading,
  error,
  selectRun,
  refreshRuns,
} = useExplorerState(routeRunId.value)

watch(routeRunId, (nextId) => {
  if (nextId) selectRun(nextId)
})

function switchWorkspace(tab: WorkspaceTab) {
  activeWorkspace.value = tab
  router.replace({
    query: {
      ...route.query,
      view: tab === 'overview' ? undefined : tab,
    },
  })
}

const showBaselineModal = shallowRef(false)
const allRecords = computed(() => response.value?.records ?? [])

// Quick Run Switcher options (from single-table perf_runs list)
const runSwitcherOptions = computed<SelectOption[]>(() =>
  runs.value.map((r) => {
    const topo = formatDeployModeCn(r.deploy_mode)
    const mode = formatTestModeCn(r.test_mode)
    const baseTag = r.baseline ? ' [基线]' : ''
    return {
      value: r.run_id,
      label: `${r.primary_version ?? '-'} · ${topo} · ${mode}${baseTag} (${r.run_id})`,
    }
  }),
)

function onSwitchRun(nextRunId: string) {
  if (!nextRunId || nextRunId === routeRunId.value) return
  router.push({
    name: 'run-detail',
    params: { runId: nextRunId },
    query: activeWorkspace.value === 'overview' ? undefined : { view: activeWorkspace.value },
  })
}

const reportTitle = computed(() => {
  if (!selectedRun.value) return routeRunId.value
  const r = selectedRun.value
  return `${r.primary_version ?? ''} · ${formatRunTopologyCn(r)}压测报告`.trim()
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

function openBenchmarkDetail(rec: PerfRecord) {
  router.push({
    name: 'benchmark-detail',
    params: { runId: rec.run_id, benchmarkId: rec.benchmark_id },
  })
}

async function onBaselineUpdated(res: SetRunBaselineResponse) {
  showBaselineModal.value = false
  const topo = res.deploy_mode === 'cluster' ? '3节点集群' : '单节点'
  if (res.baseline) {
    const replacedText =
      res.replaced_run_ids.length > 0
        ? `（已自动替换原基线：${res.replaced_run_ids.join(', ')}）`
        : ''
    message.success(`已将本轮标注为 ${res.version} ${topo}基线${replacedText}`, { duration: 4500 })
  } else {
    message.info('已取消本轮的基线标记', { duration: 3500 })
  }
  await refreshRuns()
}
</script>

<template>
  <div class="space-y-3.5">
    <!-- Minimal Action Bar: Back + Run Switcher + Baseline / Compare -->
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex flex-wrap items-center gap-2">
        <NButton size="small" secondary @click="goBackToList">
          <template #icon>
            <ArrowLeft class="h-3.5 w-3.5" />
          </template>
          返回列表
        </NButton>

        <NSelect
          :value="routeRunId"
          :options="runSwitcherOptions"
          size="small"
          filterable
          placeholder="快速切换压测轮次…"
          style="width: 360px; max-width: 72vw"
          class="font-mono-num"
          @update:value="onSwitchRun"
        />
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <NButton
          v-if="selectedRun"
          size="small"
          secondary
          :type="selectedRun.baseline ? 'warning' : 'default'"
          @click="showBaselineModal = true"
        >
          <template #icon>
            <BookmarkCheck v-if="selectedRun.baseline" class="h-3.5 w-3.5" />
            <BookmarkPlus v-else class="h-3.5 w-3.5" />
          </template>
          {{ selectedRun.baseline ? '取消基线' : '设为基线' }}
        </NButton>

        <NButton size="small" type="primary" @click="goCompareThisRun">
          <template #icon>
            <GitCompareArrows class="h-3.5 w-3.5" />
          </template>
          拿本轮去对比
        </NButton>
      </div>
    </div>

    <NAlert v-if="error" type="error" :bordered="true" title="查询失败">
      {{ error }}
    </NAlert>

    <!-- Slim Run Header Strip: Version (Hover + 1-click Copy Product Info) · Test Time · SLO -->
    <VerdictBanner
      :run="selectedRun"
      :run-id="routeRunId"
      :loading="loading"
    />

    <!-- Workspace Tabs (4 crisp tabs; clicking any benchmark navigates to /runs/:runId/benchmarks/:benchmarkId) -->
    <NTabs
      :value="activeWorkspace"
      type="line"
      size="small"
      @update:value="switchWorkspace($event as WorkspaceTab)"
    >
      <NTab name="overview">
        <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
          <Gauge class="h-3.5 w-3.5" />
          概览
        </span>
      </NTab>
      <NTab name="table">
        <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
          <List class="h-3.5 w-3.5" />
          全量明细 ({{ allRecords.length }})
        </span>
      </NTab>
      <NTab name="matrix">
        <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
          <Layers class="h-3.5 w-3.5" />
          矩阵与多算法
        </span>
      </NTab>
      <NTab name="trends">
        <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
          <TrendingUp class="h-3.5 w-3.5" />
          扩展曲线与拐点
        </span>
      </NTab>
    </NTabs>

    <!-- TAB 1: Overview (Highest SLO-Compliant Concurrency per Scenario) -->
    <div v-if="activeWorkspace === 'overview'">
      <RunOverviewTable
        :records="allRecords"
        :report-name="reportTitle"
        @select="openBenchmarkDetail"
        @compare-series="goCompareWithSeries"
      />
    </div>

    <!-- TAB 2: Full Records Table (Multi-filter, no Throughput/SLO col, full-row red highlight on breach) -->
    <div v-else-if="activeWorkspace === 'table'">
      <RecordsTable
        :records="allRecords"
        title="全量压测工况点明细"
        @select="openBenchmarkDetail"
        @compare-series="goCompareWithSeries"
      />
    </div>

    <!-- TAB 3: Capacity Heatmap + Multi-Algorithm Horizontal Comparison -->
    <div v-else-if="activeWorkspace === 'matrix'" class="space-y-4">
      <CapacityHeatmapMatrix
        :records="allRecords"
        @select="openBenchmarkDetail"
      />
      <ScenarioPivotMatrix
        :records="allRecords"
        :report-name="reportTitle"
        @select="openBenchmarkDetail"
        @compare-series="goCompareWithSeries"
      />
    </div>

    <!-- TAB 4: Concurrency Trends, Pareto & Prompt Length Decay -->
    <div v-else class="space-y-4">
      <RunTrendChart
        :series="response?.series ?? []"
        :records="allRecords"
        single-run-mode
        title="并发扩展趋势与拐点分析"
        @select="openBenchmarkDetail"
      />
    </div>

    <BaselineMarkModal
      :run="showBaselineModal ? selectedRun : null"
      :all-runs="runs"
      @close="showBaselineModal = false"
      @updated="onBaselineUpdated"
    />
  </div>
</template>
