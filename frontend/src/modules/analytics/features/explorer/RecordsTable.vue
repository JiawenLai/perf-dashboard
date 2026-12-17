<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import {
  NButton,
  NCheckbox,
  NPagination,
  NRadioButton,
  NRadioGroup,
  NSelect,
  NTag,
  type SelectOption,
} from 'naive-ui'
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ExternalLink,
  GitCompareArrows,
  RotateCcw,
} from 'lucide-vue-next'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { formatUs } from '@/modules/analytics/utils/acgLifecycle'
import {
  formatBandwidthGbps,
  formatMemGb,
  formatMs,
  formatMsExact,
  formatPercent,
} from '@/shared/utils/format'
import {
  compareTokenRatios,
  detectScenarioType,
  getScenarioMetaByType,
  type ScenarioType,
} from '@/modules/analytics/utils/scenario'

const {
  records,
  title = '全量压测工况点明细',
  showRunColumn = false,
  embedded = false,
} = defineProps<{
  records: PerfRecord[]
  title?: string
  showRunColumn?: boolean
  embedded?: boolean
}>()

const emit = defineEmits<{
  select: [record: PerfRecord]
  compareSeries: [seriesKey: string]
}>()

type LocalSortKey = 'concurrency' | 'p90_ttft' | 'p90_e2el' | 'p90_acg_overhead_ms' | 'success_rate'

const localSortBy = shallowRef<LocalSortKey>('concurrency')
const localSortOrder = shallowRef<'asc' | 'desc'>('asc')

const sortableCols: Array<{ key: LocalSortKey; label: string }> = [
  { key: 'concurrency', label: '并发' },
  { key: 'p90_ttft', label: 'TTFT P90' },
  { key: 'p90_e2el', label: 'E2E P90' },
  { key: 'p90_acg_overhead_ms', label: '过ACG P90 (过 / 回)' },
  { key: 'success_rate', label: '成功率' },
]

function toggleLocalSort(key: LocalSortKey) {
  if (localSortBy.value === key) {
    localSortOrder.value = localSortOrder.value === 'asc' ? 'desc' : 'asc'
  } else {
    localSortBy.value = key
    localSortOrder.value = key === 'concurrency' ? 'asc' : 'desc'
  }
}

const SCENARIO_ORDER: Record<ScenarioType, number> = {
  direct: 0,
  aggregate: 1,
  semantic: 2,
  other: 3,
}

// Rich built-in multi-dimensional filters
const ratioFilter = shallowRef<string>('all')
const routeModeFilter = shallowRef<ScenarioType | null>(null)
const algoFilter = shallowRef<string | null>(null)
const concFilter = shallowRef<number | null>(null)
const onlyFailed = shallowRef(false)
const page = shallowRef(1)
const pageSize = shallowRef(15)
const PAGE_SIZES = [15, 30, 50]

const availableRatios = computed(() =>
  Array.from(
    new Set(records.map((r) => r.token_ratio).filter((x): x is string => Boolean(x))),
  ).sort(compareTokenRatios),
)

const routeModeOptions = computed<SelectOption[]>(() => {
  const seen = new Map<ScenarioType, string>()
  for (const r of records) {
    const st = detectScenarioType(r.access_path, r.router_type)
    if (!seen.has(st)) seen.set(st, getScenarioMetaByType(st).label)
  }
  return Array.from(seen.entries())
    .sort((a, b) => SCENARIO_ORDER[a[0]] - SCENARIO_ORDER[b[0]])
    .map(([value, label]) => ({ value, label }))
})

const algoOptions = computed<SelectOption[]>(() => {
  const set = new Set<string>()
  for (const r of records) {
    if (r.router_algorithm) set.add(r.router_algorithm)
  }
  return Array.from(set)
    .sort((a, b) => a.localeCompare(b))
    .map((v) => ({ value: v, label: v }))
})

const concOptions = computed<SelectOption[]>(() =>
  Array.from(new Set(records.map((r) => r.concurrency)))
    .sort((a, b) => a - b)
    .map((c) => ({ value: c, label: `C=${c}` })),
)

const hasFilters = computed(
  () =>
    ratioFilter.value !== 'all' ||
    routeModeFilter.value !== null ||
    algoFilter.value !== null ||
    concFilter.value !== null ||
    onlyFailed.value,
)

function resetFilters() {
  ratioFilter.value = 'all'
  routeModeFilter.value = null
  algoFilter.value = null
  concFilter.value = null
  onlyFailed.value = false
}

