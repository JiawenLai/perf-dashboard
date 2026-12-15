<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import { TrendingUp } from 'lucide-vue-next'
import DeltaPill from '@/shared/ui/DeltaPill.vue'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import SloBadge from '@/shared/ui/SloBadge.vue'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import {
  formatMsExact,
  formatPercent,
  formatThroughput,
  SERIES_PALETTE,
} from '@/shared/utils/format'
import {
  detectScenarioType,
  formatTopologyCn,
  getScenarioMeta,
} from '@/modules/analytics/utils/scenario'

const { records } = defineProps<{
  records: PerfRecord[]
}>()

const emit = defineEmits<{
  selectRecord: [record: PerfRecord]
}>()

type MetricKey = 'p90_ttft' | 'throughput' | 'p90_e2el' | 'success_rate'

const metricTabs: Array<{ key: MetricKey; label: string; unit: string }> = [
  { key: 'p90_ttft', label: 'P90 TTFT', unit: 'ms' },
  { key: 'throughput', label: '总吞吐', unit: 'tok/s' },
  { key: 'p90_e2el', label: 'P90 E2EL', unit: 'ms' },
  { key: 'success_rate', label: '成功率', unit: '%' },
]

const selectedScenarioKey = shallowRef('')
const activeMetric = shallowRef<MetricKey>('p90_ttft')
const selectedConcurrency = shallowRef<number | null>(null)

function compareVersionsAsc(a: string, b: string): number {
  const parse = (v: string) =>
    v
      .replace(/^v/i, '')
      .split('.')
      .map((part) => {
        const n = Number(part)
        return Number.isNaN(n) ? part : n
      })
  const pa = parse(a)
  const pb = parse(b)
  const len = Math.max(pa.length, pb.length)
  for (let i = 0; i < len; i++) {
    const va = pa[i] ?? 0
    const vb = pb[i] ?? 0
    if (typeof va === 'number' && typeof vb === 'number') {
      if (va !== vb) return va - vb
    } else {
      const cmp = String(va).localeCompare(String(vb))
      if (cmp !== 0) return cmp
    }
  }
  return a.localeCompare(b)
}

interface EvolutionScenario {
  key: string
  label: string
  nodeCount: number
  scenarioLabel: string
  tokenRatio: string
  records: PerfRecord[]
  versions: string[]
  concurrencies: number[]
}

const scenarios = computed<EvolutionScenario[]>(() => {
  const map = new Map<string, EvolutionScenario>()
  for (const r of records) {
    if (!r.version) continue
    const st = detectScenarioType(r.access_path, r.router_type)
    const meta = getScenarioMeta(r.access_path, r.router_type)
    const ratio = r.token_ratio ?? '-'
    const topo = formatTopologyCn(r.node_count)
    const key = `${r.node_count}::${st}::${ratio}`
    const existing = map.get(key)
    if (existing) {
      existing.records.push(r)
    } else {
      map.set(key, {
        key,
        label: `${topo} · ${meta.label} · ${ratio}`,
        nodeCount: r.node_count,
        scenarioLabel: meta.label,
        tokenRatio: ratio,
        records: [r],
        versions: [],
        concurrencies: [],
      })
    }
  }

  return Array.from(map.values())
    .map((sc) => ({
      ...sc,
      versions: Array.from(new Set(sc.records.map((r) => r.version!).filter(Boolean))).sort(
        compareVersionsAsc,
      ),
      concurrencies: Array.from(new Set(sc.records.map((r) => r.concurrency))).sort(
        (a, b) => a - b,
      ),
    }))
    .sort((a, b) => b.versions.length - a.versions.length || a.nodeCount - b.nodeCount || a.label.localeCompare(b.label))
})

watch(
  scenarios,
  (list) => {
    if (list.length === 0) {
      selectedScenarioKey.value = ''
      return
    }
    if (!list.some((s) => s.key === selectedScenarioKey.value)) {
      selectedScenarioKey.value = list[0].key
    }
  },
  { immediate: true },
)

