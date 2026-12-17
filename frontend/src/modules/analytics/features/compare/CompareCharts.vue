<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import type { CompareResponse, PerfRecord } from '@/modules/analytics/types/analytics'
import { SERIES_PALETTE } from '@/shared/utils/format'
import { formatSeriesDisplayName } from '@/modules/analytics/utils/scenario'

const { data } = defineProps<{
  data: CompareResponse
}>()

type AuxMetric =
  | 'p90_acg_overhead_ms'
  | 'acg_req_p90'
  | 'acg_resp_p90'
  | 'p99_p50_ratio'
  | 'p90_e2el'
  | 'success_rate'
  | 'cpu_avg_pct'
  | 'mem_peak_mb'

const auxMetric = shallowRef<AuxMetric>('p90_acg_overhead_ms')

const auxTabs: Array<{ key: AuxMetric; label: string; unit: string }> = [
  { key: 'p90_acg_overhead_ms', label: '过ACG总消耗(P90)', unit: 'ms' },
  { key: 'acg_req_p90', label: '过ACG(I1-O0)', unit: 'ms' },
  { key: 'acg_resp_p90', label: '回Perf(O3-I2)', unit: 'ms' },
  { key: 'p99_p50_ratio', label: '长尾比 P99/P50', unit: 'x' },
  { key: 'p90_e2el', label: 'P90 E2EL', unit: 'ms' },
  { key: 'success_rate', label: '成功率', unit: '%' },
  { key: 'cpu_avg_pct', label: 'CPU %', unit: '%' },
  { key: 'mem_peak_mb', label: '峰值内存', unit: 'GB' },
]

const allSeriesOrdered = computed(() => [data.baseline, ...data.targets])

function getPointValue(
  pt: PerfRecord | null | undefined,
  metric: AuxMetric | 'p90_ttft' | 'throughput',
): number | null {
  if (!pt) return null
  switch (metric) {
    case 'p90_ttft':
      return pt.p90_ttft
    case 'throughput':
      return pt.throughput
    case 'p90_acg_overhead_ms':
      return pt.p90_acg_overhead_ms
    case 'acg_req_p90': {
      const us = pt.acg_lifecycle_us?.req_to_mock?.p90
      return us !== null && us !== undefined ? Number((us / 1000).toFixed(2)) : null
    }
    case 'acg_resp_p90': {
      const us = pt.acg_lifecycle_us?.resp_to_perf?.p90
      return us !== null && us !== undefined ? Number((us / 1000).toFixed(2)) : null
    }
    case 'p99_p50_ratio':
      return pt.p99_p50_ratio
    case 'p90_e2el':
      return pt.p90_e2el
    case 'success_rate':
      return pt.success_rate !== null ? Number((pt.success_rate * 100).toFixed(2)) : null
    case 'cpu_avg_pct':
      return pt.resource_metrics.cpu_avg_pct
    case 'mem_peak_mb':
      return pt.resource_metrics.mem_peak_mb !== null
        ? Number((pt.resource_metrics.mem_peak_mb / 1024).toFixed(2))
        : null
  }
}

