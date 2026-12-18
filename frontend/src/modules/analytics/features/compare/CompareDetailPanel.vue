<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import {
  NButton,
  NRadioButton,
  NRadioGroup,
  NSelect,
  NTag,
  type SelectOption,
  useMessage,
} from 'naive-ui'
import type { EChartsCoreOption } from 'echarts/core'
import { Copy, ExternalLink, TrendingUp } from 'lucide-vue-next'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import DeltaPill from '@/shared/ui/DeltaPill.vue'
import type { PerfRecord, RunSummary } from '@/modules/analytics/types/analytics'
import { formatUs } from '@/modules/analytics/utils/acgLifecycle'
import {
  formatDeltaPct,
  formatMs,
  formatMsExact,
  formatPercent,
  SERIES_PALETTE,
} from '@/shared/utils/format'
import type { MetricDirection, ScenarioCompareRow } from './useRunCompare'

const {
  rows,
  selectedScenarioKey,
  runA,
  runB,
  sloPolicyMismatch,
} = defineProps<{
  rows: ScenarioCompareRow[]
  selectedScenarioKey: string
  runA: RunSummary | null
  runB: RunSummary | null
  sloPolicyMismatch: boolean
}>()

const emit = defineEmits<{
  'update:selectedScenarioKey': [key: string]
}>()

const message = useMessage()

type ChartMetric =
  | 'p90_acg_overhead_ms'
  | 'acg_req_p90'
  | 'acg_resp_p90'
  | 'p90_ttft'
  | 'p90_e2el'
  | 'success_rate'
  | 'cpu_avg_pct'
  | 'mem_peak_mb'

const allMetricTabs: Array<{
  key: ChartMetric
  label: string
  unit: string
  acgOnly?: boolean
}> = [
  { key: 'p90_acg_overhead_ms', label: '过ACG总消耗(P90)', unit: 'ms', acgOnly: true },
  { key: 'acg_req_p90', label: '过ACG(I1-O0)', unit: 'ms', acgOnly: true },
  { key: 'acg_resp_p90', label: '回Perf(O3-I2)', unit: 'ms', acgOnly: true },
  { key: 'p90_ttft', label: 'TTFT P90', unit: 'ms' },
  { key: 'p90_e2el', label: 'E2E P90', unit: 'ms' },
  { key: 'success_rate', label: '成功率', unit: '%' },
  { key: 'cpu_avg_pct', label: 'CPU %', unit: '%' },
  { key: 'mem_peak_mb', label: '峰值内存', unit: 'GB' },
]

const activeMetric = shallowRef<ChartMetric>('p90_acg_overhead_ms')

const scenarioSelectOptions = computed<SelectOption[]>(() =>
  rows.map((r) => {
    const algoPart = r.routeAlgorithm !== '—' ? ` · ${r.routeAlgorithm}` : ''
    const suffix = r.shared
      ? r.regressedCount > 0
        ? ` [↓${r.regressedCount}]`
        : ''
      : ` [仅 ${r.onlySide}]`
    return {
      value: r.key,
      label: `${r.routeModeLabel}${algoPart} · ${r.tokenRatio}${suffix}`,
    }
  }),
)

const activeRow = computed<ScenarioCompareRow | null>(
  () => rows.find((r) => r.key === selectedScenarioKey) ?? rows[0] ?? null,
)

const isDirectScenario = computed(() => activeRow.value?.scenarioType === 'direct')

const visibleMetricTabs = computed(() =>
  isDirectScenario.value ? allMetricTabs.filter((t) => !t.acgOnly) : allMetricTabs,
)

watch(
  [visibleMetricTabs, () => activeRow.value !== null],
  ([tabs, hasRow]) => {
    if (!hasRow) return
    if (!tabs.some((t) => t.key === activeMetric.value)) {
      activeMetric.value = tabs[0]?.key ?? 'p90_ttft'
    }
  },
  { immediate: true },
)

const currentMeta = computed(
  () => visibleMetricTabs.value.find((t) => t.key === activeMetric.value) ?? visibleMetricTabs.value[0],
)

