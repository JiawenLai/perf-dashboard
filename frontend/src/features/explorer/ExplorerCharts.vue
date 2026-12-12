<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type { EChartsOption } from 'echarts'
import EChartCanvas from '@/components/EChartCanvas.vue'
import type { PerfRecord, PerfSeries } from '@/types/perf'
import { SERIES_PALETTE } from '@/utils/format'

const { series, records } = defineProps<{
  series: PerfSeries[]
  records: PerfRecord[]
}>()

type MetricKey = 'p90_ttft' | 'mean_ttft' | 'throughput' | 'mean_throughput' | 'p90_e2el' | 'success_rate'

const activeMetric = shallowRef<MetricKey>('p90_ttft')

const metricTabs: Array<{ key: MetricKey; label: string; unit: string }> = [
  { key: 'p90_ttft', label: 'P90 TTFT', unit: 'ms' },
  { key: 'mean_ttft', label: 'Mean TTFT', unit: 'ms' },
  { key: 'throughput', label: '总吞吐', unit: 'tok/s' },
  { key: 'mean_throughput', label: '单请求吞吐', unit: 'tok/s' },
  { key: 'p90_e2el', label: 'P90 E2EL', unit: 'ms' },
  { key: 'success_rate', label: '成功率', unit: '%' },
]

const currentMeta = computed(
  () => metricTabs.find((t) => t.key === activeMetric.value) ?? metricTabs[0],
)

function extractMetricValue(pt: PerfRecord, key: MetricKey): number | null {
  if (key === 'success_rate') {
    return pt.success_rate !== null ? Number((pt.success_rate * 100).toFixed(2)) : null
  }
  return pt[key]
}