const activeScenario = computed<EvolutionScenario | null>(
  () => scenarios.value.find((s) => s.key === selectedScenarioKey.value) ?? scenarios.value[0] ?? null,
)

watch(activeScenario, (sc) => {
  if (
    selectedConcurrency.value !== null &&
    (!sc || !sc.concurrencies.includes(selectedConcurrency.value))
  ) {
    selectedConcurrency.value = null
  }
})

const activeConcurrencies = computed(() => {
  if (!activeScenario.value) return []
  if (selectedConcurrency.value !== null) return [selectedConcurrency.value]
  return activeScenario.value.concurrencies
})

function extractMetric(r: PerfRecord, key: MetricKey): number | null {
  if (key === 'success_rate') {
    return r.success_rate !== null ? Number((r.success_rate * 100).toFixed(2)) : null
  }
  return r[key]
}

interface EvolutionRow {
  version: string
  concurrency: number
  record: PerfRecord
  prevVersion: string | null
  ttftPctDelta: number | null
  ttftImproved: boolean | null
  tpPctDelta: number | null
  tpImproved: boolean | null
}

const evolutionRows = computed<EvolutionRow[]>(() => {
  const sc = activeScenario.value
  if (!sc) return []

  // Map (version, concurrency) -> record
  const byKey = new Map<string, PerfRecord>()
  for (const r of sc.records) {
    if (!r.version) continue
    const k = `${r.version}::${r.concurrency}`
    if (!byKey.has(k)) byKey.set(k, r)
  }

  const rows: EvolutionRow[] = []
  for (const conc of activeConcurrencies.value) {
    let prevRec: PerfRecord | null = null
    let prevVer: string | null = null

    for (const ver of sc.versions) {
      const rec = byKey.get(`${ver}::${conc}`)
      if (!rec) continue

      let ttftPctDelta: number | null = null
      let ttftImproved: boolean | null = null
      let tpPctDelta: number | null = null
      let tpImproved: boolean | null = null

      if (prevRec) {
        if (rec.p90_ttft !== null && prevRec.p90_ttft !== null && prevRec.p90_ttft > 0) {
          ttftPctDelta = Number((((rec.p90_ttft - prevRec.p90_ttft) / prevRec.p90_ttft) * 100).toFixed(1))
          ttftImproved = ttftPctDelta < 0
        }
        if (rec.throughput !== null && prevRec.throughput !== null && prevRec.throughput > 0) {
          tpPctDelta = Number((((rec.throughput - prevRec.throughput) / prevRec.throughput) * 100).toFixed(1))
          tpImproved = tpPctDelta > 0
        }
      }

      rows.push({
        version: ver,
        concurrency: conc,
        record: rec,
        prevVersion: prevVer,
        ttftPctDelta,
        ttftImproved,
        tpPctDelta,
        tpImproved,
      })

      prevRec = rec
      prevVer = ver
    }
  }
  return rows
})

const currentMeta = computed(
  () => metricTabs.find((t) => t.key === activeMetric.value) ?? metricTabs[0],
)

