<script setup lang="ts">
import { computed, onBeforeUnmount, shallowRef, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { NAlert, NButton, NEmpty, NSkeleton, NTag } from 'naive-ui'
import { Activity, ArrowUpRight, BellRing, BookmarkCheck, Layers, Target } from 'lucide-vue-next'
import { usePlatformStore } from '@/core/state/platformStore'
import GrafanaTimeRangePicker from '@/shared/ui/GrafanaTimeRangePicker.vue'
import { formatPercent } from '@/shared/utils/format'
import { resolvePresetRange } from '@/shared/utils/timeRange'
import { fetchOverview } from '@/modules/analytics/api/analyticsApi'
import type { OverviewResponse, OverviewRun } from '@/modules/analytics/types/analytics'
import { formatDeployModeCn, formatTestModeCn } from '@/modules/analytics/utils/scenario'
import FlowMotionSwitch from '@/modules/analytics/components/FlowMotionSwitch.vue'
import GatewayFlow from './GatewayFlow.vue'
import OverviewMetrics from './OverviewMetrics.vue'

const { platformInfo, currentVersion } = usePlatformStore()
const router = useRouter()
const range = shallowRef(resolvePresetRange('now-7d'))
const data = shallowRef<OverviewResponse>()
const error = shallowRef(false)
const pending = shallowRef(true)
const retry = shallowRef(0)
const motionOptIn = shallowRef(false)
const hidden = shallowRef(document.hidden)
const summary = computed(() => pending.value || error.value ? undefined : data.value)

const totals = computed(() => {
  if (!data.value) return []
  const { stats, benchmarks, requests, traces, test_modes } = data.value
  return [
    { icon: Layers, name: '累计测试轮次', value: stats.total_runs, note: `单机 ${stats.single_count} · 集群 ${stats.cluster_count}`, to: '/' },
    { icon: Target, name: '累计压测工况', value: benchmarks, note: `覆盖 ${test_modes} 种压测模式`, to: '/' },
    { icon: Activity, name: '累计压测请求', value: requests, note: `${traces.toLocaleString()} 条单请求轨迹`, to: '/' },
    { icon: BookmarkCheck, name: '基线轮次', value: stats.baseline_count, note: stats.baseline_count ? '查看版本基线' : '当前版本暂无基线', to: '/baselines' },
  ]
})
const recent = computed(() => (data.value?.recent ?? []).map(run => {
  const evaluated = run.slo_passed + run.slo_failed
  return {
    ...run,
    rate: evaluated ? run.slo_passed / evaluated : null,
    time: run.started_at?.slice(5, 16).replace('T', ' ') ?? '—',
  }
}))

function runRoute(run: OverviewRun) {
  return { name: 'run-detail', params: { runId: run.run_id }, query: { version: currentVersion.value } }
}

function openRun(event: MouseEvent, run: OverviewRun) {
  if (event.target instanceof Element && event.target.closest('a')) return
  if (window.getSelection()?.toString()) return
  void router.push(runRoute(run))
}

watch(currentVersion, () => { data.value = undefined })

watch([currentVersion, platformInfo, range, retry], async (_, __, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  pending.value = true
  error.value = false
  try {
    const requested = range.value.preset ? resolvePresetRange(range.value.preset) : range.value
    const result = await fetchOverview(requested, controller.signal)
    if (!controller.signal.aborted) data.value = result
  } catch {
    if (!controller.signal.aborted) error.value = true
  } finally {
    if (!controller.signal.aborted) pending.value = false
  }
}, { immediate: true })

function onVisibility() { hidden.value = document.hidden }
document.addEventListener('visibilitychange', onVisibility)
onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', onVisibility)
})
</script>

