<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { Check, Copy, GitCompareArrows, LayoutGrid, List } from 'lucide-vue-next'
import RecordsTable from '@/modules/analytics/features/explorer/RecordsTable.vue'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { formatMs, formatMsExact, formatPercent, formatThroughput } from '@/shared/utils/format'
import {
  detectScenarioType,
  formatTopologyCn,
} from '@/modules/analytics/utils/scenario'

const {
  records,
  sortBy,
  sortOrder,
  title = '同并发横向透视矩阵',
  reportName = '',
  defaultMode = 'matrix',
  showRunColumn = false,
} = defineProps<{
  records: PerfRecord[]
  sortBy: string
  sortOrder: 'asc' | 'desc'
  title?: string
  reportName?: string
  defaultMode?: 'matrix' | 'table'
  showRunColumn?: boolean
}>()

const emit = defineEmits<{
  sort: [column: string]
  select: [record: PerfRecord]
  compareSeries: [seriesKey: string]
}>()

const viewMode = shallowRef<'matrix' | 'table'>(defaultMode)
const selectedGroupKey = shallowRef<string>('')
const copied = shallowRef(false)

watch(
  () => defaultMode,
  (mode) => {
    viewMode.value = mode
  },
)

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
  return Array.from(map.values()).sort((a, b) => a.nodeCount - b.nodeCount || a.tokenRatio.localeCompare(b.tokenRatio))
})

watch(
  groups,
  (nextGroups) => {
    if (nextGroups.length === 0) {
      selectedGroupKey.value = ''
      return
    }
    if (!nextGroups.some((g) => g.key === selectedGroupKey.value)) {
      selectedGroupKey.value = nextGroups[0].key
    }
  },
  { immediate: true },
)

const activeGroup = computed<ScenarioGroup | null>(
  () => groups.value.find((g) => g.key === selectedGroupKey.value) ?? groups.value[0] ?? null,
)

interface MatrixRow {
  concurrency: number
  direct: PerfRecord | null
  aggregate: PerfRecord | null
  semantic: PerfRecord | null
  directExtraCount: number
  aggregateExtraCount: number
  semanticExtraCount: number
}

const matrixRows = computed<MatrixRow[]>(() => {
  const recs = activeGroup.value?.records ?? []
  const byConc = new Map<number, { direct: PerfRecord[]; aggregate: PerfRecord[]; semantic: PerfRecord[] }>()

  for (const r of recs) {
    let bucket = byConc.get(r.concurrency)
    if (!bucket) {
      bucket = { direct: [], aggregate: [], semantic: [] }
      byConc.set(r.concurrency, bucket)
    }
    const st = detectScenarioType(r.access_path, r.router_type)
    if (st === 'direct') bucket.direct.push(r)
    else if (st === 'aggregate') bucket.aggregate.push(r)
    else if (st === 'semantic') bucket.semantic.push(r)
  }

  return Array.from(byConc.entries())
    .sort((a, b) => a[0] - b[0])
    .map(([concurrency, b]) => ({
      concurrency,
      direct: b.direct[0] ?? null,
      aggregate: b.aggregate[0] ?? null,
      semantic: b.semantic[0] ?? null,
      directExtraCount: Math.max(0, b.direct.length - 1),
      aggregateExtraCount: Math.max(0, b.aggregate.length - 1),
      semanticExtraCount: Math.max(0, b.semantic.length - 1),
    }))
})

const hasMultiRecordsPerCell = computed(() =>
  matrixRows.value.some(
    (r) => r.directExtraCount > 0 || r.aggregateExtraCount > 0 || r.semanticExtraCount > 0,
  ),
)

const columns = [
  { key: 'direct', label: '直连 Mock', sub: '理论基线', dot: '#0d9488' },
  { key: 'aggregate', label: '聚合路由', sub: 'ACG Aggregate', dot: '#1d4ed8' },
  { key: 'semantic', label: '语义路由', sub: 'ACG Semantic', dot: '#7c3aed' },
] as const

type ColKey = (typeof columns)[number]['key']

function getCellRecord(row: MatrixRow, col: ColKey): PerfRecord | null {
  return row[col]
}

function getOverheadMs(row: MatrixRow, col: ColKey): number | null {
  if (col === 'direct') return null
  const target = row[col]
  const base = row.direct
  if (!target || !base || target.p90_ttft === null || base.p90_ttft === null) return null
  return Math.round(target.p90_ttft - base.p90_ttft)
}

