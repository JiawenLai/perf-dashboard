<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NRadioButton, NRadioGroup, NSelect, NTag, type SelectOption } from 'naive-ui'
import type { EChartsCoreOption } from 'echarts/core'
import { ExternalLink, TrendingUp } from 'lucide-vue-next'
import BuildInfoPopover from '@/modules/analytics/components/BuildInfoPopover.vue'
import DeltaPill from '@/shared/ui/DeltaPill.vue'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { formatUs } from '@/modules/analytics/utils/acgLifecycle'
import {
  formatMs,
  formatMsExact,
  formatPercent,
  SERIES_PALETTE,
} from '@/shared/utils/format'
import {
  compareTokenRatios,
  detectScenarioType,
  formatDeployModeCn,
  getScenarioMetaByType,
  type ScenarioType,
} from '@/modules/analytics/utils/scenario'
import { compareVersionsAsc } from './useBaselineArchive'

const { records } = defineProps<{
  records: PerfRecord[]
}>()

const emit = defineEmits<{
  selectRecord: [record: PerfRecord]
}>()

type MetricKey =
  | 'max_slo_concurrency'
  | 'p90_acg_overhead_ms'
  | 'acg_req_p90'
  | 'acg_resp_p90'
  | 'p90_ttft'
  | 'p90_e2el'
  | 'success_rate'

const SCENARIO_ORDER: Record<ScenarioType, number> = {
  aggregate: 0,
  semantic: 1,
  direct: 2,
  other: 3,
}

const allMetricTabs: Array<{
  key: MetricKey
  label: string
  unit: string
  acgOnly?: boolean
}> = [
  { key: 'p90_acg_overhead_ms', label: '过ACG总消耗(P90)', unit: 'ms', acgOnly: true },
  { key: 'max_slo_concurrency', label: 'SLO最高并发', unit: '并发' },
  { key: 'acg_req_p90', label: '过ACG(I1-O0)', unit: 'ms', acgOnly: true },
  { key: 'acg_resp_p90', label: '回Perf(O3-I2)', unit: 'ms', acgOnly: true },
  { key: 'p90_ttft', label: 'TTFT P90', unit: 'ms' },
  { key: 'p90_e2el', label: 'E2E P90', unit: 'ms' },
  { key: 'success_rate', label: '成功率', unit: '%' },
]

interface IndexedRecord {
  record: PerfRecord
  version: string
  deployMode: string
  scenarioType: ScenarioType
  algorithm: string
  tokenRatio: string
}

const indexedRecords = computed<IndexedRecord[]>(() =>
  records
    .filter((r) => Boolean(r.version))
    .map((r) => {
      const st = detectScenarioType(r.access_path, r.router_type)
      return {
        record: r,
        version: r.version!,
        deployMode: r.deploy_mode || 'single',
        scenarioType: st,
        algorithm: st === 'direct' ? 'none' : (r.router_algorithm ?? '默认'),
        tokenRatio: r.token_ratio ?? '默认',
      }
    }),
)

// Cascading filter state
const selectedDeployMode = shallowRef<string>('')
const selectedScenarioType = shallowRef<ScenarioType>('aggregate')
const selectedAlgorithm = shallowRef<string>('')
const selectedTokenRatio = shallowRef<string>('')
const activeMetric = shallowRef<MetricKey>('p90_acg_overhead_ms')
const selectedConcurrency = shallowRef<number | 'all'>('all')

// 1. Deploy modes
const availableDeployModes = computed(() => {
  const counts = new Map<string, Set<string>>()
  for (const item of indexedRecords.value) {
    let set = counts.get(item.deployMode)
    if (!set) {
      set = new Set()
      counts.set(item.deployMode, set)
    }
    set.add(item.version)
  }
  const order = ['single', 'cluster']
  return Array.from(counts.entries())
    .sort((a, b) => {
      const ia = order.indexOf(a[0])
      const ib = order.indexOf(b[0])
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib)
    })
    .map(([mode, vers]) => ({
      value: mode,
      label: formatDeployModeCn(mode),
      versionCount: vers.size,
    }))
})