<template>
  <div class="space-y-3.5">
    <NAlert v-if="error" type="warning">
      压测概览加载失败。
      <NButton text type="primary" @click="retry++">重新加载</NButton>
    </NAlert>
    <NSkeleton v-if="!data && pending" height="64px" />
    <div v-else-if="data" class="grid grid-cols-2 gap-y-3 sm:grid-cols-4 sm:divide-x sm:divide-[var(--border-hairline)]">
      <RouterLink v-for="item in totals" :key="item.name" :to="{ path: item.to, query: { version: currentVersion } }"
        class="flex items-center gap-3 px-2 text-xs text-[var(--ink-secondary)] hover:text-[var(--accent-cobalt)] xl:px-5">
        <component :is="item.icon" class="hidden size-5 text-[var(--accent-teal)] md:block" />
        <div>
          {{ item.name }}
          <strong class="font-mono-num block text-2xl tracking-tight text-[var(--ink-primary)]">{{ item.value.toLocaleString() }}</strong>
          <span class="text-[11px]">{{ item.note }}</span>
        </div>
      </RouterLink>
    </div>

    <section class="bench-panel overflow-hidden" aria-labelledby="flow-title">
      <header class="flex flex-wrap items-center justify-between gap-2 px-4 pt-3">
        <div class="flex flex-wrap items-center gap-2.5">
          <h2 id="flow-title" class="text-sm font-semibold">压测链路</h2>
          <span class="text-[11px] text-[var(--ink-secondary)]">架构示意</span>
          <FlowMotionSwitch v-model="motionOptIn" />
        </div>
        <GrafanaTimeRangePicker v-model="range" />
      </header>
      <GatewayFlow :performance="summary?.performance" :playing="!hidden" :motion-opt-in="motionOptIn" />
    </section>

    <section aria-labelledby="performance-title">
      <header class="flex flex-wrap items-baseline justify-between gap-2 px-0.5 pb-2">
        <h2 id="performance-title" class="text-sm font-semibold">历史压测表现</h2>
        <span v-if="summary?.performance.benchmarks" class="font-mono-num text-[11px] text-[var(--ink-secondary)]">
          {{ summary.performance.benchmarks.toLocaleString() }} 个工况 ·
          {{ summary.bucket_hours === 1 ? '按小时' : summary.bucket_hours === 24 ? '按日' : `按 ${summary.bucket_hours / 24} 天` }}汇总
        </span>
      </header>
      <NSkeleton v-if="pending" height="108px" />
      <OverviewMetrics v-else-if="summary?.performance.benchmarks" :summary="summary" />
      <NEmpty v-else-if="summary" description="所选时间范围内暂无压测数据" class="bench-panel py-5" />
    </section>

    <div class="grid gap-3.5 xl:grid-cols-[minmax(0,1.85fr)_minmax(295px,1fr)]">
      <section class="bench-panel min-w-0 overflow-hidden">
        <div class="flex items-center justify-between border-b border-[var(--border-hairline)] px-4 py-3">
          <h2 class="text-sm font-semibold">最近压测轮次</h2>
          <RouterLink :to="{ path: '/', query: { version: currentVersion } }" class="link">查看全部 <ArrowUpRight /></RouterLink>
        </div>
        <NSkeleton v-if="!data && pending" height="156px" />
        <div v-else-if="recent.length" class="overflow-x-auto">
          <table class="w-full whitespace-nowrap text-left text-xs">
            <thead><tr>
              <th scope="col">版本</th><th scope="col">部署</th><th scope="col">测试模式</th><th scope="col">工况</th>
              <th scope="col">SLO 达标率</th><th scope="col">开始时间 · UTC</th>
            </tr></thead>
            <tbody>
              <tr v-for="r in recent" :key="r.run_id" class="run-row" @click="openRun($event, r)">
                <td class="font-mono-num">
                  <RouterLink class="hover:underline" :to="runRoute(r)" :title="r.run_id">
                    {{ r.version ?? r.run_id }} ↗
                  </RouterLink>
                </td>
                <td>{{ formatDeployModeCn(r.deploy_mode) }}</td>
                <td>{{ formatTestModeCn(r.test_mode) }}</td>
                <td class="font-mono-num">{{ r.benchmarks }}</td>
                <td class="font-mono-num font-semibold" :style="{ color: r.rate == null ? '' : r.slo_failed ? 'var(--accent-amber)' : 'var(--status-pass)' }">
                  {{ formatPercent(r.rate) }}
                </td>
                <td class="font-mono-num">{{ r.time }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <NEmpty v-else :description="error ? '轮次加载失败' : '暂无压测轮次'" class="py-6" />
      </section>

      <section class="bench-panel flex min-w-0 flex-col" aria-labelledby="alerts-title">
        <div class="flex items-center justify-between border-b border-[var(--border-hairline)] px-4 py-3">
          <h2 id="alerts-title" class="text-sm font-semibold">告警信息</h2>
          <NTag size="small" :bordered="false">监控待接入</NTag>
        </div>
        <NEmpty description="接入监控后，告警将在这里显示" class="my-auto px-4 py-6">
          <template #icon><BellRing /></template>
        </NEmpty>
      </section>
    </div>
  </div>
</template>

<style scoped>
.link { display: inline-flex; align-items: center; gap: 3px; font-size: 12px; color: var(--accent-teal); font-weight: 600; }
.link svg { width: 14px; height: 14px; }
.link:hover { text-decoration: underline; }
th, td { padding: 6px 8px; }
th { color: var(--ink-secondary); background: var(--bg-subtle); font-size: 11px; font-weight: 500; }
:is(th, td):first-child { padding-left: 16px; }
:is(th, td):last-child { text-align: right; padding-right: 16px; }
.run-row { cursor: pointer; }
.run-row:is(:hover, :focus-within) { background: var(--accent-teal-soft); }
@media (max-width: 639px) {
  tr > :is(:nth-child(2), :nth-child(3), :nth-child(6)) { display: none; }
  tr > :nth-child(5) { text-align: right; padding-right: 16px; }
}
</style>
