<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NButton, NRadioButton, NRadioGroup, NTag, useMessage } from 'naive-ui'
import { Copy, GitCompareArrows } from 'lucide-vue-next'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { formatMs, formatMsExact, formatPercent, formatThroughput } from '@/shared/utils/format'
import {
  compareTokenRatios,
  detectScenarioType,
  formatRouteWithAlgo,
  formatTopologyCn,
  getScenarioMetaByType,
  type ScenarioType,
} from '@/modules/analytics/utils/scenario'

const {
  records,
  title = '同并发多算法横向对比',
  reportName = '',
} = defineProps<{
  records: PerfRecord[]
  title?: string
  reportName?: string
}>()

const emit = defineEmits<{
  select: [record: PerfRecord]
  compareSeries: [seriesKey: string]
}>()

const message = useMessage()

type PivotMetric = 'acg' | 'ttft' | 'throughput'
const activeMetric = shallowRef<PivotMetric>('acg')
const selectedGroupKey = shallowRef<string>('')

interface ScenarioGroup {
  key: string
  label: string
  tokenRatio: string
  nodeCount: number
  records: PerfRecord[]
}

const groups = computed<ScenarioGroup[]>(() => {
  const map = new Map<string, ScenarioGroup>()
  const uniqueTopos = new Set(records.map((r) => r.node_count))
  const multiTopo = uniqueTopos.size > 1

  for (const rec of records) {
    const ratio = rec.token_ratio ?? '默认'
    const key = `${rec.node_count}::${ratio}`
    const existing = map.get(key)
    if (existing) {
      existing.records.push(rec)
    } else {
      map.set(key, {
        key,
        label: multiTopo ? `${ratio} · ${formatTopologyCn(rec.node_count)}` : ratio,
        tokenRatio: ratio,
        nodeCount: rec.node_count,
        records: [rec],
      })
    }
  }
  return Array.from(map.values()).sort(
    (a, b) => a.nodeCount - b.nodeCount || compareTokenRatios(a.tokenRatio, b.tokenRatio),
  )
})

watch(
  groups,
  (nextGroups) => {
    if (nextGroups.length === 0) {
      selectedGroupKey.value = ''
      return
    }
    if (!nextGroups.some((g) => g.key === selectedGroupKey.value)) {
      selectedGroupKey.value = nextGroups[nextGroups.length - 1].key
    }
  },
  { immediate: true },
)

const activeGroup = computed<ScenarioGroup | null>(
  () => groups.value.find((g) => g.key === selectedGroupKey.value) ?? groups.value[0] ?? null,
)

interface DynamicColumn {
  key: string
  scenarioType: ScenarioType
  label: string
  dot: string
}

const SCENARIO_ORDER: Record<ScenarioType, number> = {
  direct: 0,
  aggregate: 1,
  semantic: 2,
  other: 3,
}

function routeColumnKey(r: PerfRecord): string {
  const st = detectScenarioType(r.access_path, r.router_type)
  if (st === 'direct') return 'direct::none'
  return `${st}::${r.router_algorithm ?? 'default'}`
}

const dynamicColumns = computed<DynamicColumn[]>(() => {
  const recs = activeGroup.value?.records ?? []
  const map = new Map<string, DynamicColumn>()

  for (const r of recs) {
    const key = routeColumnKey(r)
    if (map.has(key)) continue
    const st = detectScenarioType(r.access_path, r.router_type)
    const meta = getScenarioMetaByType(st)
    map.set(key, {
      key,
      scenarioType: st,
      label: formatRouteWithAlgo(r.access_path, r.router_type, r.router_algorithm),
      dot: meta.color,
    })
  }

  return Array.from(map.values()).sort((a, b) => {
    const orderDiff = SCENARIO_ORDER[a.scenarioType] - SCENARIO_ORDER[b.scenarioType]
    if (orderDiff !== 0) return orderDiff
    return a.label.localeCompare(b.label)
  })
})