function extractValue(pt: PerfRecord | null, metric: ChartMetric): number | null {
  if (!pt) return null
  switch (metric) {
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
    case 'p90_ttft':
      return pt.p90_ttft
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

const nameA = computed(() =>
  runA ? `基准 A · ${runA.build_info.version || runA.primary_version || runA.run_id}` : '基准 A',
)
const nameB = computed(() =>
  runB ? `目标 B · ${runB.build_info.version || runB.primary_version || runB.run_id}` : '目标 B',
)

const chartOption = computed<EChartsCoreOption>(() => {
  const row = activeRow.value
  if (!row || row.points.length === 0) return {}

  const concs = row.points.map((p) => `C=${p.concurrency}`)
  const dataA = row.points.map((p) => extractValue(p.recordA, activeMetric.value))
  const dataB = row.points.map((p) => extractValue(p.recordB, activeMetric.value))

  const sloLines: Array<{ yAxis: number; name: string }> = []
  if (activeMetric.value === 'p90_acg_overhead_ms') {
    const thresholds = new Set<number>()
    for (const p of row.points) {
      if (p.recordB?.slo?.p90_acg_overhead_ms) thresholds.add(p.recordB.slo.p90_acg_overhead_ms)
      else if (p.recordA?.slo?.p90_acg_overhead_ms) thresholds.add(p.recordA.slo.p90_acg_overhead_ms)
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO 过ACG ≤ ${val}ms` })
    }
  } else if (activeMetric.value === 'success_rate') {
    const thresholds = new Set<number>()
    for (const p of row.points) {
      const sr = p.recordB?.slo?.success_rate_min ?? p.recordA?.slo?.success_rate_min
      if (sr) thresholds.add(Number((sr * 100).toFixed(2)))
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO ≥ ${val}%` })
    }
  }

  return {
    tooltip: {
      trigger: 'axis',
      textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
    },
    legend: { bottom: 2, type: 'scroll', textStyle: { fontSize: 11 } },
    grid: { top: 34, left: 66, right: 28, bottom: 56 },
    xAxis: {
      type: 'category',
      data: concs,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11, fontWeight: 600 },
    },
    yAxis: {
      type: 'value',
      name: `${currentMeta.value.label} (${currentMeta.value.unit})`,
      nameTextStyle: { fontSize: 11, padding: [0, 0, 0, 14] },
      min: activeMetric.value === 'success_rate' ? 90 : undefined,
      max: activeMetric.value === 'success_rate' ? 100.5 : undefined,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series: [
      {
        name: nameA.value,
        type: 'line',
        connectNulls: true,
        symbol: 'circle',
        symbolSize: 8,
        lineStyle: { width: 2.6, type: 'solid', color: SERIES_PALETTE[0] },
        itemStyle: { color: SERIES_PALETTE[0] },
        data: dataA,
        markLine:
          sloLines.length > 0
            ? {
                silent: true,
                symbol: 'none',
                lineStyle: { color: '#c81e1e', type: 'dashed', width: 1.4 },
                label: {
                  formatter: '{b}',
                  color: '#c81e1e',
                  fontFamily: 'JetBrains Mono, monospace',
                  fontSize: 11,
                  position: 'insideEndTop',
                },
                data: sloLines,
              }
            : undefined,
      },
      {
        name: nameB.value,
        type: 'line',
        connectNulls: true,
        symbol: 'diamond',
        symbolSize: 8,
        lineStyle: { width: 2.4, type: 'dashed', color: SERIES_PALETTE[1] },
        itemStyle: { color: SERIES_PALETTE[1] },
        data: dataB,
      },
    ],
  }
})

function dirToImproved(dir: MetricDirection): boolean | null {
  if (dir === 'improved') return true
  if (dir === 'regressed') return false
  return null
}

function benchmarkHref(rec: PerfRecord): string {
  return `/runs/${encodeURIComponent(rec.run_id)}/benchmarks/${encodeURIComponent(rec.benchmark_id)}`
}