const chartOption = computed<EChartsOption>(() => {
  const sc = activeScenario.value
  if (!sc) return {}

  const versions = sc.versions
  const isSingleVersion = versions.length <= 1
  const byKey = new Map<string, PerfRecord>()
  for (const r of sc.records) {
    if (!r.version) continue
    const k = `${r.version}::${r.concurrency}`
    if (!byKey.has(k)) byKey.set(k, r)
  }

  const sloLines: Array<{ yAxis: number; name: string }> = []
  if (activeMetric.value === 'p90_ttft') {
    const thresholds = new Set<number>()
    for (const r of sc.records) {
      if (r.slo?.p90_ttft_ms) thresholds.add(r.slo.p90_ttft_ms)
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO ${val}ms` })
    }
  } else if (activeMetric.value === 'success_rate') {
    const thresholds = new Set<number>()
    for (const r of sc.records) {
      if (r.slo?.success_rate_min) {
        thresholds.add(Number((r.slo.success_rate_min * 100).toFixed(2)))
      }
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO ${val}%` })
    }
  }

  const series = activeConcurrencies.value.map((conc, idx) => {
    const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
    const data = versions.map((ver) => {
      const rec = byKey.get(`${ver}::${conc}`)
      return rec ? extractMetric(rec, activeMetric.value) : null
    })

    return {
      name: `C=${conc}`,
      type: (isSingleVersion ? 'bar' : 'line') as 'bar' | 'line',
      barMaxWidth: 34,
      connectNulls: true,
      symbol: 'circle',
      symbolSize: 8,
      lineStyle: { width: 2.5, color },
      itemStyle: { color, borderRadius: isSingleVersion ? [6, 6, 0, 0] : undefined },
      data,
      markLine:
        idx === 0 && sloLines.length > 0
          ? {
              silent: true,
              symbol: 'none',
              lineStyle: { color: '#dc2626', type: 'dashed' as const, width: 1.5 },
              label: {
                formatter: '{b}',
                color: '#dc2626',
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
      bottom: 2,
      type: 'scroll',
      textStyle: { color: '#475569', fontSize: 11 },
    },
    grid: { top: 34, left: 66, right: 28, bottom: 64 },
    xAxis: {
      type: 'category',
      name: '基线版本',
      nameLocation: 'middle',
      nameGap: 26,
      nameTextStyle: { color: '#64748b', fontSize: 11 },
      data: versions,
      axisLine: { lineStyle: { color: '#cbd5e1' } },
      axisLabel: { color: '#0f172a', fontFamily: 'JetBrains Mono, monospace', fontSize: 12, fontWeight: 600 },
    },
    yAxis: {
      type: 'value',
      name: `${currentMeta.value.label} (${currentMeta.value.unit})`,
      nameTextStyle: { color: '#64748b', fontSize: 11, padding: [0, 0, 0, 14] },
      min: activeMetric.value === 'success_rate' ? 90 : undefined,
      max: activeMetric.value === 'success_rate' ? 100.5 : undefined,
      splitLine: { lineStyle: { color: '#e2e8f0', type: 'dashed' } },
      axisLabel: { color: '#475569', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series,
  }
})
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <!-- Panel Header -->
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-4">
      <div>
        <div class="flex items-center gap-2">
          <TrendingUp class="h-4 w-4 text-[var(--accent-cobalt)]" />
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            跨版本基线演进趋势
          </h2>
        </div>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          固定同一测试场景，横向追踪历代官方基线的性能变化（如 v1.0.0 → v1.1.0 → v1.2.0）
        </p>
      </div>

      <div v-if="scenarios.length > 0" class="flex flex-wrap items-center gap-2">
        <!-- Scenario Selector -->
        <select
          v-model="selectedScenarioKey"
          aria-label="选择演进场景"
          class="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-1.5 text-xs font-semibold text-[var(--ink-primary)] focus:border-[var(--accent-cobalt)] focus:bg-white focus:outline-none"
        >
          <option v-for="sc in scenarios" :key="sc.key" :value="sc.key">
            {{ sc.label }} ({{ sc.versions.length }} 个版本)
          </option>
        </select>

        <!-- Metric Tabs -->
        <div class="seg-track inline-flex items-center gap-0.5">
          <button
            v-for="tab in metricTabs"
            :key="tab.key"
            type="button"
            class="rounded-lg px-2.5 py-1 text-xs font-medium transition-all"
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
    </div>

    <!-- Empty state -->
    <div
      v-if="!activeScenario"
      class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]"
    >
      暂无已标注的基线数据；请在上方「版本基线档案」中将测试轮次设为基线。
    </div>

    <div v-else class="space-y-4 p-5">
      <!-- Concurrency Filter + Single-version Hint -->
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex flex-wrap items-center gap-1.5 text-xs">
          <span class="text-[11px] font-medium text-[var(--ink-muted)]">并发档位：</span>
          <button
            type="button"
            class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors"
            :class="
              selectedConcurrency === null
                ? 'border-[var(--ink-primary)] bg-[var(--ink-primary)] text-white'
                : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
            "
            @click="selectedConcurrency = null"
          >
            全部并发
          </button>
          <button
            v-for="c in activeScenario.concurrencies"
            :key="c"
            type="button"
            class="rounded-full border px-2.5 py-0.5 font-mono-num text-[11px] font-medium transition-colors"
            :class="
              selectedConcurrency === c
                ? 'border-[var(--ink-primary)] bg-[var(--ink-primary)] text-white'
                : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
            "
            @click="selectedConcurrency = c"
          >
            C={{ c }}
          </button>
        </div>

        <span
          v-if="activeScenario.versions.length <= 1"
          class="rounded-lg bg-[var(--accent-cobalt-soft)] px-2.5 py-1 text-[11px] text-[var(--accent-cobalt)]"
        >
          当前该场景仅有 {{ activeScenario.versions[0] }} 基线；在上方为新版本标注基线后将自动生成跨版本连线趋势
        </span>
      </div>

      <!-- 1. Version-over-Version Data Table -->
      <div class="overflow-x-auto rounded-xl border border-[var(--border-hairline)]">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)]/70 text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="px-4 py-2.5">并发</th>
              <th class="px-3 py-2.5">版本</th>
              <th class="px-3 py-2.5">基线轮次</th>
              <th class="px-3 py-2.5 text-right">P90 TTFT（较上版）</th>
              <th class="px-3 py-2.5 text-right">总吞吐（较上版）</th>
              <th class="px-3 py-2.5 text-right">P90 E2EL</th>
              <th class="px-3 py-2.5 text-right">成功率</th>
              <th class="px-4 py-2.5 text-center">SLO</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr
              v-for="row in evolutionRows"
              :key="`${row.concurrency}-${row.version}`"
              class="cursor-pointer transition-colors hover:bg-[var(--accent-cobalt-soft)]/30"
              @click="emit('selectRecord', row.record)"
            >
              <td class="whitespace-nowrap px-4 py-2.5 font-mono-num font-bold text-[var(--ink-primary)]">
                C={{ row.concurrency }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 font-mono-num font-bold text-[var(--accent-cobalt)]">
                {{ row.version }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 font-mono-num text-[11px] text-[var(--ink-secondary)]">
                {{ row.record.run_id ?? row.record.execution_id }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatMsExact(row.record.p90_ttft) }}
                </span>
                <DeltaPill
                  v-if="row.ttftPctDelta !== null"
                  class="ml-1.5"
                  :pct="row.ttftPctDelta"
                  :improved="row.ttftImproved"
                />
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span class="font-semibold text-[var(--accent-cobalt)]">
                  {{ formatThroughput(row.record.throughput) }}
                </span>
                <DeltaPill
                  v-if="row.tpPctDelta !== null"
                  class="ml-1.5"
                  :pct="row.tpPctDelta"
                  :improved="row.tpImproved"
                />
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[var(--ink-secondary)]">
                {{ formatMsExact(row.record.p90_e2el) }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[var(--ink-secondary)]">
                {{ formatPercent(row.record.success_rate, 2) }}
              </td>
              <td class="whitespace-nowrap px-4 py-2.5 text-center">
                <SloBadge :passed="row.record.slo_passed" :tier="row.record.slo?.tier" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 2. Version-Axis Evolution Chart -->
      <div class="rounded-xl border border-[var(--border-hairline)] bg-white p-3">
        <EChartCanvas :option="chartOption" height="300px" />
      </div>
    </div>
  </section>
</template>