interface MatrixRow {
  concurrency: number
  cells: Record<string, PerfRecord | null>
  directRef: PerfRecord | null
  maxValInRow: number
}

function extractMetricVal(rec: PerfRecord): number | null {
  if (activeMetric.value === 'acg') return rec.p90_acg_overhead_ms
  if (activeMetric.value === 'ttft') return rec.p90_ttft
  return rec.throughput
}

const matrixRows = computed<MatrixRow[]>(() => {
  const recs = activeGroup.value?.records ?? []
  const byConc = new Map<number, Map<string, PerfRecord[]>>()

  for (const r of recs) {
    let colMap = byConc.get(r.concurrency)
    if (!colMap) {
      colMap = new Map<string, PerfRecord[]>()
      byConc.set(r.concurrency, colMap)
    }
    const ck = routeColumnKey(r)
    const list = colMap.get(ck)
    if (list) list.push(r)
    else colMap.set(ck, [r])
  }

  return Array.from(byConc.entries())
    .sort((a, b) => a[0] - b[0])
    .map(([concurrency, colMap]) => {
      const cells: Record<string, PerfRecord | null> = {}
      let maxValInRow = 0
      for (const col of dynamicColumns.value) {
        const list = colMap.get(col.key) ?? []
        const rec = list[0] ?? null
        cells[col.key] = rec
        const val = rec ? extractMetricVal(rec) : null
        if (val !== null && val > maxValInRow) {
          maxValInRow = val
        }
      }
      return {
        concurrency,
        cells,
        directRef: cells['direct::none'] ?? null,
        maxValInRow: maxValInRow || 1,
      }
    })
})

function relativeBarPct(row: MatrixRow, rec: PerfRecord): number {
  const val = extractMetricVal(rec)
  if (val === null || val <= 0) return 0
  return Math.max(8, Math.min(100, Math.round((val / row.maxValInRow) * 100)))
}

function getOverheadMs(row: MatrixRow, colKey: string): number | null {
  if (colKey === 'direct::none') return null
  const target = row.cells[colKey]
  if (!target) return null
  if (target.p90_acg_overhead_ms !== null) return Math.round(target.p90_acg_overhead_ms)
  const base = row.directRef
  if (!base || target.p90_ttft === null || base.p90_ttft === null) return null
  return Math.round(target.p90_ttft - base.p90_ttft)
}

function sloBadgeLabel(rec: PerfRecord): { text: string; type: 'success' | 'error' | 'default' } {
  if (rec.slo_passed === true) return { text: 'PASS', type: 'success' }
  if (rec.slo_passed === false) {
    if (rec.slo_acg_passed === false && rec.slo_success_passed === false) {
      return { text: '双项违约', type: 'error' }
    }
    if (rec.slo_acg_passed === false) return { text: 'ACG超标', type: 'error' }
    if (rec.slo_success_passed === false) return { text: '成功率低', type: 'error' }
    return { text: 'FAIL', type: 'error' }
  }
  return { text: 'N/A', type: 'default' }
}

