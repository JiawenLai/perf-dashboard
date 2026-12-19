<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NRadioButton, NRadioGroup, NSelect } from 'naive-ui'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import type { PerfRecord, PerfSeries } from '@/modules/analytics/types/analytics'
import { SERIES_PALETTE } from '@/shared/utils/format'
import {
  compareTokenRatios,
  detectScenarioType,
  formatRouteWithAlgo,
  formatScenarioShort,
  formatSeriesDisplayName,
} from '@/modules/analytics/utils/scenario'

const {
  series,
  records,
  title = '并发扩展趋势与拐点分析',
  singleRunMode = true,
} = defineProps<{
  series: PerfSeries[]
  records: PerfRecord[]
  title?: string
  singleRunMode?: boolean
}>()

const emit = defineEmits<{
  select: [record: PerfRecord]
}>()

type MetricKey =
  | 'p90_acg_overhead_ms'
  | 'p90_ttft'
  | 'pareto'
  | 'prompt_decay'
  | 'throughput'
  | 'p90_e2el'
  | 'success_rate'
  | 'resource_errors'

const activeMetric = shallowRef<MetricKey>('p90_acg_overhead_ms')

const metricTabs: Array<{ key: MetricKey; label: string; unit: string; hint: string }> = [
  {
    key: 'p90_acg_overhead_ms',
    label: '过ACG消耗 (P90)',
    unit: 'ms',
    hint: '经过 ACG 网关总消耗 (I1-O0 + O3-I2) P90，红虚线为 SLO 上限；点击任意数据点直接下钻',
  },
  { key: 'p90_ttft', label: '首字延迟 (P90)', unit: 'ms', hint: '端到端首字延迟 P90，越低越好；点击任意数据点直接下钻排障' },
  {
    key: 'pareto',
    label: '吞吐-延迟拐点',
    unit: 'ms',
    hint: 'X 轴系统总吞吐 vs Y 轴 P90 TTFT，越靠右下越优，点击拐点直接下钻',
  },
  {
    key: 'prompt_decay',
    label: '输入长度衰减',
    unit: 'ms',
    hint: '固定并发下横向对比 1K → 70K → 300K 的 P90 TTFT（直连 Mock vs 各路由算法）',
  },
  { key: 'throughput', label: '总吞吐', unit: 'tok/s', hint: '越高越好，反映系统整体处理能力' },
  { key: 'p90_e2el', label: '端到端 (P90)', unit: 'ms', hint: '完整响应 P90 延迟，越低越好' },
  { key: 'success_rate', label: '成功率', unit: '%', hint: '红虚线为 SLO 最低成功率要求' },
  {
    key: 'resource_errors',
    label: '资源与错误',
    unit: '%',
    hint: '对比 CPU 平均利用率、峰值内存 (GB)、入站带宽 (Gbps) 与错误数',
  },
]

const currentMeta = computed(
  () => metricTabs.find((t) => t.key === activeMetric.value) ?? metricTabs[0],
)

const availableConcurrencies = computed(() =>
  Array.from(new Set(records.map((r) => r.concurrency))).sort((a, b) => a - b),
)
const selectedDecayConc = shallowRef<number>(0)

watch(
  availableConcurrencies,
  (list) => {
    if (list.length === 0) {
      selectedDecayConc.value = 0
      return
    }
    if (!list.includes(selectedDecayConc.value)) {
      selectedDecayConc.value = list[Math.min(1, list.length - 1)]
    }
  },
  { immediate: true },
)

const availableTokenRatios = computed(() =>
  Array.from(new Set(records.map((r) => r.token_ratio).filter((x): x is string => Boolean(x)))).sort(
    compareTokenRatios,
  ),
)

// Default to the heaviest prompt slice (e.g. 300K:1K) when multiple exist to prevent 12-line spaghetti!
const selectedRatioFilter = shallowRef<string>('')

watch(
  availableTokenRatios,
  (list) => {
    if (list.length === 0) return
    if (selectedRatioFilter.value === '') {
      selectedRatioFilter.value = list.length > 1 ? list[list.length - 1] : 'all'
      return
    }
    if (selectedRatioFilter.value !== 'all' && !list.includes(selectedRatioFilter.value)) {
      selectedRatioFilter.value = list[list.length - 1]
    }
  },
  { immediate: true },
)

const filteredSeries = computed(() => {
  if (selectedRatioFilter.value === 'all' || activeMetric.value === 'prompt_decay') {
    return series
  }
  return series.filter((s) => s.token_ratio === selectedRatioFilter.value)
})

