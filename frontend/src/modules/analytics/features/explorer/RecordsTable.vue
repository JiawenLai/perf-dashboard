<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import {
  NPagination,
  NRadioGroup,
  NRadioButton,
  NButton,
  NSelect,
  NEmpty,
  NAlert,
  NCheckbox,
  NTag,
  NTooltip,
  NPopover,
} from 'naive-ui'
import { ArrowDown, ArrowUp, ArrowUpDown, CircleAlert } from 'lucide-vue-next'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { acgTtftLossMs, pathKey, pathLabel, benchmarkRoute } from '@/modules/analytics/utils/runReport'
import { formatLatency, formatPercent } from '@/shared/utils/format'
import { compareTokenRatios, parseTokenRatio } from '@/modules/analytics/utils/scenario'
import { useRunFocus } from './useRunFocus'

const { records, runId } = defineProps<{ records: PerfRecord[]; runId: string }>()
const { ids, ready, pending, syncError, refresh, toggle } = useRunFocus(runId)
const focusedOnly = shallowRef(false)
defineEmits<{ select: [record: PerfRecord]; compareSeries: [series: string] }>()
const path = shallowRef<string | null>(null)
const spec = shallowRef<string | null>(null)
const metricHelp = [
  {
    label: 'QPS',
    columnClass: 'performance-start',
    description: '统计窗口内每秒成功完成的请求数，单位为请求/秒。',
  },
  {
    label: 'TTFT P90',
    columnClass: 'latency-column',
    description: '从发出请求到收到首个 Token 的耗时。P90 表示 90% 的统计样本在该时长内收到首个 Token。',
  },
  {
    label: 'TTFT 损耗',
    columnClass: 'latency-column',
    description: '单请求损耗 = (I1 − O0) + (O3 − I2)。本指标展示请求和首响两段耗时的 P90 之和，按数值显示为 µs、ms 或 s。直连或任一段数据缺失时显示「—」。',
  },
]
const activeMetricHelp = shallowRef('')

function showMetricHelp(label: string, show: boolean) {
  if (show) activeMetricHelp.value = label
  else if (activeMetricHelp.value === label) activeMetricHelp.value = ''
}
const sortColumns = [
  { key: 'spec', label: '输入 / 输出', shortLabel: '规格' },
  { key: 'concurrency', label: '并发', shortLabel: '并发' },
] as const
type SortKey = (typeof sortColumns)[number]['key']
type SortDirection = 'ascending' | 'descending'
const sort = shallowRef<{ key: SortKey; direction: SortDirection }>({
  key: 'concurrency',
  direction: 'ascending',
})
const failedOnly = shallowRef(false)
const page = shallowRef(1)
const pageSizes = [20, 50, 100]
const pageSize = shallowRef(pageSizes[0])
const pathOptions = computed(() =>
  [...new Map(records.map((r) => [pathKey(r), pathLabel(r)]))]
    .map(([value, label]) => ({ value, label }))
    .sort((a, b) => a.label.localeCompare(b.label, 'zh-CN')),
)
const specOptions = computed(() =>
  [...new Set(records.map((r) => r.token_ratio ?? ''))]
    .sort(compareTokenRatios)
    .map((value) => ({ value, label: value || '未标明' })),
)
function sortIcon(key: SortKey) {
  if (sort.value.key !== key) return ArrowUpDown
  return sort.value.direction === 'ascending' ? ArrowUp : ArrowDown
}

function nextDirection(key: SortKey): SortDirection {
  return sort.value.key === key && sort.value.direction === 'ascending' ? 'descending' : 'ascending'
}

function sortAction(key: SortKey, label: string) {
  return '按' + label + (nextDirection(key) === 'ascending' ? '升序' : '降序') + '排列'
}

function changeSort(key: SortKey) {
  sort.value = { key, direction: nextDirection(key) }
  page.value = 1
}

function compareTokenCounts(left: number | null, right: number | null, direction: number) {
  if (left == null || right == null) return Number(left == null) - Number(right == null)
  return (left - right) * direction
}

