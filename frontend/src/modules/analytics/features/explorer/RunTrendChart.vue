<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type { EChartsOption } from 'echarts'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import type { PerfRecord, PerfSeries } from '@/modules/analytics/types/analytics'
import { SERIES_PALETTE } from '@/shared/utils/format'
import {
  formatScenarioShort,
  formatSeriesDisplayName,
  getScenarioMeta,
} from '@/modules/analytics/utils/scenario'

const {
  series,
  records,
  title = '并发趋势分析',
  singleRunMode = true,
} = defineProps<{
  series: PerfSeries[]
  records: PerfRecord[]
  title?: string
  singleRunMode?: boolean
}>()

type MetricKey =
  | 'p90_ttft'
  | 'throughput'
  | 'p90_e2el'
  | 'mean_ttft'
  | 'success_rate'
  | 'resource_errors'

const activeMetric = shallowRef<MetricKey>('p90_ttft')

const metricTabs: Array<{ key: MetricKey; label: string; unit: string; hint: string }> = [
  { key: 'p90_ttft', label: '首字延迟 (P90)', unit: 'ms', hint: '越低越好，红虚线为 SLO 上限' },
  { key: 'throughput', label: '总吞吐', unit: 'tok/s', hint: '越高越好，反映整体处理能力' },
  { key: 'p90_e2el', label: '端到端 (P90)', unit: 'ms', hint: '完整响应 P90 延迟，越低越好' },
  { key: 'mean_ttft', label: '平均首字', unit: 'ms', hint: 'Mean TTFT 随并发变化趋势' },
  { key: 'success_rate', label: '成功率', unit: '%', hint: '红虚线为 SLO 最低成功率要求' },
  { key: 'resource_errors', label: 'CPU 与错误', unit: '%', hint: '柱状为 CPU 平均利用率，红线为错误次数' },
]

const currentMeta = computed(
  () => metricTabs.find((t) => t.key === activeMetric.value) ?? metricTabs[0],
)

function seriesDisplayName(s: PerfSeries): string {
  if (singleRunMode) {
    return formatScenarioShort(s)
  }
  return formatSeriesDisplayName(s, false)
}

function extractMetricValue(
  pt: PerfRecord,
  key: Exclude<MetricKey, 'resource_errors'>,
): number | null {
  if (key === 'success_rate') {
    return pt.success_rate !== null ? Number((pt.success_rate * 100).toFixed(2)) : null
  }
  return pt[key]
}