watch(
  availableDeployModes,
  (modes) => {
    if (modes.length === 0) {
      selectedDeployMode.value = ''
      return
    }
    if (!modes.some((m) => m.value === selectedDeployMode.value)) {
      // Pick the mode with most versions, preferring cluster if tied
      const best = [...modes].sort(
        (a, b) => b.versionCount - a.versionCount || (b.value === 'cluster' ? 1 : -1),
      )[0]
      selectedDeployMode.value = best.value
    }
  },
  { immediate: true },
)

const recordsByDeploy = computed(() =>
  indexedRecords.value.filter((r) => r.deployMode === selectedDeployMode.value),
)

// 2. Route modes
const routeModeOptions = computed<SelectOption[]>(() => {
  const versByType = new Map<ScenarioType, Set<string>>()
  for (const item of recordsByDeploy.value) {
    let set = versByType.get(item.scenarioType)
    if (!set) {
      set = new Set()
      versByType.set(item.scenarioType, set)
    }
    set.add(item.version)
  }
  return Array.from(versByType.entries())
    .sort((a, b) => SCENARIO_ORDER[a[0]] - SCENARIO_ORDER[b[0]])
    .map(([st, vers]) => ({
      value: st,
      label: `${getScenarioMetaByType(st).label} (${vers.size} 版)`,
    }))
})

watch(
  routeModeOptions,
  (opts) => {
    if (opts.length === 0) return
    if (!opts.some((o) => o.value === selectedScenarioType.value)) {
      selectedScenarioType.value = opts[0].value as ScenarioType
    }
  },
  { immediate: true },
)

const recordsByRoute = computed(() =>
  recordsByDeploy.value.filter((r) => r.scenarioType === selectedScenarioType.value),
)

// 3. Route algorithms (hidden for direct-to-mock)
const showAlgoFilter = computed(() => selectedScenarioType.value !== 'direct')

const algorithmOptions = computed<SelectOption[]>(() => {
  if (!showAlgoFilter.value) return []
  const versByAlgo = new Map<string, Set<string>>()
  for (const item of recordsByRoute.value) {
    let set = versByAlgo.get(item.algorithm)
    if (!set) {
      set = new Set()
      versByAlgo.set(item.algorithm, set)
    }
    set.add(item.version)
  }
  return Array.from(versByAlgo.entries())
    .sort((a, b) => b[1].size - a[1].size || a[0].localeCompare(b[0]))
    .map(([algo, vers]) => ({
      value: algo,
      label: `${algo} (${vers.size} 版)`,
    }))
})

watch(
  [algorithmOptions, showAlgoFilter],
  ([opts, show]) => {
    if (!show) {
      selectedAlgorithm.value = 'none'
      return
    }
    if (opts.length === 0) {
      selectedAlgorithm.value = ''
      return
    }
    if (!opts.some((o) => o.value === selectedAlgorithm.value)) {
      selectedAlgorithm.value = String(opts[0].value)
    }
  },
  { immediate: true },
)

const recordsByAlgo = computed(() =>
  showAlgoFilter.value
    ? recordsByRoute.value.filter((r) => r.algorithm === selectedAlgorithm.value)
    : recordsByRoute.value,
)

// 4. Token ratios
const availableTokenRatios = computed(() => {
  const versByRatio = new Map<string, Set<string>>()
  for (const item of recordsByAlgo.value) {
    let set = versByRatio.get(item.tokenRatio)
    if (!set) {
      set = new Set()
      versByRatio.set(item.tokenRatio, set)
    }
    set.add(item.version)
  }
  return Array.from(versByRatio.entries())
    .sort((a, b) => compareTokenRatios(a[0], b[0]))
    .map(([ratio, vers]) => ({
      value: ratio,
      versionCount: vers.size,
    }))
})

watch(
  availableTokenRatios,
  (ratios) => {
    if (ratios.length === 0) {
      selectedTokenRatio.value = ''
      return
    }
    if (!ratios.some((r) => r.value === selectedTokenRatio.value)) {
      // Pick first ratio with max version coverage
      const best = [...ratios].sort(
        (a, b) => b.versionCount - a.versionCount || compareTokenRatios(a.value, b.value),
      )[0]
      selectedTokenRatio.value = best.value
    }
  },
  { immediate: true },
)