const sorted = computed(() => {
  const { key, direction: sortDirection } = sort.value
  const direction = sortDirection === 'descending' ? -1 : 1
  const rows = records.map((record) => {
    const tokens = parseTokenRatio(record.token_ratio)
    return {
      record,
      input: record.input_tokens ?? tokens.input,
      output: record.output_tokens ?? tokens.output,
    }
  })
  return rows
    .sort((a, b) => {
      const bySpec =
        key === 'spec'
          ? compareTokenCounts(a.input, b.input, direction) ||
            compareTokenCounts(a.output, b.output, direction)
          : 0
      return (
        bySpec ||
        (a.record.concurrency - b.record.concurrency) * (key === 'concurrency' ? direction : 1) ||
        compareTokenRatios(a.record.token_ratio, b.record.token_ratio) ||
        pathLabel(a.record).localeCompare(pathLabel(b.record), 'zh-CN')
      )
    })
    .map(({ record }) => record)
})
const matching = computed(() =>
  sorted.value.filter(
    (r) =>
      (!focusedOnly.value || ids.value.has(r.benchmark_id)) &&
      (path.value === null || pathKey(r) === path.value) &&
      (spec.value === null || (r.token_ratio ?? '') === spec.value),
  ),
)
const failed = computed(() => matching.value.filter((r) => r.slo_passed === false))
const filtered = computed(() => (failedOnly.value ? failed.value : matching.value))
const visible = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filtered.value.slice(start, start + pageSize.value)
})
watch([path, spec, failedOnly, focusedOnly, pageSize], () => (page.value = 1))
watch(filtered, (rows) => {
  page.value = Math.min(page.value, Math.max(1, Math.ceil(rows.length / pageSize.value)))
})
function showRecords(route: string | null = null, ratio: string | null = null) {
  path.value = route
  spec.value = ratio
  focusedOnly.value = false
  failedOnly.value = false
  page.value = 1
}
defineExpose({ showRecords })
function status(r: PerfRecord) {
  if (r.slo_passed == null) return '未评估'
  if (r.slo_passed) return '达标'
  if (r.slo_success_passed === false && r.slo_acg_passed === false) return '两项未达标'
  return r.slo_success_passed === false ? '成功率不足' : '网关耗时超标'
}
</script>
<template>
  <section class="bench-panel records" aria-labelledby="record-title">
    <header>
      <div class="records-heading">
        <h2 id="record-title">数据详情</h2>
        <NPopover trigger="click" placement="bottom-start" :width="240">
          <template #trigger>
            <NButton
              text
              size="tiny"
              class="mobile-metric-help"
              aria-label="指标说明"
            >
              <template #icon><CircleAlert :size="15" aria-hidden="true" /></template>
            </NButton>
          </template>
          <dl class="metric-help-list">
            <template v-for="metric in metricHelp" :key="metric.label">
              <dt>{{ metric.label }}</dt>
              <dd>{{ metric.description }}</dd>
            </template>
          </dl>
        </NPopover>
      </div>
      <div class="mobile-sort" role="group" aria-label="表格排序">
        <NButton
          v-for="column in sortColumns"
          :key="column.key"
          size="small"
          secondary
          :type="sort.key === column.key ? 'primary' : 'default'"
          :aria-label="sortAction(column.key, column.label)"
          @click="changeSort(column.key)"
        >
          <template #icon><component :is="sortIcon(column.key)" :size="14" /></template>
          {{ column.shortLabel
          }}{{ sort.key === column.key ? (sort.direction === 'ascending' ? '升序' : '降序') : '排序' }}
        </NButton>
      </div>
      <div class="filters">
        <div class="scenario-filters">
          <NSelect
            v-model:value="path"
            :options="pathOptions"
            clearable
            size="small"
            aria-label="访问路径"
            placeholder="访问路径"
            style="width: 162px"
          />
          <NSelect
            v-model:value="spec"
            :options="specOptions"
            clearable
            size="small"
            aria-label="输入 / 输出"
            placeholder="输入 / 输出"
            style="width: 134px"
          />
        </div>
        <div class="result-filters">
          <NCheckbox v-model:checked="focusedOnly" :disabled="!ready" class="only-focus">
            仅看关注
          </NCheckbox>
          <NRadioGroup v-model:value="failedOnly" size="small" aria-label="达标状态">
            <NRadioButton :value="false">全部 {{ matching.length }}</NRadioButton>
            <NRadioButton :value="true">未达标 {{ failed.length }}</NRadioButton>
          </NRadioGroup>
        </div>
      </div>
    </header>
    <NAlert v-if="syncError" type="warning" :bordered="false">
      团队关注标记同步失败
      <NButton text type="primary" @click="refresh">重试</NButton>
    </NAlert>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col" class="path-column">访问路径</th>
            <th
              v-for="column in sortColumns"
              :key="column.key"
              scope="col"
              :aria-sort="sort.key === column.key ? sort.direction : undefined"
            >
              <NButton
                text
                size="small"
                class="sort-button"
                :type="sort.key === column.key ? 'primary' : 'default'"
                :aria-label="sortAction(column.key, column.label)"
                @click="changeSort(column.key)"
              >
                <span class="column-heading">
                  <span class="column-label">{{ column.label }}</span>
                  <component :is="sortIcon(column.key)" :size="13" aria-hidden="true" />
                </span>
              </NButton>
            </th>
            <th
              v-for="(metric, index) in metricHelp"
              :key="metric.label"
              scope="col"
              :class="metric.columnClass"
            >
              <span class="column-heading">
                <span class="column-label">{{ metric.label }}</span>
                <NTooltip
                  :show="activeMetricHelp === metric.label"
                  :width="260"
                  @update:show="showMetricHelp(metric.label, $event)"
                >
                  <template #trigger>
                    <NButton
                      text
                      size="tiny"
                      class="metric-help-button"
                      :aria-label="metric.label + ' 说明'"
                      :aria-describedby="activeMetricHelp === metric.label ? 'record-metric-help-' + index : undefined"
                      @focus="showMetricHelp(metric.label, true)"
                      @blur="showMetricHelp(metric.label, false)"
                      @keydown.esc="showMetricHelp(metric.label, false)"
                    >
                      <template #icon><CircleAlert :size="13" aria-hidden="true" /></template>
                    </NButton>
                  </template>
                  <span :id="'record-metric-help-' + index">{{ metric.description }}</span>
                </NTooltip>
              </span>
            </th>
            <th scope="col" class="latency-column">E2E P90</th>
            <th scope="col">成功率</th>
            <th scope="col" class="result-column">结果</th>
            <th scope="col">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in visible" :key="r.benchmark_id" @click="$emit('select', r)">
            <td class="path-column">
              <div class="path-cell">
                <RouterLink :to="benchmarkRoute(r)" @click.stop>{{ pathLabel(r) }}</RouterLink>
                <NTag v-if="ids.has(r.benchmark_id)" size="tiny" type="warning" :bordered="false">
                  重点关注
                </NTag>
              </div>
            </td>
            <td class="font-mono-num metric-value">{{ r.token_ratio ?? '—' }}</td>
            <td data-label="并发" class="font-mono-num metric-value">{{ r.concurrency }}</td>
            <td data-label="QPS" class="performance-start font-mono-num metric-value">
              {{ r.rps?.toFixed(2) ?? '—' }}
            </td>
            <td data-label="TTFT P90" class="font-mono-num metric-value">
              {{ formatLatency(r.p90_ttft) }}
            </td>
            <td data-label="TTFT 损耗" class="font-mono-num metric-value">
              {{ formatLatency(acgTtftLossMs(r)) }}
            </td>
            <td data-label="E2E P90" class="font-mono-num metric-value">
              {{ formatLatency(r.p90_e2el) }}
            </td>
            <td
              data-label="成功率"
              class="success-column font-mono-num metric-value"
              :class="{ breach: r.slo_success_passed === false }"
            >
              {{ formatPercent(r.success_rate, 2) }}
            </td>
            <td class="result-column">
              <span class="result" :class="{ breach: r.slo_passed === false, pass: r.slo_passed }">
                {{ status(r) }}
              </span>
            </td>
            <td class="action-cell">
              <div class="actions">
                <NButton
                  class="mark-button"
                  size="tiny"
                  quaternary
                  :type="ids.has(r.benchmark_id) ? 'default' : 'primary'"
                  :aria-label="ids.has(r.benchmark_id) ? '取消重点关注' : '标记重点关注'"
                  :loading="pending === r.benchmark_id"
                  :disabled="!ready || syncError || pending !== null"
                  @click.stop="toggle(r.benchmark_id)"
                >
                  {{ ids.has(r.benchmark_id) ? '取消标记' : '标记' }}
                </NButton>
                <NButton
                  class="compare-button"
                  size="tiny"
                  quaternary
                  type="primary"
                  aria-label="对比该场景"
                  @click.stop="$emit('compareSeries', r.series_key)"
                >
                  对比
                </NButton>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <NEmpty v-if="!filtered.length" description="没有符合条件的数据" class="py-10">
      <template #extra><NButton text type="primary" @click="showRecords()">清空筛选</NButton></template>
    </NEmpty>
    <footer>
      <span>共 {{ filtered.length }} 条</span>
      <NPagination
        v-model:page="page"
        v-model:page-size="pageSize"
        size="small"
        :page-sizes="pageSizes"
        show-size-picker
        :item-count="filtered.length"
        :page-slot="5"
      />
    </footer>
  </section>