const scalingChartOption = computed<EChartsOption>(() => {
  const concurrencies = Array.from(new Set(records.map((r) => r.concurrency))).sort((a, b) => a - b)
  const sloLines: Array<{ yAxis: number; name: string }> = []

  if (activeMetric.value === 'p90_ttft') {
    const thresholds = new Set<number>()
    for (const s of series) {
      if (s.slo?.p90_ttft_ms) thresholds.add(s.slo.p90_ttft_ms)
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO ${val}ms` })
    }
  } else if (activeMetric.value === 'success_rate') {
    const thresholds = new Set<number>()
    for (const s of series) {
      if (s.slo?.success_rate_min) thresholds.add(Number((s.slo.success_rate_min * 100).toFixed(2)))
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO ${val}%` })
    }
  }

  const chartSeries = series.map((s, idx) => {
    const byConc = new Map(s.points.map((p) => [p.concurrency, p]))
    const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
    return {
      name: s.label,
      type: 'line' as const,
      smooth: false,
      connectNulls: true,
      symbol: s.baseline ? 'circle' : 'diamond',
      symbolSize: s.baseline ? 8 : 9,
      lineStyle: {
        width: s.baseline ? 2.8 : 2.2,
        type: (s.baseline ? 'solid' : 'dashed') as 'solid' | 'dashed',
        color,
      },
      itemStyle: { color },
      data: concurrencies.map((c) => {
        const pt = byConc.get(c)
        return pt ? extractMetricValue(pt, activeMetric.value) : null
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
    grid: { top: 36, left: 68, right: 28, bottom: 78 },
    xAxis: {
      type: 'category',
      name: '并发度 (Concurrency)',
      nameLocation: 'middle',
      nameGap: 28,
      nameTextStyle: { color: '#64748b', fontSize: 11 },
      data: concurrencies.map((c) => `C=${c}`),
      axisLine: { lineStyle: { color: '#cbd5e1' } },
      axisLabel: { color: '#334155', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: `${currentMeta.value.label} (${currentMeta.value.unit})`,
      nameTextStyle: { color: '#64748b', fontSize: 11, padding: [0, 0, 0, 16] },
      min: activeMetric.value === 'success_rate' ? 90 : undefined,
      max: activeMetric.value === 'success_rate' ? 100.5 : undefined,
      splitLine: { lineStyle: { color: '#e2e8f0', type: 'dashed' } },
      axisLabel: { color: '#475569', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series: chartSeries,
  }
})

const paretoChartOption = computed<EChartsOption>(() => {
  const chartSeries = series.map((s, idx) => {
    const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
    return {
      name: s.short_label,
      type: 'scatter' as const,
      symbol: s.baseline ? 'circle' : 'diamond',
      itemStyle: { color, opacity: 0.88, borderColor: '#ffffff', borderWidth: 1.5 },
      symbolSize: (val: number[]) => {
        const conc = val[2] ?? 8
        return Math.max(10, Math.min(28, 9 + Math.sqrt(conc) * 1.9))
      },
      data: s.points
        .filter((p) => p.p90_ttft !== null && p.throughput !== null)
        .map((p) => [p.p90_ttft, p.throughput, p.concurrency, p.slo_passed ? 'PASS' : 'FAIL']),
    }
  })

  return {
    tooltip: {
      trigger: 'item',
      backgroundColor: '#0f172a',
      borderColor: '#334155',
      textStyle: { color: '#f8fafc', fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
      formatter: (params: unknown) => {
        const p = params as { seriesName: string; value: [number, number, number, string] }
        const [ttft, tp, conc, slo] = p.value
        return `<div><strong>${p.seriesName}</strong><br/>并发: C=${conc}<br/>P90 TTFT: ${ttft} ms<br/>总吞吐: ${tp} tok/s<br/>SLO: ${slo}</div>`
      },
    },
    legend: {
      type: 'scroll',
      bottom: 2,
      textStyle: { color: '#475569', fontSize: 11 },
    },
    grid: { top: 38, left: 66, right: 24, bottom: 78 },
    xAxis: {
      type: 'value',
      name: 'P90 TTFT (ms) ← 越低越好',
      nameLocation: 'middle',
      nameGap: 28,
      nameTextStyle: { color: '#64748b', fontSize: 11 },
      splitLine: { lineStyle: { color: '#e2e8f0', type: 'dashed' } },
      axisLabel: { color: '#475569', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: '总吞吐 (tok/s) ↑',
      nameTextStyle: { color: '#64748b', fontSize: 11 },
      splitLine: { lineStyle: { color: '#e2e8f0', type: 'dashed' } },
      axisLabel: { color: '#475569', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series: chartSeries,
  }
})

const resourceErrorChartOption = computed<EChartsOption>(() => {
  const ordered = [...records].sort((a, b) => a.concurrency - b.concurrency)
  const labels = ordered.map(
    (r) => `${r.version ?? '-'} ${r.access_path === 'direct' ? 'dir' : 'gw'} C${r.concurrency}`,
  )

  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#0f172a',
      borderColor: '#334155',
      textStyle: { color: '#f8fafc', fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
    },
    legend: {
      bottom: 2,
      textStyle: { color: '#475569', fontSize: 11 },
    },
    grid: { top: 38, left: 52, right: 52, bottom: 88 },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: {
        color: '#475569',
        fontFamily: 'JetBrains Mono, monospace',
        fontSize: 10,
        rotate: 28,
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
        name: 'CPU 均值 (%)',
        type: 'bar',
        barMaxWidth: 22,
        itemStyle: { color: '#0e5cad', borderRadius: [3, 3, 0, 0] },
        data: ordered.map((r) => r.resource_metrics.cpu_avg_pct),
      },
      {
        name: '错误计数',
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
})
</script>

<template>
  <section class="space-y-4">
    <!-- Primary Wide Chart: Concurrency Scaling Curve -->
    <div class="bench-panel p-4">
      <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 class="font-display text-sm font-semibold text-[var(--ink-primary)]">
            并发扩展曲线 (Concurrency Scaling)
          </h2>
          <p class="text-xs text-[var(--ink-muted)]">
            实线 = 基线序列 (baseline=true)，虚线 = 实验/新版本；红色虚线为 SLO 判定阈值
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
        class="flex h-64 items-center justify-center rounded-lg border border-dashed border-[var(--border-strong)] text-xs text-[var(--ink-muted)]"
      >
        当前过滤条件下无匹配数据，请调整或重置筛选条件
      </div>
      <EChartCanvas v-else :option="scalingChartOption" height="350px" />
    </div>

    <!-- Secondary Dual Charts -->
    <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <div class="bench-panel p-4">
        <div class="mb-2">
          <h3 class="font-display text-sm font-semibold text-[var(--ink-primary)]">
            吞吐-延迟帕累托前沿 (Efficiency Frontier)
          </h3>
          <p class="text-xs text-[var(--ink-muted)]">
            气泡大小代表并发度；越靠左上角代表“更低延迟 + 更高吞吐”
          </p>
        </div>
        <EChartCanvas v-if="records.length > 0" :option="paretoChartOption" height="315px" />
        <div
          v-else
          class="flex h-64 items-center justify-center text-xs text-[var(--ink-muted)]"
        >
          暂无数据
        </div>
      </div>

      <div class="bench-panel p-4">
        <div class="mb-2">
          <h3 class="font-display text-sm font-semibold text-[var(--ink-primary)]">
            资源负载与错误分布 (CPU % & Errors)
          </h3>
          <p class="text-xs text-[var(--ink-muted)]">
            观察高并发下 CPU 饱和度与 504/429/502 异常飙升的关联
          </p>
        </div>
        <EChartCanvas v-if="records.length > 0" :option="resourceErrorChartOption" height="315px" />
        <div
          v-else
          class="flex h-64 items-center justify-center text-xs text-[var(--ink-muted)]"
        >
          暂无数据
        </div>
      </div>
    </div>
  </section>
</template>