const chartOption = computed<EChartsOption>(() => {
  if (activeMetric.value === 'resource_errors') {
    const ordered = [...records].sort((a, b) => a.concurrency - b.concurrency)
    const labels = ordered.map((r) => {
      const short = getScenarioMeta(r.access_path, r.router_type).shortLabel
      return singleRunMode
        ? `${short} C=${r.concurrency}`
        : `${r.version ?? '-'} ${short} C=${r.concurrency}`
    })
    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: '#0f172a',
        borderColor: '#334155',
        textStyle: { color: '#f8fafc', fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
      },
      legend: { bottom: 2, textStyle: { color: '#475569', fontSize: 11 } },
      grid: { top: 34, left: 56, right: 54, bottom: 72 },
      xAxis: {
        type: 'category',
        data: labels,
        axisLabel: {
          color: '#475569',
          fontFamily: 'JetBrains Mono, monospace',
          fontSize: 11,
          rotate: labels.length > 8 ? 24 : 0,
        },
        axisLine: { lineStyle: { color: '#cbd5e1' } },
      },
      yAxis: [
        {
          type: 'value',
          name: 'CPU %',
          max: 100,
          nameTextStyle: { color: '#64748b', fontSize: 11 },
          splitLine: { lineStyle: { color: '#e2e8f0', type: 'dashed' } },
          axisLabel: { color: '#475569', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
        },
        {
          type: 'value',
          name: '错误数',
          minInterval: 1,
          nameTextStyle: { color: '#c83232', fontSize: 11 },
          splitLine: { show: false },
          axisLabel: { color: '#c83232', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
        },
      ],
      series: [
        {
          name: 'CPU 平均利用率 (%)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#0e5cad', borderRadius: [4, 4, 0, 0] },
          data: ordered.map((r) => r.resource_metrics.cpu_avg_pct),
        },
        {
          name: '错误次数',
          type: 'line',
          yAxisIndex: 1,
          symbol: 'circle',
          symbolSize: 8,
          itemStyle: { color: '#c83232' },
          lineStyle: { color: '#c83232', width: 2 },
          data: ordered.map((r) => r.error_count),
        },
      ],
    }
  }

  const metricKey = activeMetric.value
  const concurrencies = Array.from(new Set(records.map((r) => r.concurrency))).sort((a, b) => a - b)
  const sloLines: Array<{ yAxis: number; name: string }> = []

  if (metricKey === 'p90_ttft') {
    const thresholds = new Set<number>()
    for (const s of series) {
      if (s.slo?.p90_ttft_ms) thresholds.add(s.slo.p90_ttft_ms)
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO 上限 ${val}ms` })
    }
  } else if (metricKey === 'success_rate') {
    const thresholds = new Set<number>()
    for (const s of series) {
      if (s.slo?.success_rate_min) thresholds.add(Number((s.slo.success_rate_min * 100).toFixed(2)))
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO 下限 ${val}%` })
    }
  }

  const chartSeries = series.map((s, idx) => {
    const byConc = new Map(s.points.map((p) => [p.concurrency, p]))
    const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
    return {
      name: seriesDisplayName(s),
      type: 'line' as const,
      smooth: false,
      connectNulls: true,
      symbol: s.baseline ? 'circle' : 'diamond',
      symbolSize: 8,
      lineStyle: {
        width: 2.5,
        type: (s.baseline || singleRunMode ? 'solid' : 'dashed') as 'solid' | 'dashed',
        color,
      },
      itemStyle: { color },
      data: concurrencies.map((c) => {
        const pt = byConc.get(c)
        return pt ? extractMetricValue(pt, metricKey) : null
      }),
      markLine:
        idx === 0 && sloLines.length > 0
          ? {
              silent: true,
              symbol: 'none',
              lineStyle: { color: '#c83232', type: 'dashed' as const, width: 1.5 },
              label: {
                formatter: '{b}',
                color: '#c83232',
                fontFamily: 'JetBrains Mono, monospace',
                fontSize: 11,
                position: 'insideEndTop' as const,
              },
              data: sloLines,
            }
          : undefined,
    }
  })

  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#0f172a',
      borderColor: '#334155',
      textStyle: { color: '#f8fafc', fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
    },
    legend: {
      type: 'scroll',
      bottom: 2,
      textStyle: { color: '#475569', fontSize: 11 },
    },
    grid: { top: 34, left: 66, right: 28, bottom: 72 },
    xAxis: {
      type: 'category',
      name: '并发度',
      nameLocation: 'middle',
      nameGap: 26,
      nameTextStyle: { color: '#64748b', fontSize: 11 },
      data: concurrencies.map((c) => `C=${c}`),
      axisLine: { lineStyle: { color: '#cbd5e1' } },
      axisLabel: { color: '#334155', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: `${currentMeta.value.label} (${currentMeta.value.unit})`,
      nameTextStyle: { color: '#64748b', fontSize: 11, padding: [0, 0, 0, 14] },
      min: metricKey === 'success_rate' ? 90 : undefined,
      max: metricKey === 'success_rate' ? 100.5 : undefined,
      splitLine: { lineStyle: { color: '#e2e8f0', type: 'dashed' } },
      axisLabel: { color: '#475569', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series: chartSeries,
  }
})
</script>

<template>
  <section class="bench-panel p-4">
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
      <div>
        <h2 class="font-display text-sm font-semibold text-[var(--ink-primary)]">
          {{ title }}
        </h2>
        <p class="text-xs text-[var(--ink-muted)]">
          {{ currentMeta.hint }}
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-1 rounded-lg bg-[var(--bg-subtle)] p-1">
        <button
          v-for="tab in metricTabs"
          :key="tab.key"
          type="button"
          class="rounded-md px-2.5 py-1 text-xs font-medium transition-colors"
          :class="
            activeMetric === tab.key
              ? 'bg-white text-[var(--accent-cobalt)] shadow-xs'
              : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
          "
          @click="activeMetric = tab.key"
        >
          {{ tab.label }}
        </button>
      </div>
    </div>

    <div
      v-if="records.length === 0"
      class="flex h-60 items-center justify-center rounded-lg border border-dashed border-[var(--border-strong)] text-xs text-[var(--ink-muted)]"
    >
      当前条件下暂无可绘制的趋势数据
    </div>
    <EChartCanvas v-else :option="chartOption" height="330px" />
  </section>
</template>