</template>
<style scoped>
.records {
  --table-inset: clamp(14px, 1.9cqi, 24px);
  --cell-padding: clamp(6px, calc(2.5cqi - 14px), 16px);
  overflow: hidden;
}
header,
footer,
.actions,
.filters,
.scenario-filters,
.result-filters,
.result {
  display: flex;
  align-items: center;
  gap: 8px;
}
.filters {
  flex-wrap: wrap;
  gap: 10px 20px;
}
.scenario-filters,
.result-filters {
  gap: 10px;
}
.filters :deep(.n-base-selection-placeholder) {
  color: var(--ink-secondary);
}
.only-focus {
  font-size: 13px;
  white-space: nowrap;
}
.path-cell {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 3px 7px;
  padding-block: 6px;
}
.path-cell .n-tag {
  flex: none;
}
.path-cell a {
  white-space: normal;
}

header,
footer {
  padding: 14px var(--table-inset);
  justify-content: space-between;
  font-size: 12px;
  color: var(--ink-secondary);
  flex-wrap: wrap;
  gap: 12px;
}
h2 {
  font-weight: 650;
  font-size: 15px;
  color: var(--ink-primary);
}
.sort-button {
  font-size: inherit;
  font-weight: inherit;
  min-height: 32px;
}
.records-heading {
  display: flex;
  align-items: center;
  gap: 4px;
}
.mobile-sort,
.mobile-metric-help {
  display: none;
}
.scroll {
  overflow: auto;
}
table {
  border-collapse: collapse;
  width: 100%;
  font-size: 12px;
  white-space: nowrap;
}
tr {
  border-top: 1px solid var(--border-hairline);
}
tbody tr {
  cursor: pointer;
}
tbody tr:hover {
  background: var(--bg-subtle);
}
th,
td {
  text-align: center;
  padding: 0 var(--cell-padding);
}
th {
  background: var(--bg-subtle);
  height: 44px;
  color: var(--ink-secondary);
  font-weight: 500;
}
.path-column {
  padding-inline-start: var(--table-inset);
  text-align: left;
}
th.path-column {
  width: 17%;
}
.latency-column {
  width: 11%;
}
.performance-start,
.result-column {
  border-inline-start: 1px solid var(--border-hairline);
}
td {
  height: 50px;
  font-size: 13px;
}
.metric-value {
  font-size: 12px;
}
.column-heading {
  display: inline-grid;
  grid-template-columns: 13px auto 13px;
  align-items: center;
  gap: 3px;
}
.column-heading::before {
  content: '';
}
.metric-help-button {
  width: 13px;
  cursor: default;
  color: var(--ink-secondary);
}
.metric-help-list dt {
  font-weight: 650;
}
.metric-help-list dd + dt {
  margin-top: 8px;
}
.metric-help-list dd {
  color: var(--ink-secondary);
}
a:hover,
tr:hover a {
  color: var(--accent-cobalt);
}
.actions {
  color: var(--ink-muted);
  justify-content: center;
  gap: 6px;
}
.mark-button {
  min-width: 56px;
}
.mark-button,
.compare-button {
  min-height: 28px;
}
.breach {
  color: var(--accent-amber);
  font-weight: 550;
}
.pass {
  color: var(--status-pass);
}
.result {
  justify-content: center;
  font-size: 12px;
  gap: 6px;
}
.result:before {
  content: '';
  flex: none;
  border-radius: 50%;
  width: 6px;
  height: 6px;
  background: currentColor;
}
footer {
  border-top: 1px solid var(--border-hairline);
}
@container report (810px < width <= 920px) {
  .records {
    --cell-padding: 5px;
  }
  .column-heading {
    gap: 2px;
  }
  th.path-column,
  .latency-column {
    width: auto;
  }
  .actions {
    gap: 2px;
  }
}
@container report (max-width:810px) {
  .records {
    --table-inset: 14px;
  }
  table,
  tbody {
    display: block;
  }
  thead {
    display: none;
  }
  .mobile-sort {
    display: inline-flex;
    gap: 4px;
  }
  .mobile-metric-help {
    display: inline-flex;
    width: 20px;
    height: 28px;
    color: var(--ink-secondary);
  }
  .mobile-sort .n-button {
    padding-inline: 7px;
  }
  .filters {
    width: 100%;
  }
  tbody tr {
    display: grid;
    grid-template-columns: repeat(12, minmax(0, 1fr));
    gap: 12px 6px;
    padding: 14px var(--table-inset) 8px;
    align-items: center;
  }
  tbody tr td:nth-child(n) {
    display: block;
    padding: 0;
    height: auto;
    white-space: normal;
    overflow-wrap: anywhere;
    font-size: 12px;
  }
  td:first-child {
    grid-column: 1 / 7;
    grid-row: 1;
    font-weight: 600;
  }
  tbody tr td:nth-child(2) {
    grid-column: 7 / 10;
    grid-row: 1;
    justify-self: center;
  }
  .result-column {
    grid-column: 10 / -1;
    grid-row: 1;
  }
  .performance-start,
  .result-column {
    border-inline-start: 0;
  }
  tbody tr td.action-cell {
    grid-column: 1 / -1;
    border-top: 1px solid var(--border-hairline);
    padding-top: 6px;
  }
  .actions {
    justify-content: flex-end;
  }
  tbody tr td[data-label] {
    grid-column: span 4;
  }
  tbody tr td.success-column {
    grid-column: 9 / -1;
    grid-row: 2;
  }
  td[data-label]::before {
    content: attr(data-label);
    display: block;
    color: var(--ink-muted);
    font: 11px/1.4 var(--font-body);
    margin-bottom: 3px;
  }
  .path-cell {
    gap: 3px;
    padding: 0;
  }
}
@container report (max-width:620px) {
  .scenario-filters,
  .result-filters {
    width: 100%;
  }
  .scenario-filters .n-select {
    flex: 1;
    min-width: 0;
  }
  .result-filters {
    justify-content: space-between;
    flex-wrap: wrap;
  }
}
@container report (max-width:330px) {
  .records {
    --table-inset: 12px;
  }
  .records > header {
    column-gap: 6px;
  }
  .mobile-sort .n-button {
    padding-inline: 5px;
  }
  tbody tr td[data-label],
  .result {
    font-size: 11px;
  }
}
</style>
