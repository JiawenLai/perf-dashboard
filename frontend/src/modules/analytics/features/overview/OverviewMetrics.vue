<script setup lang="ts">
import { computed, useId } from 'vue'
import { RouterLink } from 'vue-router'
import { Activity, ArrowUpRight, Clock3, Route, Target } from 'lucide-vue-next'
import type { OverviewResponse, OverviewTrendPoint } from '@/modules/analytics/types/analytics'
import { formatMs, formatPercent } from '@/shared/utils/format'
import { formatDeployModeCn, formatTestModeCn } from '@/modules/analytics/utils/scenario'

const { summary } = defineProps<{ summary: OverviewResponse }>()
const id = useId()
const qps = (value: number | null) => value == null ? '—' : value.toFixed(2) + ' 次/s'
const peakNote = computed(() => {
  const peak = summary.peak
  if (!peak) return '暂无请求速率数据'
  return [
    peak.token_ratio,
    peak.concurrency + ' 并发',
    peak.version,
    formatDeployModeCn(peak.deploy_mode),
    formatTestModeCn(peak.test_mode),
  ].filter(Boolean).join(' · ')
})

function buildChart(key: Exclude<keyof OverviewTrendPoint, 'started_at'>) {
  const periods = summary.trend.map(item => ({
    time: Date.parse(item.started_at),
    value: item[key],
    label: item.started_at.slice(0, summary.bucket_hours === 1 ? 13 : 10).replace('T', ' '),
  }))
  const samples = periods.flatMap(p => p.value == null ? [] : [{ ...p, value: p.value }])
  if (!samples.length) return []
  const values = samples.map(p => p.value)
  const low = Math.min(...values)
  const high = Math.max(...values)
  const start = periods[0].time
  const span = (periods.at(-1)?.time ?? start) - start
  return samples.map(p => ({
    ...p,
    x: span ? 5 + (p.time - start) / span * 94 : 52,
    y: high === low ? 18 : 28 - (p.value - low) / (high - low) * 22,
  }))
}

const cards = computed(() => {
  const performance = summary.performance
  const evaluated = performance.slo_passed + performance.slo_failed
  return [
    { key: 'slo', title: 'SLO 达标率', icon: Target, color: 'var(--accent-teal)',
      value: formatPercent(evaluated ? performance.slo_passed / evaluated : null),
      note: `${performance.slo_passed} / ${evaluated} 个已评估工况`,
      format: formatPercent, chart: buildChart('slo_rate') },
    { key: 'ttft', title: '平均首字时延', icon: Clock3, color: 'var(--accent-amber)',
      value: formatMs(performance.mean_ttft_ms), note: '按成功请求数加权',
      format: formatMs, chart: buildChart('mean_ttft_ms') },
    { key: 'e2e', title: '平均端到端时延', icon: Route, color: 'var(--accent-teal)',
      value: formatMs(performance.mean_e2el_ms), note: '按成功请求数加权',
      format: formatMs, chart: buildChart('mean_e2el_ms') },
    { key: 'qps', title: '峰值 QPS', icon: Activity, color: 'var(--accent-cobalt)',
      value: qps(performance.peak_rps), note: peakNote.value,
      format: qps, chart: buildChart('peak_rps') },
  ]
})
</script>

<template>
  <div class="grid grid-cols-2 gap-3 sm:gap-3.5 lg:grid-cols-4">
    <section v-for="card in cards" :key="card.key" class="bench-panel metric">
      <h3><component :is="card.icon" :style="{ color: card.color }" /> {{ card.title }}</h3>
      <div class="measure">
        <strong class="font-mono-num">{{ card.value }}</strong>
        <svg v-if="card.chart.length" viewBox="0 0 104 34" class="trend" :style="{ color: card.color }">
          <title>{{ card.title }} · 按 UTC 时间汇总</title>
          <defs>
            <linearGradient :id="id + card.key" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0" stop-color="currentColor" stop-opacity=".18" />
              <stop offset="1" stop-color="currentColor" stop-opacity="0" />
            </linearGradient>
          </defs>
          <template v-if="card.chart.length > 1">
            <polygon :points="`${card.chart[0].x},34 ${card.chart.map(p => p.x + ',' + p.y).join(' ')} ${card.chart.at(-1)?.x},34`"
              :fill="`url(#${id + card.key})`" />
            <polyline :points="card.chart.map(p => p.x + ',' + p.y).join(' ')" fill="none" stroke="currentColor" stroke-width="1.8" />
          </template>
          <circle v-for="sample in card.chart" :key="sample.time" :cx="sample.x" :cy="sample.y" r="2.4" fill="currentColor">
            <title>{{ sample.label }} UTC · {{ card.format(sample.value) }}</title>
          </circle>
        </svg>
      </div>
      <RouterLink v-if="card.key === 'qps' && summary.peak"
        :to="{ name: 'benchmark-detail', params: { runId: summary.peak.run_id, benchmarkId: summary.peak.benchmark_id } }"
        class="peak" :title="card.note">
        <span class="truncate">{{ card.note }}</span><ArrowUpRight class="size-3.5 shrink-0" />
      </RouterLink>
      <p v-else>{{ card.note }}</p>
    </section>
  </div>
</template>

<style scoped>
.metric { min-width: 0; container-type: inline-size; padding: 12px 14px; }
h3, .measure { display: flex; align-items: center; gap: 6px; }
h3 { color: var(--ink-secondary); font-size: 13px; font-weight: 600; }
h3 svg { width: 15px; height: 15px; }
.measure { justify-content: space-between; min-height: 44px; margin: 4px 0; }
strong { font-size: clamp(16px, 10cqw, 26px); letter-spacing: -.045em; white-space: nowrap; }
.trend { flex: 0 1 min(35%, 100px); min-width: 20px; }
p, .peak { color: var(--ink-secondary); font-size: 11px; }
.peak { display: flex; align-items: center; gap: 4px; }
.peak:hover { color: var(--accent-teal); }
@container (width < 182px) {
  .trend { display: none; }
  h3 { font-size: 12px; }
}
</style>