async function copyDetailMarkdown() {
  const row = activeRow.value
  if (!row) return
  const title = `${row.routeModeLabel}${row.routeAlgorithm !== '—' ? ` · ${row.routeAlgorithm}` : ''} · ${row.tokenRatio}`
  const lines = [
    `### 逐档明细对比：${title}（${nameA.value} → ${nameB.value}）`,
    '',
    '| 并发 | 过ACG P90 (A → B) | TTFT P90 (A → B) | E2E P90 (A → B) | 成功率 (A → B) | SLO 状态 |',
    '| :--- | ---: | ---: | ---: | ---: | :---: |',
  ]
  for (const p of row.points) {
    const acgText = isDirectScenario.value
      ? '直连'
      : `${formatMsExact(p.acg.aVal)} → ${formatMsExact(p.acg.bVal)}${p.acg.delta !== null ? ` (${formatDeltaPct(p.acg.delta)})` : ''}`
    const ttftText = `${formatMsExact(p.ttft.aVal)} → ${formatMsExact(p.ttft.bVal)}${p.ttft.delta !== null ? ` (${formatDeltaPct(p.ttft.delta)})` : ''}`
    const e2elText = `${formatMs(p.e2el.aVal)} → ${formatMs(p.e2el.bVal)}${p.e2el.delta !== null ? ` (${formatDeltaPct(p.e2el.delta)})` : ''}`
    const srText = `${formatPercent(p.successRate.aVal, 2)} → ${formatPercent(p.successRate.bVal, 2)}`
    const slo = p.sloTransition ?? (p.recordB?.slo_passed === false ? '未达标' : p.recordB?.slo_passed ? '达标' : '—')
    lines.push(`| C=${p.concurrency} | ${acgText} | ${ttftText} | ${e2elText} | ${srText} | ${slo} |`)
  }
  try {
    await navigator.clipboard.writeText(lines.join('\n'))
    message.success('已复制逐档对比表格（Markdown）到剪贴板', { duration: 2200 })
  } catch {
    message.warning('剪贴板不可用', { duration: 2000 })
  }
}
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <!-- Top Scenario Selector & Metric Switcher -->
    <div class="space-y-3 border-b border-[var(--border-hairline)] px-5 py-3.5">
      <div class="flex flex-wrap items-center justify-between gap-2.5">
        <div class="flex flex-wrap items-center gap-2">
          <TrendingUp class="h-4 w-4 text-[var(--accent-cobalt)]" />
          <span class="font-display text-sm font-bold text-[var(--ink-primary)]">场景</span>
          <NSelect
            :value="activeRow?.key ?? null"
            :options="scenarioSelectOptions"
            size="small"
            filterable
            placeholder="选择对比场景"
            style="width: 340px; max-width: 72vw"
            @update:value="(v: string) => emit('update:selectedScenarioKey', v)"
          />
          <NTag
            v-if="activeRow"
            size="small"
            :bordered="false"
            class="font-mono-num"
          >
            {{ activeRow.sharedConcurrencies.length }} 个共有并发档
          </NTag>
        </div>

        <NButton
          v-if="activeRow"
          size="small"
          secondary
          @click="copyDetailMarkdown"
        >
          <template #icon>
            <Copy class="h-3.5 w-3.5" />
          </template>
          复制逐档表格
        </NButton>
      </div>

      <div v-if="activeRow">
        <NRadioGroup
          v-model:value="activeMetric"
          size="small"
          name="compare-detail-metric"
        >
          <NRadioButton v-for="tab in visibleMetricTabs" :key="tab.key" :value="tab.key">
            {{ tab.label }}
          </NRadioButton>
        </NRadioGroup>
      </div>
    </div>

    <div
      v-if="!activeRow"
      class="px-5 py-14 text-center text-xs text-[var(--ink-muted)]"
    >
      暂无可对比的场景数据
    </div>

    <div v-else class="space-y-4 p-5">
      <!-- Dual-Line Overlay Chart -->
      <div class="rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-3">
        <EChartCanvas :option="chartOption" height="300px" />
      </div>

      <!-- Per-Concurrency A -> B Breakdown Table -->
      <div class="overflow-x-auto rounded-[var(--r-md)] border border-[var(--border-hairline)]">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="whitespace-nowrap px-4 py-2.5">并发</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">过ACG P90 (A → B)</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">过 / 回拆解 (B)</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">TTFT P90 (A → B)</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">E2E P90 (A → B)</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">成功率 (A → B)</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-center">
                SLO 状态
                <span v-if="sloPolicyMismatch" class="ml-1 font-normal text-[var(--accent-amber)]">
                  (标准不同)
                </span>
              </th>
              <th class="whitespace-nowrap px-4 py-2.5 text-right">档位详情</th>
            </tr>
          </thead>

          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr
              v-for="p in activeRow.points"
              :key="p.concurrency"
              class="transition-colors hover:bg-[var(--bg-subtle)]"
              :style="
                p.hasRegression
                  ? {
                      backgroundColor: 'var(--status-fail-soft)',
                      boxShadow: 'inset 3px 0 0 var(--status-fail)',
                    }
                  : undefined
              "
            >
              <!-- 并发 -->
              <td class="whitespace-nowrap px-4 py-2.5 font-mono-num font-bold text-[var(--ink-primary)]">
                C={{ p.concurrency }}
                <NTag
                  v-if="!p.shared"
                  size="tiny"
                  :bordered="false"
                  class="ml-1.5"
                >
                  仅 {{ p.recordA ? 'A' : 'B' }}
                </NTag>
              </td>

              <!-- 过ACG P90 -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <template v-if="isDirectScenario">
                  <span class="text-[11px] text-[var(--ink-muted)]">直连</span>
                </template>
                <template v-else>
                  <span class="text-[var(--ink-muted)]">{{ formatMsExact(p.acg.aVal) }}</span>
                  <span class="mx-1 text-[var(--ink-muted)]">→</span>
                  <span class="font-semibold text-[var(--ink-primary)]">
                    {{ formatMsExact(p.acg.bVal) }}
                  </span>
                  <DeltaPill
                    v-if="p.acg.delta !== null"
                    class="ml-1.5"
                    :pct="p.acg.delta"
                    :improved="dirToImproved(p.acg.direction)"
                  />
                </template>
              </td>

              <!-- 过 / 回拆解 -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[11px]">
                <template v-if="p.recordB?.acg_lifecycle_us">
                  <span class="text-[var(--accent-cobalt)]">
                    {{ formatUs(p.recordB.acg_lifecycle_us.req_to_mock?.p90) }}
                  </span>
                  <span class="mx-1 text-[var(--ink-muted)]">/</span>
                  <span class="text-[var(--accent-amber)]">
                    {{ formatUs(p.recordB.acg_lifecycle_us.resp_to_perf?.p90) }}
                  </span>
                </template>
                <span v-else class="text-[var(--ink-muted)]">—</span>
              </td>

              <!-- TTFT P90 -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">{{ formatMsExact(p.ttft.aVal) }}</span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatMsExact(p.ttft.bVal) }}
                </span>
                <DeltaPill
                  v-if="p.ttft.delta !== null"
                  class="ml-1.5"
                  :pct="p.ttft.delta"
                  :improved="dirToImproved(p.ttft.direction)"
                />
              </td>

              <!-- E2E P90 -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">{{ formatMs(p.e2el.aVal) }}</span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-medium text-[var(--ink-primary)]">
                  {{ formatMs(p.e2el.bVal) }}
                </span>
                <DeltaPill
                  v-if="p.e2el.delta !== null"
                  class="ml-1.5"
                  :pct="p.e2el.delta"
                  :improved="dirToImproved(p.e2el.direction)"
                />
              </td>

              <!-- 成功率 -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">
                  {{ formatPercent(p.successRate.aVal, 2) }}
                </span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatPercent(p.successRate.bVal, 2) }}
                </span>
                <DeltaPill
                  v-if="p.successRate.delta !== null && p.successRate.direction !== 'neutral'"
                  class="ml-1.5"
                  :pct="p.successRate.delta"
                  suffix="pp"
                  :improved="dirToImproved(p.successRate.direction)"
                />
              </td>

              <!-- SLO 状态 -->
              <td class="whitespace-nowrap px-3 py-2.5 text-center font-mono-num text-[11px]">
                <template v-if="p.sloTransition === 'FAIL->PASS'">
                  <NTag size="tiny" type="success" :bordered="false">FAIL → PASS</NTag>
                </template>
                <template v-else-if="p.sloTransition === 'PASS->FAIL'">
                  <NTag size="tiny" type="error" :bordered="false">PASS → FAIL</NTag>
                </template>
                <template v-else>
                  <span
                    class="text-[var(--ink-muted)]"
                    :style="
                      p.recordB?.slo_passed === false
                        ? { color: 'var(--status-fail)' }
                        : undefined
                    "
                  >
                    {{
                      p.recordB?.slo_passed === true
                        ? '达标'
                        : p.recordB?.slo_passed === false
                          ? '未达标'
                          : p.recordA?.slo_passed === true
                            ? 'A 达标'
                            : p.recordA?.slo_passed === false
                              ? 'A 未达标'
                              : '—'
                    }}
                  </span>
                </template>
              </td>

              <!-- 档位详情直链 A / B -->
              <td class="whitespace-nowrap px-4 py-2.5 text-right">
                <div class="inline-flex items-center gap-1.5">
                  <a
                    v-if="p.recordA"
                    :href="benchmarkHref(p.recordA)"
                    target="_blank"
                    rel="noopener"
                    title="新标签页打开基准 A 该并发档位详情"
                    class="inline-flex items-center gap-0.5 rounded-[var(--r-sm)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-1.5 py-0.5 font-mono-num text-[11px] font-semibold text-[var(--accent-cobalt)] transition-colors hover:border-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt-soft)]"
                  >
                    A
                    <ExternalLink class="h-2.5 w-2.5" />
                  </a>
                  <a
                    v-if="p.recordB"
                    :href="benchmarkHref(p.recordB)"
                    target="_blank"
                    rel="noopener"
                    title="新标签页打开目标 B 该并发档位详情"
                    class="inline-flex items-center gap-0.5 rounded-[var(--r-sm)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-1.5 py-0.5 font-mono-num text-[11px] font-semibold text-[var(--accent-amber)] transition-colors hover:border-[var(--accent-amber)] hover:bg-[var(--accent-amber-soft)]"
                  >
                    B
                    <ExternalLink class="h-2.5 w-2.5" />
                  </a>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>