const recordById = computed(() => new Map(records.map((r) => [r.benchmark_id, r])))

function seriesDisplayName(s: PerfSeries): string {
  if (singleRunMode) {
    return formatScenarioShort(s)
  }
  return formatSeriesDisplayName(s, false)
}

function extractMetricValue(
  pt: PerfRecord,
  key: 'p90_acg_overhead_ms' | 'p90_ttft' | 'throughput' | 'p90_e2el' | 'success_rate',
): number | null {
  if (key === 'success_rate') {
    return pt.success_rate !== null ? Number((pt.success_rate * 100).toFixed(2)) : null
  }
  return pt[key]
}

function handleChartClick(params: ECElementEvent) {
  const data = params.data as { benchmarkId?: string } | [number, number, number, string] | null | undefined
  let bmId: string | undefined
  if (Array.isArray(data) && typeof data[3] === 'string') {
    bmId = data[3]
  } else if (data && typeof data === 'object' && 'benchmarkId' in data) {
    bmId = data.benchmarkId
  }
  if (!bmId) return
  const rec = recordById.value.get(bmId)
  if (rec) emit('select', rec)
}

const chartOption = computed<EChartsCoreOption>(() => {
  // 1. Pareto: Throughput (X) vs P90 TTFT (Y)
  if (activeMetric.value === 'pareto') {
    const activeSeries = filteredSeries.value
    const sloLines: Array<{ yAxis: number; name: string }> = []

    return {
      tooltip: {
        trigger: 'item',
        textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
        formatter: (params: unknown) => {
          const p = params as { seriesName?: string; value?: [number, number, number, string] }
          if (!p.value) return ''
          return `${p.seriesName ?? ''}<br/>并发 C=${p.value[2]}<br/>总吞吐: ${p.value[0]} tok/s<br/>P90 TTFT: ${p.value[1]} ms<br/><span style="opacity:0.7">点击可下钻详情</span>`
        },
      },
      legend: { type: 'scroll', bottom: 2, textStyle: { fontSize: 11 } },
      grid: { top: 34, left: 66, right: 28, bottom: 72 },
      xAxis: {
        type: 'value',
        name: '系统总吞吐 (tok/s)',
        nameLocation: 'middle',
        nameGap: 26,
        nameTextStyle: { fontSize: 11 },
        axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
      },
      yAxis: {
        type: 'value',
        name: 'P90 TTFT (ms)',
        nameTextStyle: { fontSize: 11, padding: [0, 0, 0, 14] },
        axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
      },
      series: activeSeries.map((s, idx) => {
        const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
        const pts = [...s.points]
          .sort((a, b) => a.concurrency - b.concurrency)
          .filter((pt) => pt.throughput !== null && pt.p90_ttft !== null)
          .map((pt) => [pt.throughput as number, pt.p90_ttft as number, pt.concurrency, pt.benchmark_id])
        return {
          name: seriesDisplayName(s),
          type: 'line' as const,
          symbol: s.access_path === 'direct' ? 'circle' : 'diamond',
          symbolSize: 8,
          lineStyle: {
            width: 2.2,
            type: (s.access_path === 'direct' ? 'dashed' : 'solid') as 'solid' | 'dashed',
            color,
          },
          itemStyle: { color },
          data: pts,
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
  }

  // 2. Prompt Length Decay (1K -> 70K -> 300K at selected concurrency)
  if (activeMetric.value === 'prompt_decay') {
    const concRecs = records.filter((r) => r.concurrency === selectedDecayConc.value)
    const ratios = Array.from(new Set(concRecs.map((r) => r.token_ratio ?? '默认'))).sort(
      compareTokenRatios,
    )

    const routeKeys = Array.from(
      new Set(
        concRecs.map((r) => {
          const st = detectScenarioType(r.access_path, r.router_type)
          return st === 'direct' ? 'direct::none' : `${st}::${r.router_algorithm ?? 'default'}`
        }),
      ),
    ).sort((a, b) =>
      a.startsWith('direct') ? -1 : b.startsWith('direct') ? 1 : a.localeCompare(b),
    )

    const barSeries = routeKeys.map((rk, idx) => {
      const matched = concRecs.filter((r) => {
        const st = detectScenarioType(r.access_path, r.router_type)
        const key = st === 'direct' ? 'direct::none' : `${st}::${r.router_algorithm ?? 'default'}`
        return key === rk
      })
      const first = matched[0]
      const label = first
        ? formatRouteWithAlgo(first.access_path, first.router_type, first.router_algorithm)
        : rk
      const byRatio = new Map(matched.map((r) => [r.token_ratio ?? '默认', r]))
      const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
      return {
        name: label,
        type: 'bar' as const,
        barMaxWidth: 34,
        itemStyle: { color, borderRadius: [3, 3, 0, 0] },
        data: ratios.map((ratio) => {
          const rec = byRatio.get(ratio)
          return rec ? { value: rec.p90_ttft, benchmarkId: rec.benchmark_id } : null
        }),
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
      },
      legend: { type: 'scroll', bottom: 2, textStyle: { fontSize: 11 } },
      grid: { top: 34, left: 66, right: 28, bottom: 72 },
      xAxis: {
        type: 'category',
        name: `输入:输出档位 (C=${selectedDecayConc.value})`,
        nameLocation: 'middle',
        nameGap: 26,
        nameTextStyle: { fontSize: 11 },
        data: ratios,
        axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
      },
      yAxis: {
        type: 'value',
        name: 'P90 TTFT (ms)',
        nameTextStyle: { fontSize: 11 },
        axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
      },
      series: barSeries,
    }
  }

  // 3. Resources (CPU, Peak Mem GB, Inbound Net Gbps) & Errors (ZERO violet!)
  if (activeMetric.value === 'resource_errors') {
    const baseRecs =
      selectedRatioFilter.value === 'all'
        ? records
        : records.filter((r) => r.token_ratio === selectedRatioFilter.value)
    const ordered = [...baseRecs].sort(
      (a, b) =>
        compareTokenRatios(a.token_ratio, b.token_ratio) ||
        a.concurrency - b.concurrency ||
        (a.router_type ?? '').localeCompare(b.router_type ?? ''),
    )
    const labels = ordered.map((r) => {
      const route = formatRouteWithAlgo(r.access_path, r.router_type, r.router_algorithm)
      return `${r.token_ratio ?? ''} ${route} C=${r.concurrency}`.trim()
    })
    return {
      tooltip: {
        trigger: 'axis',
        textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
      },
      legend: { type: 'scroll', bottom: 2, textStyle: { fontSize: 11 } },
      grid: { top: 34, left: 58, right: 58, bottom: 86 },
      xAxis: {
        type: 'category',
        data: labels,
        axisLabel: {
          fontFamily: 'JetBrains Mono, monospace',
          fontSize: 10,
          rotate: labels.length > 6 ? 26 : 0,
        },
      },
      yAxis: [
        {
          type: 'value',
          name: 'CPU % / 内存 GB',
          nameTextStyle: { fontSize: 11 },
          axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
        },
        {
          type: 'value',
          name: '带宽 Gbps / 错误数',
          nameTextStyle: { color: '#c81e1e', fontSize: 11 },
          splitLine: { show: false },
          axisLabel: { color: '#c81e1e', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
        },
      ],
      series: [
        {
          name: 'CPU 平均利用率 (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#1a4be0', borderRadius: [3, 3, 0, 0] },
          data: ordered.map((r) => ({
            value: r.resource_metrics.cpu_avg_pct,
            benchmarkId: r.benchmark_id,
          })),
        },
        {
          name: '峰值内存 (GB)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#d97706', borderRadius: [3, 3, 0, 0] },
          data: ordered.map((r) => ({
            value:
              r.resource_metrics.mem_peak_mb !== null
                ? Number((r.resource_metrics.mem_peak_mb / 1024).toFixed(1))
                : null,
            benchmarkId: r.benchmark_id,
          })),
        },
        {
          name: '入站带宽 (Gbps)',
          type: 'line',
          yAxisIndex: 1,
          symbol: 'triangle',
          symbolSize: 7,
          itemStyle: { color: '#0d9488' },
          lineStyle: { color: '#0d9488', width: 2 },
          data: ordered.map((r) => ({
            value:
              r.resource_metrics.net_in_mbps !== null
                ? Number((r.resource_metrics.net_in_mbps / 1000).toFixed(2))
                : null,
            benchmarkId: r.benchmark_id,
          })),
        },
        {
          name: '错误次数',
          type: 'line',
          yAxisIndex: 1,
          symbol: 'circle',
          symbolSize: 7,
          itemStyle: { color: '#c81e1e' },
          lineStyle: { color: '#c81e1e', width: 2 },
          data: ordered.map((r) => ({ value: r.error_count, benchmarkId: r.benchmark_id })),
        },
      ],
    }
  }

  // 4. Standard Concurrency Scaling Curves
  const metricKey = activeMetric.value
  const activeSeries = filteredSeries.value.filter((s) =>
    s.points.some((pt) => extractMetricValue(pt, metricKey) !== null),
  )
  const activeRecords = activeSeries.flatMap((s) => s.points)
  const concurrencies = Array.from(new Set(activeRecords.map((r) => r.concurrency))).sort(
    (a, b) => a - b,
  )
  const sloLines: Array<{ yAxis: number; name: string }> = []

  if (metricKey === 'p90_acg_overhead_ms') {
    const thresholds = new Set<number>()
    for (const s of activeSeries) {
      if (s.slo?.p90_acg_overhead_ms) thresholds.add(s.slo.p90_acg_overhead_ms)
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO 过ACG ≤ ${val}ms` })
    }
  } else if (metricKey === 'success_rate') {
    const thresholds = new Set<number>()
    for (const s of activeSeries) {
      if (s.slo?.success_rate_min)
        thresholds.add(Number((s.slo.success_rate_min * 100).toFixed(2)))
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO 下限 ${val}%` })
    }
  }

  const chartSeries = activeSeries.map((s, idx) => {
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
        width: 2.2,
        type: (s.access_path === 'direct' ? 'dashed' : 'solid') as 'solid' | 'dashed',
        color,
      },
      itemStyle: { color },
      data: concurrencies.map((c) => {
        const pt = byConc.get(c)
        return pt
          ? { value: extractMetricValue(pt, metricKey), benchmarkId: pt.benchmark_id }
          : null
      }),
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
  })

  return {
    tooltip: {
      trigger: 'axis',
      textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
    },
    legend: {
      type: 'scroll',
      bottom: 2,
      textStyle: { fontSize: 11 },
    },
    grid: { top: 34, left: 66, right: 28, bottom: 72 },
    xAxis: {
      type: 'category',
      name: '并发度',
      nameLocation: 'middle',
      nameGap: 26,
      nameTextStyle: { fontSize: 11 },
      data: concurrencies.map((c) => `C=${c}`),
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: `${currentMeta.value.label} (${currentMeta.value.unit})`,
      nameTextStyle: { fontSize: 11, padding: [0, 0, 0, 14] },
      min: metricKey === 'success_rate' ? 75 : undefined,
      max: metricKey === 'success_rate' ? 100.5 : undefined,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series: chartSeries,
  }
})
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-5 py-3">
      <div>
        <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
          {{ title }}
        </h2>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          {{ currentMeta.hint }}
        </p>
      </div>

      <NSelect
        v-model:value="activeMetric"
        :options="metricTabs.map(({key,label}) => ({value:key,label}))"
        aria-label="分析指标"
        size="small"
        style="width: 186px"
      />
    </div>

    <!-- Sub-toolbar: Concurrency picker for prompt_decay, OR Token ratio slice -->
    <div
      v-if="activeMetric === 'prompt_decay' && availableConcurrencies.length > 0"
      class="flex flex-wrap items-center gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-5 py-2 text-xs"
    >
      <span class="text-[11px] font-medium text-[var(--ink-muted)]">并发档位</span>
      <NRadioGroup v-model:value="selectedDecayConc" size="small" name="trend-decay-conc">
        <NRadioButton
          v-for="c in availableConcurrencies"
          :key="c"
          :value="c"
          class="font-mono-num"
        >
          C={{ c }}
        </NRadioButton>
      </NRadioGroup>
    </div>

    <div
      v-else-if="activeMetric !== 'prompt_decay' && availableTokenRatios.length > 1"
      class="flex flex-wrap items-center gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-5 py-2 text-xs"
    >
      <span class="text-[11px] font-medium text-[var(--ink-muted)]">输入 / 输出</span>
      <NRadioGroup v-model:value="selectedRatioFilter" size="small" name="trend-ratio-slice">
        <NRadioButton
          v-for="ratio in availableTokenRatios"
          :key="ratio"
          :value="ratio"
          class="font-mono-num"
        >
          {{ ratio }}
        </NRadioButton>
        <NRadioButton value="all" class="font-mono-num">
          全部 ({{ availableTokenRatios.length }})
        </NRadioButton>
      </NRadioGroup>
    </div>

    <div class="p-4">
      <div
        v-if="records.length === 0"
        class="flex h-60 items-center justify-center rounded-[var(--r-md)] border border-dashed border-[var(--border-strong)] text-xs text-[var(--ink-muted)]"
      >
        当前条件下暂无可绘制的趋势数据
      </div>
      <EChartCanvas v-else :option="chartOption" height="360px" @point-click="handleChartClick" />
    </div>
  </section>
</template>