const filteredAndSortedRecords = computed(() => {
  const filtered = records.filter((r) => {
    if (ratioFilter.value !== 'all' && r.token_ratio !== ratioFilter.value) return false
    if (routeModeFilter.value && detectScenarioType(r.access_path, r.router_type) !== routeModeFilter.value) {
      return false
    }
    if (algoFilter.value && r.router_algorithm !== algoFilter.value) return false
    if (concFilter.value !== null && r.concurrency !== concFilter.value) return false
    if (onlyFailed.value && r.slo_passed !== false) return false
    return true
  })

  const key = localSortBy.value
  const dir = localSortOrder.value === 'asc' ? 1 : -1

  return [...filtered].sort((a, b) => {
    const va = a[key]
    const vb = b[key]
    if (va === null && vb === null) {
      return (
        compareTokenRatios(a.token_ratio, b.token_ratio) ||
        a.concurrency - b.concurrency
      )
    }
    if (va === null) return 1
    if (vb === null) return -1
    if (va !== vb) return (va - vb) * dir
    return compareTokenRatios(a.token_ratio, b.token_ratio) || a.concurrency - b.concurrency
  })
})

watch([ratioFilter, routeModeFilter, algoFilter, concFilter, onlyFailed, () => records.length], () => {
  page.value = 1
})

const pagedRecords = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filteredAndSortedRecords.value.slice(start, start + pageSize.value)
})

const pageRangeText = computed(() => {
  const total = filteredAndSortedRecords.value.length
  if (total === 0) return '共 0 条'
  const start = (page.value - 1) * pageSize.value + 1
  const end = Math.min(page.value * pageSize.value, total)
  return `显示第 ${start}–${end} 条 / 共 ${total} 条`
})

function splitTokenRatio(ratio: string | null): string {
  if (!ratio) return '—'
  return ratio.replace(':', ' / ')
}

function rowFailTooltip(row: PerfRecord): string | undefined {
  if (row.slo_passed !== false) return undefined
  const reasons: string[] = []
  if (row.slo_acg_passed === false && row.slo?.p90_acg_overhead_ms !== null) {
    reasons.push(
      `过ACG P90 (${formatMsExact(row.p90_acg_overhead_ms)}) 超过 SLO 上限 ${row.slo?.p90_acg_overhead_ms}ms`,
    )
  }
  if (row.slo_success_passed === false && row.slo?.success_rate_min !== null) {
    reasons.push(
      `成功率 (${formatPercent(row.success_rate, 2)}) 低于 SLO 要求 ${formatPercent(row.slo?.success_rate_min, 1)}`,
    )
  }
  return reasons.length > 0 ? `未达 SLO：${reasons.join('；')}` : '未达 SLO'
}
</script>