const ttftOption = computed<EChartsCoreOption>(() => {
  const concs = data.all_concurrencies
  const sloLines: Array<{ yAxis: number; name: string }> = []

  return {
    tooltip: {
      trigger: 'axis',
      textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
    },
    legend: { bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
    grid: { top: 26, left: 60, right: 24, bottom: 52 },
    xAxis: {
      type: 'category',
      data: concs.map((c) => `C=${c}`),
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: 'P90 TTFT (ms)',
      nameTextStyle: { fontSize: 11 },
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series: allSeriesOrdered.value.map((s, idx) => {
      const byConc = new Map(s.points.map((p) => [p.concurrency, p]))
      const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
      return {
        name:
          idx === 0
            ? `基准A: ${formatSeriesDisplayName(s)}`
            : `对比${String.fromCharCode(65 + idx)}: ${formatSeriesDisplayName(s)}`,
        type: 'line' as const,
        connectNulls: true,
        symbol: idx === 0 ? 'circle' : 'diamond',
        symbolSize: 8,
        lineStyle: { width: idx === 0 ? 2.8 : 2.2, type: idx === 0 ? 'solid' : 'dashed', color },
        itemStyle: { color },
        data: concs.map((c) => getPointValue(byConc.get(c), 'p90_ttft')),
        markLine:
          idx === 0 && sloLines.length > 0
            ? {
                silent: true,
                symbol: 'none',
                lineStyle: { color: '#c81e1e', type: 'dashed' as const, width: 1.4 },
                label: {
                  formatter: '{b}',
                  color: '#c81e1e',
                  fontFamily: 'JetBrains Mono, monospace',
                  fontSize: 11,
                  position: 'insideEndTop' as const,
                },
                data: sloLines,
              }
            : undefined,
      }
    }),
  }
})

const throughputOption = computed<EChartsCoreOption>(() => {
  const concs = data.all_concurrencies
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
    },
    legend: { bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
    grid: { top: 26, left: 60, right: 24, bottom: 52 },
    xAxis: {
      type: 'category',
      data: concs.map((c) => `C=${c}`),
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: '总吞吐 (tok/s)',
      nameTextStyle: { fontSize: 11 },
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series: allSeriesOrdered.value.map((s, idx) => {
      const byConc = new Map(s.points.map((p) => [p.concurrency, p]))
      const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
      return {
        name:
          idx === 0
            ? `基准A: ${formatSeriesDisplayName(s)}`
            : `对比${String.fromCharCode(65 + idx)}: ${formatSeriesDisplayName(s)}`,
        type: 'bar' as const,
        barMaxWidth: 26,
        itemStyle: { color, borderRadius: [3, 3, 0, 0] },
        data: concs.map((c) => getPointValue(byConc.get(c), 'throughput')),
      }
    }),
  }
})

const auxOption = computed<EChartsCoreOption>(() => {
  const concs = data.all_concurrencies
  const meta = auxTabs.find((t) => t.key === auxMetric.value) ?? auxTabs[0]
  const sloLines: Array<{ yAxis: number; name: string }> = []
  if (auxMetric.value === 'p90_acg_overhead_ms') {
    const sloSet = new Set<number>()
    for (const s of allSeriesOrdered.value) {
      if (s.slo?.p90_acg_overhead_ms) sloSet.add(s.slo.p90_acg_overhead_ms)
    }
    for (const v of Array.from(sloSet).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: v, name: `SLO 过ACG ≤ ${v}ms` })
    }
  }
  return {
    tooltip: {
      trigger: 'axis',
      textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
    },
    legend: { bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
    grid: { top: 26, left: 64, right: 24, bottom: 52 },
    xAxis: {
      type: 'category',
      data: concs.map((c) => `C=${c}`),
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: `${meta.label} (${meta.unit})`,
      nameTextStyle: { fontSize: 11 },
      min: auxMetric.value === 'success_rate' ? 90 : undefined,
      max: auxMetric.value === 'success_rate' ? 100.5 : undefined,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series: allSeriesOrdered.value.map((s, idx) => {
      const byConc = new Map(s.points.map((p) => [p.concurrency, p]))
      const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
      return {
        name:
          idx === 0
            ? `基准A: ${formatSeriesDisplayName(s)}`
            : `对比${String.fromCharCode(65 + idx)}: ${formatSeriesDisplayName(s)}`,
        type: 'line' as const,
        connectNulls: true,
        symbol: idx === 0 ? 'circle' : 'rect',
        symbolSize: 8,
        lineStyle: { width: 2.3, color },
        itemStyle: { color },
        data: concs.map((c) => getPointValue(byConc.get(c), auxMetric.value)),
        markLine:
          idx === 0 && sloLines.length > 0
            ? {
                silent: true,
                symbol: 'none',
                lineStyle: { color: '#c81e1e', type: 'dashed' as const, width: 1.4 },
                label: {
                  formatter: '{b}',
                  color: '#c81e1e',
                  fontFamily: 'JetBrains Mono, monospace',
                  fontSize: 11,
                  position: 'insideEndTop' as const,
                },
                data: sloLines,
              }
            : undefined,
      }
    }),
  }
})
</script>

<template>
  <section class="space-y-4">
    <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <div class="bench-panel p-4">
        <div class="mb-2">
          <h3 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            P90 TTFT 延迟对比（越低越好）
          </h3>
          <p class="text-xs text-[var(--ink-muted)]">
            实线为基准组 A，虚线为对比目标组；红线为 SLO 延迟上限
          </p>
        </div>
        <EChartCanvas :option="ttftOption" height="310px" />
      </div>

      <div class="bench-panel p-4">
        <div class="mb-2">
          <h3 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            总吞吐量对比（越高越好）
          </h3>
          <p class="text-xs text-[var(--ink-muted)]">
            按并发度分组直观对比端到端 Token 吞吐增幅
          </p>
        </div>
        <EChartCanvas :option="throughputOption" height="310px" />
      </div>
    </div>

    <div class="bench-panel p-4">
      <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            ACG 网关耗时与辅助指标对比
          </h3>
          <p class="text-xs text-[var(--ink-muted)]">
            切换核查过 ACG (I1-O0)、回 Perf (O3-I2)、长尾比、E2E、成功率及资源开销差异
          </p>
        </div>
        <div class="seg-track flex flex-wrap items-center gap-0.5">
          <button
            v-for="tab in auxTabs"
            :key="tab.key"
            type="button"
            class="rounded-[var(--r-sm)] px-2.5 py-1 text-xs font-medium transition-colors"
            :class="
              auxMetric === tab.key
                ? 'bg-[var(--bg-surface)] text-[var(--accent-cobalt)]'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="auxMetric = tab.key"
          >
            {{ tab.label }}
          </button>
        </div>
      </div>
      <EChartCanvas :option="auxOption" height="280px" />
    </div>
  </section>
</template>