// Final filtered scenario slice
const scenarioRecords = computed<PerfRecord[]>(() =>
  recordsByAlgo.value
    .filter((r) => r.tokenRatio === selectedTokenRatio.value)
    .map((r) => r.record),
)

const scenarioVersions = computed<string[]>(() =>
  Array.from(new Set(scenarioRecords.value.map((r) => r.version!).filter(Boolean))).sort(
    compareVersionsAsc,
  ),
)

const scenarioConcurrencies = computed<number[]>(() =>
  Array.from(new Set(scenarioRecords.value.map((r) => r.concurrency))).sort((a, b) => a - b),
)

const hasAcgMetrics = computed(() =>
  scenarioRecords.value.some((r) => r.p90_acg_overhead_ms !== null),
)

const visibleMetricTabs = computed(() =>
  hasAcgMetrics.value ? allMetricTabs : allMetricTabs.filter((t) => !t.acgOnly),
)

watch(
  [visibleMetricTabs, () => scenarioRecords.value.length],
  ([tabs, count]) => {
    if (count === 0) return
    if (!tabs.some((t) => t.key === activeMetric.value)) {
      activeMetric.value = tabs[0]?.key ?? 'p90_ttft'
    }
  },
  { immediate: true },
)

watch(scenarioConcurrencies, (concs) => {
  if (selectedConcurrency.value !== 'all' && !concs.includes(selectedConcurrency.value)) {
    selectedConcurrency.value = 'all'
  }
})

const activeConcurrencies = computed(() =>
  selectedConcurrency.value === 'all' ? scenarioConcurrencies.value : [selectedConcurrency.value],
)

const currentMeta = computed(
  () => visibleMetricTabs.value.find((t) => t.key === activeMetric.value) ?? visibleMetricTabs.value[0],
)