async function copyMarkdownReport() {
  const grp = activeGroup.value
  const cols = dynamicColumns.value
  const header = `### ${reportName || title}${grp ? ` (${grp.label})` : ''}`
  const colHeaders = ['并发', ...cols.map((c) => `${c.label} (过ACG P90 / TTFT / 吞吐)`)]
  const lines = [
    header,
    '',
    `| ${colHeaders.join(' | ')} |`,
    `| ${colHeaders.map(() => ':---').join(' | ')} |`,
  ]

  const fmtCell = (r: PerfRecord | null) => {
    if (!r) return '未测'
    const slo = r.slo_passed === true ? 'PASS' : r.slo_passed === false ? 'FAIL' : '-'
    const acg = r.p90_acg_overhead_ms !== null ? `ACG ${formatMsExact(r.p90_acg_overhead_ms)}` : '直连'
    return `${acg} / TTFT ${formatMsExact(r.p90_ttft)} / ${formatThroughput(r.throughput)} [${slo}]`
  }

  for (const row of matrixRows.value) {
    const vals = cols.map((c) => fmtCell(row.cells[c.key]))
    lines.push(`| C=${row.concurrency} | ${vals.join(' | ')} |`)
  }

  try {
    await navigator.clipboard.writeText(lines.join('\n'))
    message.success('已复制 Markdown 对比汇报表格到剪贴板', { duration: 2200 })
  } catch {
    // clipboard unavailable
  }
}
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <!-- Card Header -->
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-3">
      <div>
        <div class="flex flex-wrap items-center gap-2">
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            {{ title }}
          </h2>
          <NTag size="small" :bordered="false" class="font-mono-num">
            {{ dynamicColumns.length }} 组路由算法
          </NTag>
        </div>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          同输入规格、同并发下横向对比各路由算法表现，点击任意单元穿透 ACG 16 点微秒生命周期
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <!-- Metric Switcher -->
        <NRadioGroup v-model:value="activeMetric" size="small" name="pivot-metric">
          <NRadioButton value="acg">过ACG消耗</NRadioButton>
          <NRadioButton value="ttft">P90 TTFT</NRadioButton>
          <NRadioButton value="throughput">系统吞吐</NRadioButton>
        </NRadioGroup>

        <!-- Input/Output Scenario Tabs -->
        <NRadioGroup
          v-if="groups.length > 0"
          v-model:value="selectedGroupKey"
          size="small"
          name="pivot-group"
        >
          <NRadioButton v-for="grp in groups" :key="grp.key" :value="grp.key" class="font-mono-num">
            {{ grp.label }}
          </NRadioButton>
        </NRadioGroup>

        <!-- Copy Markdown Report -->
        <NButton
          v-if="matrixRows.length > 0"
          size="small"
          secondary
          title="复制 Markdown 动态列汇报表格到剪贴板"
          @click="copyMarkdownReport"
        >
          <template #icon>
            <Copy class="h-3.5 w-3.5" />
          </template>
          复制汇报
        </NButton>
      </div>
    </div>

    <div
      v-if="matrixRows.length === 0"
      class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]"
    >
      暂无可对比的压测记录
    </div>

    <div v-else class="overflow-x-auto">
      <table class="w-full border-collapse text-left text-xs">
        <thead>
          <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
            <th class="w-20 whitespace-nowrap px-4 py-2.5">并发度</th>
            <th
              v-for="col in dynamicColumns"
              :key="col.key"
              class="min-w-[215px] px-4 py-2.5"
            >
              <div class="flex items-center gap-1.5">
                <span class="h-2 w-2 shrink-0 rounded-full" :style="{ backgroundColor: col.dot }" />
                <span class="truncate text-[var(--ink-primary)]">{{ col.label }}</span>
              </div>
            </th>
          </tr>
        </thead>
        <tbody class="divide-y divide-[var(--border-hairline)]">
          <tr
            v-for="row in matrixRows"
            :key="row.concurrency"
            class="transition-colors hover:bg-[var(--bg-subtle)]/50"
          >
            <td class="whitespace-nowrap px-4 py-3 font-mono-num text-xs font-bold text-[var(--ink-primary)]">
              C={{ row.concurrency }}
            </td>

            <td
              v-for="col in dynamicColumns"
              :key="col.key"
              class="px-4 py-3 align-top"
            >
              <div
                v-if="row.cells[col.key]"
                role="button"
                tabindex="0"
                class="group cursor-pointer space-y-1.5 rounded-[var(--r-sm)] transition-colors"
                @click="emit('select', row.cells[col.key]!)"
                @keydown.enter="emit('select', row.cells[col.key]!)"
              >
                <!-- Primary line -->
                <div class="flex items-center justify-between gap-2">
                  <div class="flex flex-wrap items-baseline gap-1.5 font-mono-num">
                    <template v-if="activeMetric === 'acg'">
                      <span
                        class="text-[13.5px] font-bold group-hover:text-[var(--accent-cobalt)]"
                        :style="{
                          color:
                            row.cells[col.key]!.slo_acg_passed === false
                              ? 'var(--status-fail)'
                              : undefined,
                        }"
                      >
                        {{
                          row.cells[col.key]!.p90_acg_overhead_ms !== null
                            ? formatMsExact(row.cells[col.key]!.p90_acg_overhead_ms)
                            : '直连 0 ms'
                        }}
                      </span>
                      <span class="text-[10.5px] text-[var(--ink-muted)]">
                        TTFT {{ formatMs(row.cells[col.key]!.p90_ttft) }}
                      </span>
                    </template>

                    <template v-else-if="activeMetric === 'ttft'">
                      <span
                        class="text-[13.5px] font-bold group-hover:text-[var(--accent-cobalt)]"
                        :style="{
                          color:
                            row.cells[col.key]!.slo_passed === false
                              ? 'var(--status-fail)'
                              : undefined,
                        }"
                      >
                        {{ formatMsExact(row.cells[col.key]!.p90_ttft) }}
                      </span>
                      <span
                        v-if="getOverheadMs(row, col.key) !== null"
                        class="rounded-[var(--r-sm)] px-1.5 py-0.2 text-[10px] font-semibold"
                        style="background: var(--accent-amber-soft); color: var(--accent-amber)"
                      >
                        ACG {{ getOverheadMs(row, col.key) }}ms
                      </span>
                    </template>

                    <template v-else>
                      <span class="text-[13.5px] font-bold text-[var(--accent-cobalt)]">
                        {{ formatThroughput(row.cells[col.key]!.throughput) }}
                      </span>
                    </template>
                  </div>

                  <div class="flex items-center gap-1">
                    <NTag
                      size="tiny"
                      :bordered="false"
                      :type="sloBadgeLabel(row.cells[col.key]!).type"
                      class="font-mono-num font-bold"
                    >
                      {{ sloBadgeLabel(row.cells[col.key]!).text }}
                    </NTag>
                    <button
                      type="button"
                      class="rounded-[var(--r-sm)] p-1 text-[var(--ink-muted)] opacity-0 transition-opacity hover:bg-[var(--accent-cobalt-soft)] hover:text-[var(--accent-cobalt)] group-hover:opacity-100"
                      title="以该曲线为基准去对比"
                      @click.stop="emit('compareSeries', row.cells[col.key]!.series_key)"
                    >
                      <GitCompareArrows class="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <!-- Relative Metric Bar -->
                <div class="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-muted)]">
                  <div
                    class="h-full rounded-full transition-[width] duration-300"
                    :style="{
                      width: `${relativeBarPct(row, row.cells[col.key]!)}%`,
                      backgroundColor:
                        row.cells[col.key]!.slo_passed === false
                          ? 'var(--status-fail)'
                          : col.dot,
                    }"
                  />
                </div>

                <!-- Secondary Metrics -->
                <div class="flex flex-wrap items-center gap-x-2.5 gap-y-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
                  <span v-if="activeMetric !== 'throughput'" class="font-semibold text-[var(--accent-cobalt)]">
                    {{ formatThroughput(row.cells[col.key]!.throughput) }}
                  </span>
                  <span>E2EL {{ formatMs(row.cells[col.key]!.p90_e2el) }}</span>
                  <span
                    :style="{
                      color:
                        row.cells[col.key]!.slo_success_passed === false
                          ? 'var(--status-fail)'
                          : undefined,
                    }"
                  >
                    {{ formatPercent(row.cells[col.key]!.success_rate, 1) }}
                  </span>
                  <span
                    v-if="row.cells[col.key]!.error_count > 0"
                    class="font-semibold"
                    style="color: var(--status-fail)"
                  >
                    {{ row.cells[col.key]!.error_count }} 错
                  </span>
                </div>
              </div>
              <span v-else class="text-[11px] text-[var(--ink-muted)]">未测</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