<template>
  <section :class="embedded ? '' : 'bench-panel overflow-hidden'">
    <!-- Header + Built-in Multi-Dimensional Filters -->
    <div
      v-if="!embedded"
      class="space-y-2.5 border-b border-[var(--border-hairline)] px-5 py-3"
    >
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            {{ title }}
          </h2>
          <NTag size="small" :bordered="false" class="font-mono-num">
            {{ filteredAndSortedRecords.length }} / {{ records.length }} 点
          </NTag>
        </div>
        <span class="text-[11.5px] text-[var(--ink-muted)]">
          未达 SLO 档位以浅红底色高亮标识；点击任意行穿透 16 点微秒生命周期
        </span>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <NRadioGroup
          v-if="availableRatios.length > 1"
          v-model:value="ratioFilter"
          size="small"
          name="records-ratio-filter"
        >
          <NRadioButton value="all">全部规格</NRadioButton>
          <NRadioButton v-for="r in availableRatios" :key="r" :value="r" class="font-mono-num">
            {{ r }}
          </NRadioButton>
        </NRadioGroup>

        <NSelect
          v-if="routeModeOptions.length > 1"
          v-model:value="routeModeFilter"
          :options="routeModeOptions"
          size="small"
          clearable
          placeholder="路由模式"
          style="width: 120px"
        />

        <NSelect
          v-if="algoOptions.length > 0"
          v-model:value="algoFilter"
          :options="algoOptions"
          size="small"
          clearable
          placeholder="路由算法"
          style="width: 152px"
        />

        <NSelect
          v-if="concOptions.length > 1"
          v-model:value="concFilter"
          :options="concOptions"
          size="small"
          clearable
          placeholder="并发档位"
          style="width: 112px"
          class="font-mono-num"
        />

        <NCheckbox v-model:checked="onlyFailed">
          <span class="text-xs text-[var(--ink-secondary)]">仅看未达标</span>
        </NCheckbox>

        <NButton v-if="hasFilters" size="small" quaternary @click="resetFilters">
          <template #icon>
            <RotateCcw class="h-3.5 w-3.5" />
          </template>
          重置
        </NButton>
      </div>
    </div>

    <div class="overflow-x-auto">
      <table class="w-full border-collapse text-left text-xs">
        <thead>
          <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
            <th class="whitespace-nowrap px-4 py-2.5">路由模式</th>
            <th class="whitespace-nowrap px-3 py-2.5">路由算法</th>
            <th class="whitespace-nowrap px-3 py-2.5">输入 / 输出</th>
            <th v-if="showRunColumn" class="whitespace-nowrap px-3 py-2.5">轮次 / 版本</th>
            <th
              v-for="col in sortableCols"
              :key="col.key"
              class="cursor-pointer select-none whitespace-nowrap px-3 py-2.5 text-right hover:text-[var(--ink-primary)]"
              @click="toggleLocalSort(col.key)"
            >
              <span class="inline-flex items-center gap-1">
                {{ col.label }}
                <ArrowUp
                  v-if="localSortBy === col.key && localSortOrder === 'asc'"
                  class="h-3 w-3 text-[var(--accent-cobalt)]"
                />
                <ArrowDown
                  v-else-if="localSortBy === col.key && localSortOrder === 'desc'"
                  class="h-3 w-3 text-[var(--accent-cobalt)]"
                />
                <ArrowUpDown v-else class="h-3 w-3 opacity-35" />
              </span>
            </th>
            <th class="whitespace-nowrap px-3 py-2.5 text-right">CPU / 内存 / 带宽</th>
            <th class="whitespace-nowrap px-4 py-2.5 text-right">操作</th>
          </tr>
        </thead>

        <tbody class="divide-y divide-[var(--border-hairline)]">
          <tr v-if="pagedRecords.length === 0">
            <td
              :colspan="showRunColumn ? 11 : 10"
              class="px-4 py-10 text-center text-xs text-[var(--ink-muted)]"
            >
              当前条件下无匹配的压测记录
            </td>
          </tr>

          <tr
            v-for="row in pagedRecords"
            :key="row.id"
            :title="rowFailTooltip(row)"
            class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
            :style="
              row.slo_passed === false
                ? {
                    backgroundColor: 'var(--status-fail-soft)',
                    boxShadow: 'inset 3px 0 0 var(--status-fail)',
                  }
                : undefined
            "
            @click="emit('select', row)"
          >
            <!-- 路由模式 -->
            <td class="whitespace-nowrap px-4 py-2.5">
              <span
                class="inline-flex items-center rounded-[var(--r-sm)] px-2 py-0.5 text-[11px] font-semibold"
                :style="{
                  backgroundColor: getScenarioMetaByType(detectScenarioType(row.access_path, row.router_type)).bg,
                  color: getScenarioMetaByType(detectScenarioType(row.access_path, row.router_type)).color,
                }"
              >
                {{ getScenarioMetaByType(detectScenarioType(row.access_path, row.router_type)).label }}
              </span>
            </td>

            <!-- 路由算法 -->
            <td class="whitespace-nowrap px-3 py-2.5 font-mono-num text-xs font-medium text-[var(--ink-primary)]">
              {{
                detectScenarioType(row.access_path, row.router_type) === 'direct'
                  ? '—'
                  : (row.router_algorithm ?? '默认')
              }}
            </td>

            <!-- 输入 / 输出 -->
            <td class="whitespace-nowrap px-3 py-2.5 font-mono-num text-xs font-semibold text-[var(--ink-primary)]">
              {{ splitTokenRatio(row.token_ratio) }}
            </td>

            <td v-if="showRunColumn" class="whitespace-nowrap px-3 py-2.5">
              <div class="font-mono-num text-[11px] font-semibold text-[var(--ink-primary)]">
                {{ row.run_id }}
              </div>
              <div class="font-mono-num text-[10.5px] text-[var(--ink-muted)]">
                {{ row.version ?? '-' }}
              </div>
            </td>

            <!-- 并发 -->
            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num font-bold text-[var(--ink-primary)]">
              C={{ row.concurrency }}
            </td>

            <!-- TTFT P90 -->
            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
              <div class="font-semibold text-[var(--ink-primary)]">
                {{ formatMsExact(row.p90_ttft) }}
              </div>
              <div class="text-[10.5px] text-[var(--ink-muted)]">
                均值 {{ formatMs(row.mean_ttft) }}
              </div>
            </td>

            <!-- E2E P90 -->
            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[var(--ink-secondary)]">
              <div class="font-medium text-[var(--ink-primary)]">
                {{ formatMs(row.p90_e2el) }}
              </div>
              <div v-if="row.p99_p50_ratio !== null" class="text-[10.5px] text-[var(--ink-muted)]">
                长尾 {{ row.p99_p50_ratio.toFixed(2) }}x
              </div>
            </td>

            <!-- 过ACG P90 (过 / 回) -->
            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
              <template v-if="row.p90_acg_overhead_ms !== null">
                <div
                  class="font-semibold"
                  :style="{
                    color:
                      row.slo_acg_passed === false
                        ? 'var(--status-fail)'
                        : 'var(--ink-primary)',
                  }"
                >
                  {{ formatMsExact(row.p90_acg_overhead_ms) }}
                </div>
                <div class="text-[10.5px] text-[var(--ink-muted)]">
                  {{ formatUs(row.acg_lifecycle_us?.req_to_mock?.p90) }} /
                  {{ formatUs(row.acg_lifecycle_us?.resp_to_perf?.p90) }}
                </div>
              </template>
              <span v-else class="text-[11px] text-[var(--ink-muted)]">直连</span>
            </td>

            <!-- 成功率 -->
            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
              <div
                class="font-semibold"
                :style="{
                  color:
                    row.slo_success_passed === false
                      ? 'var(--status-fail)'
                      : 'var(--status-pass)',
                }"
              >
                {{ formatPercent(row.success_rate, 2) }}
              </div>
              <div class="text-[10.5px] text-[var(--ink-muted)]">
                {{ row.counts.succeeded.toLocaleString() }}/{{ row.counts.total.toLocaleString() }}
              </div>
            </td>

            <!-- CPU / 内存 / 带宽 -->
            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[11px] text-[var(--ink-secondary)]">
              <div>
                {{ row.resource_metrics.cpu_avg_pct !== null ? `${row.resource_metrics.cpu_avg_pct.toFixed(0)}%` : '—' }}
                / {{ formatMemGb(row.resource_metrics.mem_peak_mb) }}
              </div>
              <div class="text-[10.5px] text-[var(--ink-muted)]">
                {{ formatBandwidthGbps(row.resource_metrics.net_in_mbps) }}
                <span v-if="row.error_count > 0" style="color: var(--status-fail)">
                  · {{ row.error_count }} 错
                </span>
              </div>
            </td>

            <!-- 操作 -->
            <td class="whitespace-nowrap px-4 py-2.5 text-right" @click.stop>
              <div class="inline-flex items-center gap-1.5">
                <a
                  :href="`/runs/${encodeURIComponent(row.run_id)}/benchmarks/${encodeURIComponent(row.benchmark_id)}`"
                  target="_blank"
                  rel="noopener"
                  title="新标签页打开该并发档位详情"
                  class="inline-flex h-[22px] w-[22px] items-center justify-center rounded-[var(--r-sm)] border border-[var(--border-hairline)] text-[var(--ink-muted)] transition-colors hover:border-[var(--accent-cobalt)] hover:text-[var(--accent-cobalt)]"
                >
                  <ExternalLink class="h-3 w-3" />
                </a>
                <NButton
                  size="tiny"
                  secondary
                  title="以该曲线为基准发起对比"
                  @click="emit('compareSeries', row.series_key)"
                >
                  <template #icon>
                    <GitCompareArrows class="h-3 w-3" />
                  </template>
                  对比
                </NButton>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Pagination Footer -->
    <div
      v-if="filteredAndSortedRecords.length > PAGE_SIZES[0]"
      class="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-5 py-2.5 text-xs"
    >
      <span class="font-mono-num text-[var(--ink-secondary)]">{{ pageRangeText }}</span>
      <NPagination
        v-model:page="page"
        v-model:page-size="pageSize"
        :item-count="filteredAndSortedRecords.length"
        :page-sizes="PAGE_SIZES"
        size="small"
        show-size-picker
      />
    </div>
  </section>
</template>
