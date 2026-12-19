<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NAlert, NButton, NDrawer, NDrawerContent, NEmpty, NSkeleton, NTag, useMessage } from 'naive-ui'
import { ArrowLeft, BookmarkPlus, BookmarkX, Copy, GitCompareArrows } from 'lucide-vue-next'
import BaselineMarkModal from '@/modules/analytics/components/BaselineMarkModal.vue'
import RunOverviewTable from '@/modules/analytics/components/RunOverviewTable.vue'
import VerdictBanner from '@/modules/analytics/components/VerdictBanner.vue'
import RecordsTable from '@/modules/analytics/features/explorer/RecordsTable.vue'
import { useExplorerState } from '@/modules/analytics/features/explorer/useExplorerState'
import type { PerfRecord, SetRunBaselineResponse } from '@/modules/analytics/types/analytics'
import { formatRunTopologyCn } from '@/modules/analytics/utils/scenario'
import { benchmarkRoute } from '@/modules/analytics/utils/runReport'
import { formatDateTime, formatDuration } from '@/shared/utils/format'
import { modeName } from './runPresentation'

const RunTrendChart = defineAsyncComponent(() => import('../explorer/RunTrendChart.vue'))
const route = useRoute()
const router = useRouter()
const message = useMessage()
const routeRunId = computed(() => String(route.params.runId ?? ''))
const {
  runs,
  selectedRun: run,
  response,
  loading,
  loadingRuns,
  error,
  selectRun,
  applyBaselineUpdate,
} = useExplorerState(routeRunId.value)
const records = computed(() => response.value?.records ?? [])
const title = computed(() =>
  run.value ? formatRunTopologyCn(run.value) + ' · ' + modeName(run.value.test_mode) : '',
)
const showBaselineModal = shallowRef(false)
const table = shallowRef<InstanceType<typeof RecordsTable>>()
const details = shallowRef<HTMLElement>()
const expanded = computed(() => route.query.view === 'trends')
watch(routeRunId, (id) => {
  showBaselineModal.value = false
  if (id) selectRun(id)
})

async function showRecords(path?: string, spec?: string) {
  table.value?.showRecords(path, spec)
  await nextTick()
  details.value?.focus({ preventScroll: true })
  details.value?.scrollIntoView({ block: 'start' })
}
watch([() => route.query.view, details], ([view, section]) => {
  if (view === 'table' && section) showRecords()
})

function showAdvanced(show: boolean) {
  router.replace({ query: { ...route.query, view: show ? 'trends' : undefined } })
}
function openBenchmarkDetail(r: PerfRecord) {
  router.push(benchmarkRoute(r))
}
function compare(series?: string) {
  const selection = series ? { baseline: series } : { a: routeRunId.value }
  router.push({ name: 'compare', query: { version: route.query.version, ...selection } })
}
async function copy(text: string, label: string) {
  try {
    await navigator.clipboard.writeText(text)
    message.success(label + '已复制')
  } catch {
    message.warning('无法访问剪贴板，请检查浏览器权限')
  }
}
function onBaselineUpdated(res: SetRunBaselineResponse) {
  showBaselineModal.value = false
  message.success(res.baseline ? '本轮已设为基线' : '已取消基线')
  applyBaselineUpdate(res)
}
</script>