async function copyMarkdownReport() {
  const grp = activeGroup.value
  const header = `### ${reportName || title}${grp ? ` (${grp.label})` : ''}`
  const lines = [
    header,
    '',
    '| 并发 | 直连 Mock (P90 TTFT / 吞吐) | 聚合路由 (P90 TTFT / 吞吐) | 语义路由 (P90 TTFT / 吞吐) |',
    '| :--- | :--- | :--- | :--- |',
  ]

  const fmtCell = (r: PerfRecord | null, overhead: number | null) => {
    if (!r) return '未测'
    const slo = r.slo_passed === true ? 'PASS' : r.slo_passed === false ? 'FAIL' : '-'
    const ov = overhead !== null ? ` (${overhead >= 0 ? '+' : ''}${overhead}ms)` : ''
    return `${formatMsExact(r.p90_ttft)}${ov} / ${formatThroughput(r.throughput)} [${slo}]`
  }

  for (const row of matrixRows.value) {
    lines.push(
      `| C=${row.concurrency} | ${fmtCell(row.direct, null)} | ${fmtCell(row.aggregate, getOverheadMs(row, 'aggregate'))} | ${fmtCell(row.semantic, getOverheadMs(row, 'semantic'))} |`,
    )
  }

  try {
    await navigator.clipboard.writeText(lines.join('\n'))
    copied.value = true
    window.setTimeout(() => {
      copied.value = false
    }, 2000)
  } catch {
    // clipboard unavailable
  }
}
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <!-- Card Header -->
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-3.5">
      <div>
        <div class="flex flex-wrap items-center gap-2">
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            {{ viewMode === 'matrix' ? title : '压测明细列表' }}
          </h2>
          <span class="rounded-full bg-[var(--bg-canvas)] px-2 py-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
            {{ records.length }} 条
          </span>
        </div>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          {{
            viewMode === 'matrix'
              ? '同并发横向并排对比三种测试类型，点击任意单元格查看软硬件与错误详情'
              : '支持按列排序，点击任意行展开详情抽屉'
          }}
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <!-- Input/Output Scenario Tabs (when in Matrix Mode) -->
        <div
          v-if="viewMode === 'matrix' && groups.length > 0"
          class="flex flex-wrap items-center gap-1"
        >
          <button
            v-for="grp in groups"
            :key="grp.key"
            type="button"
            class="rounded-lg px-2.5 py-1 font-mono-num text-xs font-semibold transition-all"
            :class="
              activeGroup?.key === grp.key
                ? 'bg-[var(--ink-primary)] text-white shadow-xs'
                : 'bg-[var(--bg-canvas)] text-[var(--ink-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)]'
            "
            @click="selectedGroupKey = grp.key"
          >
            {{ grp.label }}
          </button>
        </div>

        <!-- Copy Markdown Report -->
        <button
          v-if="viewMode === 'matrix' && matrixRows.length > 0"
          type="button"
          class="inline-flex items-center gap-1 rounded-lg border border-[var(--border-hairline)] bg-white px-2.5 py-1 text-xs font-medium text-[var(--ink-secondary)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)]"
          title="复制 Markdown 汇报表格到剪贴板，可直接粘贴发群"
          @click="copyMarkdownReport"
        >
          <Check v-if="copied" class="h-3.5 w-3.5 text-[var(--status-pass)]" />
          <Copy v-else class="h-3.5 w-3.5" />
          {{ copied ? '已复制' : '复制汇报' }}
        </button>

        <!-- View Mode Toggle: Matrix vs Raw List -->
        <div class="seg-track inline-flex items-center gap-0.5">
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition-all"
            :class="
              viewMode === 'matrix'
                ? 'bg-white text-[var(--ink-primary)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="viewMode = 'matrix'"
          >
            <LayoutGrid class="h-3.5 w-3.5" />
            透视矩阵
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition-all"
            :class="
              viewMode === 'table'
                ? 'bg-white text-[var(--ink-primary)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="viewMode = 'table'"
          >
            <List class="h-3.5 w-3.5" />
            明细列表
          </button>
        </div>
      </div>
    </div>

    <!-- Mode 1: Horizontal Scenario Pivot Matrix -->
    <div v-if="viewMode === 'matrix'">
      <div
        v-if="hasMultiRecordsPerCell"
        class="flex items-center justify-between bg-[var(--accent-cobalt-soft)]/60 px-5 py-2 text-xs text-[var(--accent-cobalt)]"
      >
        <span>当前包含多轮数据，每个单元格仅展示最新一条；查看完整跨轮次明细请切换至「明细列表」。</span>
        <button
          type="button"
          class="font-semibold underline"
          @click="viewMode = 'table'"
        >
          切换明细列表
        </button>
      </div>

      <div
        v-if="matrixRows.length === 0"
        class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]"
      >
        当前条件下暂无匹配的压测记录
      </div>

      <div v-else class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)]/70">
              <th class="w-24 px-5 py-3 text-[11px] font-semibold text-[var(--ink-muted)]">
                并发度
              </th>
              <th
                v-for="col in columns"
                :key="col.key"
                class="min-w-[230px] px-4 py-3"
              >
                <div class="flex items-center gap-2">
                  <span
                    class="h-2.5 w-2.5 rounded-full"
                    :style="{ backgroundColor: col.dot }"
                  />
                  <span class="text-xs font-bold text-[var(--ink-primary)]">{{ col.label }}</span>
                  <span class="text-[10.5px] font-normal text-[var(--ink-muted)]">
                    {{ col.sub }}
                  </span>
                </div>
              </th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr
              v-for="row in matrixRows"
              :key="row.concurrency"
              class="transition-colors hover:bg-[var(--bg-canvas)]/35"
            >
              <td class="px-5 py-3.5 align-middle font-mono-num text-sm font-bold text-[var(--ink-primary)]">
                C = {{ row.concurrency }}
              </td>

              <td
                v-for="col in columns"
                :key="col.key"
                class="px-3 py-2.5 align-top"
              >
                <div
                  v-if="getCellRecord(row, col.key)"
                  role="button"
                  tabindex="0"
                  class="group relative rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5 transition-all hover:border-[var(--accent-cobalt)] hover:shadow-xs focus:outline-none focus:ring-2 focus:ring-[var(--accent-cobalt)]/30"
                  @click="emit('select', getCellRecord(row, col.key)!)"
                  @keydown.enter="emit('select', getCellRecord(row, col.key)!)"
                >
                  <!-- Primary line: P90 TTFT + Overhead + SLO -->
                  <div class="flex items-center justify-between gap-2">
                    <div class="flex flex-wrap items-baseline gap-1.5 font-mono-num">
                      <span
                        class="text-sm font-bold"
                        :style="{
                          color:
                            getCellRecord(row, col.key)!.slo_ttft_passed === false
                              ? 'var(--status-fail)'
                              : 'var(--ink-primary)',
                        }"
                      >
                        {{ formatMsExact(getCellRecord(row, col.key)!.p90_ttft) }}
                      </span>
                      <span
                        v-if="getOverheadMs(row, col.key) !== null"
                        class="rounded-md bg-[var(--accent-amber-soft)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--accent-amber)]"
                        title="相对同并发直连 Mock 的 P90 TTFT 延迟增量"
                      >
                        {{ getOverheadMs(row, col.key)! >= 0 ? '+' : '' }}{{ getOverheadMs(row, col.key) }}ms
                      </span>
                    </div>

                    <div class="flex items-center gap-1.5">
                      <span
                        v-if="getCellRecord(row, col.key)!.slo_passed === true"
                        class="rounded-md bg-[var(--status-pass-soft)] px-1.5 py-0.5 font-mono-num text-[10px] font-bold text-[var(--status-pass)]"
                      >
                        PASS
                      </span>
                      <span
                        v-else-if="getCellRecord(row, col.key)!.slo_passed === false"
                        class="rounded-md bg-[var(--status-fail-soft)] px-1.5 py-0.5 font-mono-num text-[10px] font-bold text-[var(--status-fail)]"
                      >
                        FAIL
                      </span>
                      <button
                        type="button"
                        class="rounded p-1 text-[var(--ink-muted)] opacity-0 transition-opacity hover:bg-[var(--accent-cobalt-soft)] hover:text-[var(--accent-cobalt)] group-hover:opacity-100"
                        title="以该场景为基准去对比"
                        @click.stop="emit('compareSeries', getCellRecord(row, col.key)!.series_key)"
                      >
                        <GitCompareArrows class="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>

                  <!-- Secondary metrics: Throughput, E2EL, Success Rate, Errors -->
                  <div class="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 font-mono-num text-[11px] text-[var(--ink-secondary)]">
                    <span class="font-semibold text-[var(--accent-cobalt)]">
                      {{ formatThroughput(getCellRecord(row, col.key)!.throughput) }}
                    </span>
                    <span class="text-[var(--ink-muted)]">
                      E2EL {{ formatMs(getCellRecord(row, col.key)!.p90_e2el) }}
                    </span>
                    <span
                      :style="{
                        color:
                          getCellRecord(row, col.key)!.slo_success_passed === false
                            ? 'var(--status-fail)'
                            : 'var(--ink-muted)',
                      }"
                    >
                      {{ formatPercent(getCellRecord(row, col.key)!.success_rate, 1) }}
                    </span>
                    <span
                      v-if="getCellRecord(row, col.key)!.error_count > 0"
                      class="rounded bg-[var(--status-fail-soft)] px-1 text-[10px] font-semibold text-[var(--status-fail)]"
                    >
                      {{ getCellRecord(row, col.key)!.error_count }} 错
                    </span>
                  </div>
                </div>

                <!-- Empty cell -->
                <div
                  v-else
                  class="flex h-[62px] items-center rounded-xl border border-dashed border-[var(--border-hairline)] bg-[var(--bg-canvas)]/45 px-3.5 text-[11px] text-[var(--ink-muted)]"
                >
                  本轮未测
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Mode 2: Full Sortable Records Table (embedded cleanly without double border) -->
    <div v-else>
      <RecordsTable
        :records="records"
        :sort-by="sortBy"
        :sort-order="sortOrder"
        :show-run-column="showRunColumn"
        embedded
        @sort="emit('sort', $event)"
        @select="emit('select', $event)"
        @compare-series="emit('compareSeries', $event)"
      />
    </div>
  </section>
</template>