function extractMetric(r: PerfRecord, key: Exclude<MetricKey, 'max_slo_concurrency'>): number | null {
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

function calcPctDelta(curr: number | null, prev: number | null): number | null {
  if (curr === null || prev === null || prev <= 0) return null
  return Number((((curr - prev) / prev) * 100).toFixed(1))
}

// Per-version highest SLO-compliant concurrency summary
interface MaxConcurrencyRow {
  version: string
  maxPassConcurrency: number | null
  maxTestedConcurrency: number
  record: PerfRecord
  passed: boolean
  concPctDelta: number | null
  concImproved: boolean | null
  acgPctDelta: number | null
  acgImproved: boolean | null
  ttftPctDelta: number | null
  ttftImproved: boolean | null
}

const maxConcurrencyRows = computed<MaxConcurrencyRow[]>(() => {
  const byVersion = new Map<string, PerfRecord[]>()
  for (const r of scenarioRecords.value) {
    if (!r.version) continue
    const list = byVersion.get(r.version)
    if (list) list.push(r)
    else byVersion.set(r.version, [r])
  }

  const rows: MaxConcurrencyRow[] = []
  let prevMaxConc: number | null = null
  let prevRec: PerfRecord | null = null

  for (const ver of scenarioVersions.value) {
    const list = (byVersion.get(ver) ?? []).slice().sort((a, b) => a.concurrency - b.concurrency)
    if (list.length === 0) continue

    const passing = list.filter((r) => r.slo_passed === true)
    const lastPassing = passing.length > 0 ? passing[passing.length - 1] : null
    const chosen = lastPassing ?? list[0]
    const maxPassConcurrency = lastPassing ? lastPassing.concurrency : null
    const maxTestedConcurrency = list[list.length - 1].concurrency

    const concPctDelta =
      maxPassConcurrency !== null && prevMaxConc !== null
        ? calcPctDelta(maxPassConcurrency, prevMaxConc)
        : null
    const concImproved = concPctDelta !== null ? concPctDelta > 0 : null

    const acgPctDelta = prevRec
      ? calcPctDelta(chosen.p90_acg_overhead_ms, prevRec.p90_acg_overhead_ms)
      : null
    const acgImproved = acgPctDelta !== null ? acgPctDelta < 0 : null

    const ttftPctDelta = prevRec ? calcPctDelta(chosen.p90_ttft, prevRec.p90_ttft) : null
    const ttftImproved = ttftPctDelta !== null ? ttftPctDelta < 0 : null

    rows.push({
      version: ver,
      maxPassConcurrency,
      maxTestedConcurrency,
      record: chosen,
      passed: lastPassing !== null,
      concPctDelta,
      concImproved,
      acgPctDelta,
      acgImproved,
      ttftPctDelta,
      ttftImproved,
    })

    if (maxPassConcurrency !== null) prevMaxConc = maxPassConcurrency
    prevRec = chosen
  }

  return rows
})

// Per-concurrency version-over-version rows
interface EvolutionRow {
  version: string
  concurrency: number
  record: PerfRecord
  acgPctDelta: number | null
  acgImproved: boolean | null
  ttftPctDelta: number | null
  ttftImproved: boolean | null
}

const evolutionRows = computed<EvolutionRow[]>(() => {
  const byKey = new Map<string, PerfRecord>()
  for (const r of scenarioRecords.value) {
    if (!r.version) continue
    const k = `${r.version}::${r.concurrency}`
    if (!byKey.has(k)) byKey.set(k, r)
  }

  const rows: EvolutionRow[] = []
  for (const conc of activeConcurrencies.value) {
    let prevRec: PerfRecord | null = null
    for (const ver of scenarioVersions.value) {
      const rec = byKey.get(`${ver}::${conc}`)
      if (!rec) continue

      const acgPctDelta = prevRec
        ? calcPctDelta(rec.p90_acg_overhead_ms, prevRec.p90_acg_overhead_ms)
        : null
      const acgImproved = acgPctDelta !== null ? acgPctDelta < 0 : null

      const ttftPctDelta = prevRec ? calcPctDelta(rec.p90_ttft, prevRec.p90_ttft) : null
      const ttftImproved = ttftPctDelta !== null ? ttftPctDelta < 0 : null

      rows.push({
        version: ver,
        concurrency: conc,
        record: rec,
        acgPctDelta,
        acgImproved,
        ttftPctDelta,
        ttftImproved,
      })
      prevRec = rec
    }
  }
  return rows
})

// Chart option
const chartOption = computed<EChartsCoreOption>(() => {
  const versions = scenarioVersions.value
  if (versions.length === 0) return {}

  if (activeMetric.value === 'max_slo_concurrency') {
    const byVer = new Map(maxConcurrencyRows.value.map((r) => [r.version, r]))
    const maxVal = Math.max(
      ...maxConcurrencyRows.value.map((r) => r.maxTestedConcurrency),
      100,
    )
    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        textStyle: { fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
      },
      grid: { top: 34, left: 64, right: 28, bottom: 44 },
      xAxis: {
        type: 'category',
        data: versions,
        axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 12, fontWeight: 600 },
      },
      yAxis: {
        type: 'value',
        name: 'SLO 最高合规并发',
        max: Math.ceil((maxVal * 1.15) / 50) * 50,
        nameTextStyle: { fontSize: 11, padding: [0, 0, 0, 14] },
        axisLabel: {
          fontFamily: 'JetBrains Mono, monospace',
          fontSize: 11,
          formatter: 'C={value}',
        },
      },
      series: [
        {
          name: 'SLO 最高并发',
          type: 'bar',
          barMaxWidth: 44,
          data: versions.map((ver) => {
            const row = byVer.get(ver)
            const val = row?.maxPassConcurrency ?? 0
            return {
              value: val,
              itemStyle: {
                color: row?.passed ? SERIES_PALETTE[0] : '#c81e1e',
                borderRadius: [4, 4, 0, 0],
              },
            }
          }),
          label: {
            show: true,
            position: 'top',
            fontFamily: 'JetBrains Mono, monospace',
            fontSize: 11,
            fontWeight: 600,
            formatter: (params: { value?: number }) =>
              params.value && params.value > 0 ? `C=${params.value}` : '未达标',
          },
        },
      ],
    }
  }

  const metricKey = activeMetric.value
  const isSingleVersion = versions.length <= 1
  const byKey = new Map<string, PerfRecord>()
  for (const r of scenarioRecords.value) {
    if (!r.version) continue
    const k = `${r.version}::${r.concurrency}`
    if (!byKey.has(k)) byKey.set(k, r)
  }

  const sloLines: Array<{ yAxis: number; name: string }> = []
  if (metricKey === 'p90_acg_overhead_ms') {
    const thresholds = new Set<number>()
    for (const r of scenarioRecords.value) {
      if (r.slo?.p90_acg_overhead_ms) thresholds.add(r.slo.p90_acg_overhead_ms)
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO 过ACG ≤ ${val}ms` })
    }
  } else if (metricKey === 'success_rate') {
    const thresholds = new Set<number>()
    for (const r of scenarioRecords.value) {
      if (r.slo?.success_rate_min) {
        thresholds.add(Number((r.slo.success_rate_min * 100).toFixed(2)))
      }
    }
    for (const val of Array.from(thresholds).sort((a, b) => a - b)) {
      sloLines.push({ yAxis: val, name: `SLO ≥ ${val}%` })
    }
  }

  const series = activeConcurrencies.value.map((conc, idx) => {
    const color = SERIES_PALETTE[idx % SERIES_PALETTE.length]
    const data = versions.map((ver) => {
      const rec = byKey.get(`${ver}::${conc}`)
      return rec ? extractMetric(rec, metricKey) : null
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
    grid: { top: 34, left: 66, right: 28, bottom: 60 },
    xAxis: {
      type: 'category',
      data: versions,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 12, fontWeight: 600 },
    },
    yAxis: {
      type: 'value',
      name: `${currentMeta.value.label} (${currentMeta.value.unit})`,
      nameTextStyle: { fontSize: 11, padding: [0, 0, 0, 14] },
      min: metricKey === 'success_rate' ? 90 : undefined,
      max: metricKey === 'success_rate' ? 100.5 : undefined,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
    },
    series,
  }
})
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <!-- Cascading Scenario Filter Bar -->
    <div class="space-y-3 border-b border-[var(--border-hairline)] px-5 py-3.5">
      <div class="flex flex-wrap items-center justify-between gap-2.5">
        <div class="flex items-center gap-2">
          <TrendingUp class="h-4 w-4 text-[var(--accent-cobalt)]" />
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            跨版本基线演进
          </h2>
          <NTag
            v-if="scenarioVersions.length > 0"
            size="small"
            :bordered="false"
            class="font-mono-num"
          >
            {{ scenarioVersions.length }} 个版本
          </NTag>
        </div>

        <span
          v-if="scenarioVersions.length === 1"
          class="text-[11px] text-[var(--ink-muted)]"
        >
          当前场景仅有 {{ scenarioVersions[0] }} 基线；在测试轮次页为更多版本标注基线后自动形成跨版本折线
        </span>
      </div>

      <!-- Row 1: Deploy Mode × Route Mode × Algorithm × Token Ratio -->
      <div v-if="availableDeployModes.length > 0" class="flex flex-wrap items-center gap-2">
        <NRadioGroup
          v-model:value="selectedDeployMode"
          size="small"
          name="evolution-deploy-mode"
        >
          <NRadioButton v-for="m in availableDeployModes" :key="m.value" :value="m.value">
            {{ m.label }}
          </NRadioButton>
        </NRadioGroup>

        <NSelect
          v-if="routeModeOptions.length > 0"
          v-model:value="selectedScenarioType"
          :options="routeModeOptions"
          size="small"
          placeholder="路由模式"
          style="width: 152px"
        />

        <NSelect
          v-if="showAlgoFilter && algorithmOptions.length > 0"
          v-model:value="selectedAlgorithm"
          :options="algorithmOptions"
          size="small"
          placeholder="路由算法"
          style="width: 172px"
        />

        <NRadioGroup
          v-if="availableTokenRatios.length > 0"
          v-model:value="selectedTokenRatio"
          size="small"
          name="evolution-token-ratio"
        >
          <NRadioButton
            v-for="r in availableTokenRatios"
            :key="r.value"
            :value="r.value"
            class="font-mono-num"
          >
            {{ r.value }}
          </NRadioButton>
        </NRadioGroup>
      </div>

      <!-- Row 2: Metric Switcher + Concurrency Filter -->
      <div
        v-if="scenarioVersions.length > 0"
        class="flex flex-wrap items-center justify-between gap-2.5 pt-0.5"
      >
        <NRadioGroup
          v-model:value="activeMetric"
          size="small"
          name="evolution-metric-tabs"
        >
          <NRadioButton v-for="tab in visibleMetricTabs" :key="tab.key" :value="tab.key">
            {{ tab.label }}
          </NRadioButton>
        </NRadioGroup>

        <NRadioGroup
          v-if="activeMetric !== 'max_slo_concurrency' && scenarioConcurrencies.length > 1"
          v-model:value="selectedConcurrency"
          size="small"
          name="evolution-concurrency"
        >
          <NRadioButton value="all">全部并发</NRadioButton>
          <NRadioButton
            v-for="c in scenarioConcurrencies"
            :key="c"
            :value="c"
            class="font-mono-num"
          >
            C={{ c }}
          </NRadioButton>
        </NRadioGroup>
      </div>
    </div>

    <!-- Empty State -->
    <div
      v-if="scenarioVersions.length === 0"
      class="px-5 py-14 text-center text-xs text-[var(--ink-muted)]"
    >
      暂无可用于演进对比的官方基线数据；请先在测试轮次页将合格轮次标注为版本基线。
    </div>

    <!-- Content: Chart Above, Table Below -->
    <div v-else class="space-y-4 p-5">
      <!-- Evolution Chart -->
      <div class="rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-3">
        <EChartCanvas :option="chartOption" height="296px" />
      </div>

      <!-- Table A: Max SLO-Compliant Concurrency per Version -->
      <div
        v-if="activeMetric === 'max_slo_concurrency'"
        class="overflow-x-auto rounded-[var(--r-md)] border border-[var(--border-hairline)]"
      >
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="whitespace-nowrap px-4 py-2.5">基线版本</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">SLO 最高并发（较上版）</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">过ACG P90 (过 / 回)</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">TTFT P90</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">E2E P90</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">成功率</th>
              <th class="whitespace-nowrap px-4 py-2.5 text-right">详情</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr
              v-for="row in maxConcurrencyRows"
              :key="row.version"
              class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
              :style="
                !row.passed
                  ? {
                      backgroundColor: 'var(--status-fail-soft)',
                      boxShadow: 'inset 3px 0 0 var(--status-fail)',
                    }
                  : undefined
              "
              @click="emit('selectRecord', row.record)"
            >
              <td class="whitespace-nowrap px-4 py-2.5">
                <BuildInfoPopover
                  :build-info="row.record.build_info"
                  :fallback-version="row.version"
                  :trigger-label="row.version"
                  compact
                />
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <template v-if="row.maxPassConcurrency !== null">
                  <span class="text-[13px] font-bold text-[var(--accent-cobalt)]">
                    C={{ row.maxPassConcurrency }}
                  </span>
                  <DeltaPill
                    v-if="row.concPctDelta !== null"
                    class="ml-1.5"
                    :pct="row.concPctDelta"
                    :improved="row.concImproved"
                  />
                  <div class="text-[10.5px] text-[var(--ink-muted)]">
                    {{
                      row.maxPassConcurrency < row.maxTestedConcurrency
                        ? `最高测至 C=${row.maxTestedConcurrency}`
                        : '全档达标'
                    }}
                  </div>
                </template>
                <template v-else>
                  <div class="font-bold text-[var(--status-fail)]">全档未达标</div>
                  <div class="text-[10.5px] text-[var(--ink-muted)]">
                    参考最低 C={{ row.record.concurrency }}
                  </div>
                </template>
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <template v-if="row.record.p90_acg_overhead_ms !== null">
                  <div>
                    <span class="font-semibold text-[var(--ink-primary)]">
                      {{ formatMsExact(row.record.p90_acg_overhead_ms) }}
                    </span>
                    <DeltaPill
                      v-if="row.acgPctDelta !== null"
                      class="ml-1.5"
                      :pct="row.acgPctDelta"
                      :improved="row.acgImproved"
                    />
                  </div>
                  <div class="text-[10.5px] text-[var(--ink-muted)]">
                    {{ formatUs(row.record.acg_lifecycle_us?.req_to_mock?.p90) }} /
                    {{ formatUs(row.record.acg_lifecycle_us?.resp_to_perf?.p90) }}
                  </div>
                </template>
                <span v-else class="text-[11px] text-[var(--ink-muted)]">直连</span>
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
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[var(--ink-secondary)]">
                {{ formatMs(row.record.p90_e2el) }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span
                  class="font-semibold"
                  :style="{
                    color:
                      row.record.slo_success_passed === false
                        ? 'var(--status-fail)'
                        : 'var(--status-pass)',
                  }"
                >
                  {{ formatPercent(row.record.success_rate, 2) }}
                </span>
              </td>
              <td class="whitespace-nowrap px-4 py-2.5 text-right" @click.stop>
                <a
                  :href="`/runs/${encodeURIComponent(row.record.run_id)}/benchmarks/${encodeURIComponent(row.record.benchmark_id)}`"
                  target="_blank"
                  rel="noopener"
                  title="新标签页打开并发档位详情"
                  class="inline-flex h-[22px] w-[22px] items-center justify-center rounded-[var(--r-sm)] border border-[var(--border-hairline)] text-[var(--ink-muted)] transition-colors hover:border-[var(--accent-cobalt)] hover:text-[var(--accent-cobalt)]"
                >
                  <ExternalLink class="h-3 w-3" />
                </a>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Table B: Per-Concurrency Version-over-Version Breakdown -->
      <div
        v-else
        class="overflow-x-auto rounded-[var(--r-md)] border border-[var(--border-hairline)]"
      >
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="whitespace-nowrap px-4 py-2.5">并发</th>
              <th class="whitespace-nowrap px-3 py-2.5">基线版本</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">过ACG P90（较上版）</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">过 / 回拆解</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">TTFT P90（较上版）</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">E2E P90</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">成功率</th>
              <th class="whitespace-nowrap px-4 py-2.5 text-right">详情</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr
              v-for="row in evolutionRows"
              :key="`${row.concurrency}-${row.version}`"
              class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
              :style="
                row.record.slo_passed === false
                  ? {
                      backgroundColor: 'var(--status-fail-soft)',
                      boxShadow: 'inset 3px 0 0 var(--status-fail)',
                    }
                  : undefined
              "
              @click="emit('selectRecord', row.record)"
            >
              <td class="whitespace-nowrap px-4 py-2.5 font-mono-num font-bold text-[var(--ink-primary)]">
                C={{ row.concurrency }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5">
                <BuildInfoPopover
                  :build-info="row.record.build_info"
                  :fallback-version="row.version"
                  :trigger-label="row.version"
                  compact
                />
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <template v-if="row.record.p90_acg_overhead_ms !== null">
                  <span
                    class="font-semibold"
                    :style="{
                      color:
                        row.record.slo_acg_passed === false
                          ? 'var(--status-fail)'
                          : 'var(--ink-primary)',
                    }"
                  >
                    {{ formatMsExact(row.record.p90_acg_overhead_ms) }}
                  </span>
                  <DeltaPill
                    v-if="row.acgPctDelta !== null"
                    class="ml-1.5"
                    :pct="row.acgPctDelta"
                    :improved="row.acgImproved"
                  />
                </template>
                <span v-else class="text-[11px] text-[var(--ink-muted)]">直连</span>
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
                <span v-else class="text-[var(--ink-muted)]">—</span>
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
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[var(--ink-secondary)]">
                {{ formatMs(row.record.p90_e2el) }}
              </td>
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span
                  class="font-semibold"
                  :style="{
                    color:
                      row.record.slo_success_passed === false
                        ? 'var(--status-fail)'
                        : 'var(--status-pass)',
                  }"
                >
                  {{ formatPercent(row.record.success_rate, 2) }}
                </span>
              </td>
              <td class="whitespace-nowrap px-4 py-2.5 text-right" @click.stop>
                <a
                  :href="`/runs/${encodeURIComponent(row.record.run_id)}/benchmarks/${encodeURIComponent(row.record.benchmark_id)}`"
                  target="_blank"
                  rel="noopener"
                  title="新标签页打开并发档位详情"
                  class="inline-flex h-[22px] w-[22px] items-center justify-center rounded-[var(--r-sm)] border border-[var(--border-hairline)] text-[var(--ink-muted)] transition-colors hover:border-[var(--accent-cobalt)] hover:text-[var(--accent-cobalt)]"
                >
                  <ExternalLink class="h-3 w-3" />
                </a>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>