<template>
  <div class="report">
    <header class="top">
      <div class="heading">
        <NButton
          quaternary
          size="small"
          title="返回测试轮次"
          aria-label="返回测试轮次"
          @click="router.push({ name: 'runs', query: { version: route.query.version } })"
        >
          <template #icon><ArrowLeft :size="18" /></template>
        </NButton>
        <template v-if="run">
          <h1>{{ title }}</h1>
          <NButton
            size="small"
            quaternary
            class="run-id"
            aria-label="复制轮次 ID"
            :title="'复制轮次 ID · ' + run.run_id"
            @click="copy(run.run_id, '轮次 ID')"
          >
            <span class="font-mono-num">{{ run.run_id }}</span>
            <Copy :size="13" class="ml-1.5" />
          </NButton>
          <NTag v-if="run.baseline" size="small" :bordered="false" type="warning">基线</NTag>
        </template>
      </div>
      <div class="actions" v-if="run">
        <NButton size="small" @click="showBaselineModal = true">
          <template #icon>
            <BookmarkX v-if="run.baseline" :size="15" />
            <BookmarkPlus v-else :size="15" />
          </template>
          {{ run.baseline ? '取消基线' : '设置基线' }}
        </NButton>
        <NButton size="small" type="primary" @click="compare()">
          <template #icon><GitCompareArrows :size="15" /></template>
          对比轮次
        </NButton>
      </div>
      <div v-if="run" class="meta">
        <span>{{ formatDateTime(run.run_started_at) }}</span>
        <span>持续 {{ formatDuration(run.duration_s) }}</span>
        <VerdictBanner :slo="run.slo" />
      </div>
    </header>
    <NAlert v-if="error" type="error" title="报告加载失败">{{ error }}</NAlert>
    <template v-else-if="loadingRuns || loading">
      <NSkeleton height="222px" />
      <NSkeleton height="326px" />
    </template>
    <NEmpty
      v-else-if="!records.length || !run"
      class="bench-panel py-20"
      description="本轮暂无工况数据"
    />
    <template v-else>
      <RunOverviewTable
        :key="run.run_id"
        :records="records"
        :pass-rate="response?.summary.slo_pass_rate ?? null"
        @expand="showAdvanced(true)"
        @filter="showRecords"
      />
      <div ref="details" tabindex="-1" class="details">
        <RecordsTable
          :records="records"
          :key="run.run_id"
          :run-id="run.run_id"
          ref="table"
          @select="openBenchmarkDetail"
          @compare-series="compare"
        />
      </div>
      <NDrawer :show="expanded" :width="1100" style="max-width: 100vw" @update:show="showAdvanced">
        <NDrawerContent title="更多指标" closable>
          <RunTrendChart
            :series="response?.series ?? []"
            :records="records"
            single-run-mode
            title="趋势分析"
            @select="openBenchmarkDetail"
          />
        </NDrawerContent>
      </NDrawer>
    </template>
    <BaselineMarkModal
      :run="showBaselineModal ? run : null"
      :all-runs="runs"
      @close="showBaselineModal = false"
      @updated="onBaselineUpdated"
    />
  </div>
</template>
<style scoped>
.report {
  container: report / inline-size;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
}
.top {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 6px 12px;
  align-items: center;
}
.heading,
.actions,
.meta {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
}
.run-id {
  max-width: 100%;
  color: var(--ink-secondary);
  background: var(--bg-muted);
  font-size: 12px;
}
.run-id :deep(.n-button__content) {
  min-width: 0;
}
.run-id span {
  overflow: hidden;
  text-overflow: ellipsis;
}
h1 {
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.3px;
  line-height: 1.45;
}
.meta {
  grid-column: 1/-1;
  padding-left: 47px;
  font-size: 12px;
  color: var(--ink-secondary);
  gap: 6px 14px;
}
.meta > span + span {
  border-left: 1px solid var(--border-strong);
  padding-left: 14px;
}
.details {
  scroll-margin-top: 68px;
  outline: none;
}
@container report (max-width:895px) {
  .top {
    grid-template-columns: 1fr;
    gap: 10px;
  }
  .heading {
    gap: 6px;
  }
  .meta {
    padding-left: 0;
    grid-row: 2;
  }
  .actions {
    justify-content: flex-start;
    gap: 6px;
  }
  h1 {
    font-size: 16px;
  }
}
@container report (max-width:540px) {
  .run-id {
    order: 1;
    max-width: 100%;
  }
  .actions .n-button {
    padding-inline: 8px;
  }
}
@container report (max-width:650px) {
  .meta > span.policy {
    padding-left: 0;
    border: none;
  }
}
</style>
