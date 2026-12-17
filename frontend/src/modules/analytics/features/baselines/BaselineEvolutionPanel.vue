<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NSelect, type SelectOption } from 'naive-ui'
import type { EChartsCoreOption } from 'echarts/core'
import { TrendingUp } from 'lucide-vue-next'
import DeltaPill from '@/shared/ui/DeltaPill.vue'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import SloBadge from '@/shared/ui/SloBadge.vue'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { formatUs } from '@/modules/analytics/utils/acgLifecycle'
import {
  formatMsExact,
  formatPercent,
  formatThroughput,
  SERIES_PALETTE,
} from '@/shared/utils/format'
import {
  compareTokenRatios,
  detectScenarioType,
  formatDeployModeCn,
  formatRouteWithAlgo,
} from '@/modules/analytics/utils/scenario'

const { records } = defineProps<{
  records: PerfRecord[]
}>()

const emit = defineEmits<{
  selectRecord: [record: PerfRecord]
}>()

type MetricKey =
  | 'p90_acg_overhead_ms'
  | 'p90_ttft'
  | 'throughput'
  | 'acg_req_p90'
  | 'acg_resp_p90'
  | 'p90_e2el'
  | 'success_rate'

const metricTabs: Array<{ key: MetricKey; label: string; unit: string }> = [
  { key: 'p90_acg_overhead_ms', label: '过ACG总消耗(P90)', unit: 'ms' },
  { key: 'p90_ttft', label: 'P90 TTFT', unit: 'ms' },
  { key: 'throughput', label: '总吞吐', unit: 'tok/s' },
  { key: 'acg_req_p90', label: '过ACG(I1-O0)', unit: 'ms' },
  { key: 'acg_resp_p90', label: '回Perf(O3-I2)', unit: 'ms' },
  { key: 'p90_e2el', label: 'P90 E2EL', unit: 'ms' },
  { key: 'success_rate', label: '成功率', unit: '%' },
]

const selectedScenarioKey = shallowRef('')
const activeMetric = shallowRef<MetricKey>('p90_acg_overhead_ms')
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
    const algoKey = st === 'direct' ? 'none' : (r.router_algorithm ?? 'default')
    const ratio = r.token_ratio ?? '-'
    const topo = formatDeployModeCn(r.deploy_mode)
    const routeLabel = formatRouteWithAlgo(r.access_path, r.router_type, r.router_algorithm)
    // Include router_algorithm in scenario grouping key to prevent collisions!
    const key = `${r.deploy_mode}::${st}::${algoKey}::${ratio}`
    const existing = map.get(key)
    if (existing) {
      existing.records.push(r)
    } else {
      map.set(key, {
        key,
        label: `${topo} · ${routeLabel} · ${ratio}`,
        nodeCount: r.node_count,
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
    .sort(
      (a, b) =>
        b.versions.length - a.versions.length ||
        a.nodeCount - b.nodeCount ||
        compareTokenRatios(a.tokenRatio, b.tokenRatio) ||
        a.label.localeCompare(b.label),
    )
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

const scenarioSelectOptions = computed<SelectOption[]>(() =>
  scenarios.value.map((sc) => ({
    label: `${sc.label} (${sc.versions.length} 个版本)`,
    value: sc.key,
  })),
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
  if (key === 'acg_req_p90') {
    const us = r.acg_lifecycle_us?.req_to_mock?.p90
    return us !== null && us !== undefined ? Number((us / 1000).toFixed(2)) : null
  }
  if (key === 'acg_resp_p90') {
    const us = r.acg_lifecycle_us?.resp_to_perf?.p90
    return us !== null && us !== undefined ? Number((us / 1000).toFixed(2)) : null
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

const chartOption = computed<EChartsCoreOption>(() => {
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
  if (activeMetric.value === 'p90_acg_overhead_ms') {
    const thresholds = new Set<number>()
    for (const r of sc.records) {
      if (r.slo?.p90_acg_overhead_ms) thresholds.add(r.slo.p90_acg_overhead_ms)
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO 过ACG ≤ ${val}ms` })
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
      lineStyle: { width: 2.3, color },
      itemStyle: { color, borderRadius: isSingleVersion ? [3, 3, 0, 0] : undefined },
      data,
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
      bottom: 2,
      type: 'scroll',
      textStyle: { fontSize: 11 },
    },
    grid: { top: 34, left: 66, right: 28, bottom: 64 },
    xAxis: {
      type: 'category',
      name: '基线版本',
      nameLocation: 'middle',
      nameGap: 26,
      nameTextStyle: { fontSize: 11 },
      data: versions,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 12, fontWeight: 600 },
    },
    yAxis: {
      type: 'value',
      name: `${currentMeta.value.label} (${currentMeta.value.unit})`,
      nameTextStyle: { fontSize: 11, padding: [0, 0, 0, 14] },
      min: activeMetric.value === 'success_rate' ? 90 : undefined,
      max: activeMetric.value === 'success_rate' ? 100.5 : undefined,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series,
  }
})
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <!-- Panel Header -->
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-3.5">
      <div>
        <div class="flex items-center gap-2">
          <TrendingUp class="h-4 w-4 text-[var(--accent-cobalt)]" />
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            跨版本基线演进趋势（按路由算法精确分组）
          </h2>
        </div>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          固定「形态 × 路由算法 × 输入规格」，横向追踪历代官方基线的 TTFT、吞吐与 ACG 网关耗时变化
        </p>
      </div>

      <div v-if="scenarios.length > 0" class="flex flex-wrap items-center gap-2">
        <NSelect
          v-model:value="selectedScenarioKey"
          :options="scenarioSelectOptions"
          size="small"
          filterable
          placeholder="选择演进场景"
          style="width: 280px"
        />

        <div class="seg-track inline-flex flex-wrap items-center gap-0.5">
          <button
            v-for="tab in metricTabs"
            :key="tab.key"
            type="button"
            class="rounded-[var(--r-sm)] px-2.5 py-1 text-xs font-medium transition-colors"
            :class="
              activeMetric === tab.key
                ? 'bg-[var(--bg-surface)] text-[var(--accent-cobalt)]'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="activeMetric = tab.key"
          >
            {{ tab.label }}
          </button>
        </div>
      </div>
    </div>

    <div
      v-if="!activeScenario"
      class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]"
    >
      暂无已标注的基线数据；请在上方「版本基线档案」中将测试轮次设为基线。
    </div>

    <div v-else class="space-y-4 p-5">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex flex-wrap items-center gap-1.5 text-xs">
          <span class="text-[11px] font-medium text-[var(--ink-muted)]">并发档位：</span>
          <button
            type="button"
            class="rounded-[var(--r-sm)] border px-2.5 py-0.5 text-[11px] font-medium transition-colors"
            :class="
              selectedConcurrency === null
                ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)] text-[var(--accent-cobalt)]'
                : 'border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
            "
            @click="selectedConcurrency = null"
          >
            全部并发
          </button>
          <button
            v-for="c in activeScenario.concurrencies"
            :key="c"
            type="button"
            class="rounded-[var(--r-sm)] border px-2.5 py-0.5 font-mono-num text-[11px] font-medium transition-colors"
            :class="
              selectedConcurrency === c
                ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)] text-[var(--accent-cobalt)]'
                : 'border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
            "
            @click="selectedConcurrency = c"
          >
            C={{ c }}
          </button>
        </div>

        <span
          v-if="activeScenario.versions.length <= 1"
          class="rounded-[var(--r-sm)] bg-[var(--accent-cobalt-soft)] px-2.5 py-1 text-[11px] text-[var(--accent-cobalt)]"
        >
          当前该场景仅有 {{ activeScenario.versions[0] }} 基线；在上方为新版本标注基线后将自动生成跨版本连线趋势
        </span>
      </div>

      <!-- Version-over-Version Data Table -->
      <div class="overflow-x-auto rounded-[var(--r-md)] border border-[var(--border-hairline)]">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="px-4 py-2.5">并发</th>
              <th class="px-3 py-2.5">版本</th>
              <th class="px-3 py-2.5">基线轮次</th>
              <th class="px-3 py-2.5 text-right">P90 TTFT（较上版）</th>
              <th class="px-3 py-2.5 text-right">总吞吐（较上版）</th>
              <th class="px-3 py-2.5 text-right">ACG P90 (过 / 回)</th>
              <th class="px-3 py-2.5 text-right">成功率</th>
              <th class="px-4 py-2.5 text-center">SLO</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr
              v-for="row in evolutionRows"
              :key="`${row.concurrency}-${row.version}`"
              class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
              @click="emit('selectRecord', row.record)"
            >
              <td class="whitespace-nowrap px-4 py-2.5 font-mono-num font-bold text-[var(--ink-primary)]">
                C={{ row.concurrency }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 font-mono-num font-bold text-[var(--accent-cobalt)]">
                {{ row.version }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 font-mono-num text-[11px] text-[var(--ink-secondary)]">
                {{ row.record.run_id }}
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
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[11px]">
                <template v-if="row.record.acg_lifecycle_us">
                  <span class="text-[var(--accent-cobalt)]">
                    {{ formatUs(row.record.acg_lifecycle_us.req_to_mock?.p90) }}
                  </span>
                  <span class="mx-1 text-[var(--ink-muted)]">/</span>
                  <span class="text-[var(--accent-amber)]">
                    {{ formatUs(row.record.acg_lifecycle_us.resp_to_perf?.p90) }}
                  </span>
                </template>
                <span v-else class="text-[var(--ink-muted)]">直连</span>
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

      <!-- Version-Axis Evolution Chart -->
      <div class="rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-3">
        <EChartCanvas :option="chartOption" height="300px" />
      </div>
    </div>
  </section>
</template>
