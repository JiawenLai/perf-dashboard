<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NCheckbox,
  NInput,
  NPagination,
  NSelect,
  NTag,
  NTooltip,
  NPopover,
  NDropdown,
  NDatePicker,
  NEmpty,
  NSpin,
  useMessage,
  type InputInst,
  type SelectOption,
} from 'naive-ui'
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  BookmarkCheck,
  GitCompareArrows,
  Search,
  SlidersHorizontal,
  Ellipsis,
  ArrowUpRight,
} from 'lucide-vue-next'
import { fetchRuns, type RunsSortField } from '@/modules/analytics/api/analyticsApi'
import BaselineMarkModal from '@/modules/analytics/components/BaselineMarkModal.vue'
import type { RunSummary, SetRunBaselineResponse } from '@/modules/analytics/types/analytics'
import { formatDateTime, formatDuration } from '@/shared/utils/format'
import {
  createEmptyTimeRange,
  findTimePreset,
  isTimeRangeActive,
  resolvePresetRange,
  formatTimeRangeLabel,
  type TimeRangeValue,
} from '@/shared/utils/timeRange'
import { formatDeployModeCn } from '@/modules/analytics/utils/scenario'
import { formatRate, modeName, passRate, reportRoute } from './runPresentation'
import RunInfoDrawer from './RunInfoDrawer.vue'

type SortField = RunsSortField | 'slo_rate'
const columns: [SortField, string][] = [
  ['started_at', '开始时间'],
  ['duration_s', '持续时间'],
  ['slo_rate', 'SLO 达标率'],
]
const topologies = ['single', 'cluster'].map((value) => ({ value, label: formatDeployModeCn(value) }))
const baseOptions = [
  { label: '官方基线', value: 'baseline' },
  { label: '候选轮次', value: 'unmarked' },
]
const shapes: Record<string, string> = {
  step_steady: 'M2 23H8V18H14V12H20V6H34',
  soak: 'M2 23L6 9H30L34 23',
  mixed_workload: 'M2 23L7 7L12 19L17 13L22 21L27 5L34 16',
  open_loop_rps: 'M2 23L7 17L11 19L16 7L20 13L25 9L29 13L34 5',
  spike: 'M2 23H9L12 5L16 23H22L25 5L29 23H34',
}
const route = useRoute()
const router = useRouter()
const message = useMessage()

type BaselineFilter = 'all' | 'baseline' | 'unmarked'
type TopoFilter = 'all' | 'single' | 'cluster'
type SortOrder = 'asc' | 'desc'

const VALID_SORT_FIELDS = new Set<SortField>([
  'started_at',
  'build_time',
  'version',
  'duration_s',
  'slo_rate',
])
const PAGE_SIZE_OPTIONS = [10, 20, 50]

function parseQueryStr(val: unknown): string {
  return typeof val === 'string' ? val : ''
}

function parseInitialPage(): number {
  const n = Number(parseQueryStr(route.query.page))
  return Number.isInteger(n) && n >= 1 ? n : 1
}

function parseInitialPageSize(): number {
  const n = Number(parseQueryStr(route.query.page_size))
  return PAGE_SIZE_OPTIONS.includes(n) ? n : 10
}

function parseInitialBaseline(): BaselineFilter {
  const v = parseQueryStr(route.query.baseline)
  if (v === 'baseline' || v === 'true') return 'baseline'
  if (v === 'unmarked' || v === 'false') return 'unmarked'
  return 'all'
}

function parseInitialTopo(): TopoFilter {
  const v = parseQueryStr(route.query.deploy_mode)
  return v === 'single' || v === 'cluster' ? v : 'all'
}

function parseInitialSortBy(): SortField {
  const v = parseQueryStr(route.query.sort_by) as SortField
  return VALID_SORT_FIELDS.has(v) ? v : 'started_at'
}

function parseInitialSortOrder(): SortOrder {
  return parseQueryStr(route.query.sort_order) === 'asc' ? 'asc' : 'desc'
}

function parseInitialTimeRange(): TimeRangeValue {
  const preset = parseQueryStr(route.query.time)
  if (preset && findTimePreset(preset)) {
    return resolvePresetRange(preset)
  }
  const from = parseQueryStr(route.query.from) || null
  const to = parseQueryStr(route.query.to) || null
  if (from || to) {
    return { preset: null, from, to }
  }
  return createEmptyTimeRange()
}

// 当前版本的筛选、排序与分页状态
const baselineFilter = shallowRef<BaselineFilter>(parseInitialBaseline())
const topoFilter = shallowRef<TopoFilter>(parseInitialTopo())
const testModeFilter = shallowRef<string | null>(parseQueryStr(route.query.test_mode) || null)
const timeRange = shallowRef<TimeRangeValue>(parseInitialTimeRange())
const keywordInput = shallowRef<string>(parseQueryStr(route.query.q))
const debouncedKeyword = shallowRef<string>(keywordInput.value.trim())

const sortBy = shallowRef<SortField>(parseInitialSortBy())
const sortOrder = shallowRef<SortOrder>(parseInitialSortOrder())
const page = shallowRef<number>(parseInitialPage())
const pageSize = shallowRef<number>(parseInitialPageSize())

// Server response state
const runs = shallowRef<RunSummary[]>([])
const allBaselineRuns = shallowRef<RunSummary[]>([])
const total = shallowRef<number>(0)
const availableTestModes = shallowRef<string[]>([])
const queryInput = shallowRef<InputInst>()
const comparing = shallowRef(false)
const filterOpen = shallowRef(false)
const compactCalendar = window.matchMedia('(max-width: 650px)')
const singleCalendar = shallowRef(compactCalendar.matches)
function syncCalendarLayout() {
  singleCalendar.value = compactCalendar.matches
}
const inspectId = shallowRef(parseQueryStr(route.query.run))
const metric = shallowRef<'qps' | 'ttft'>(route.query.metric === 'ttft' ? 'ttft' : 'qps')
const inspect = computed(() => runs.value.find((r) => r.run_id === inspectId.value) ?? null)

// SLO 由工况实时计算。仅按达标率排序时对全部匹配摘要排序后分页。
const byRate = computed(() => sortBy.value === 'slo_rate')
const visibleRuns = computed(() => {
  if (!byRate.value) return runs.value
  const offset = (page.value - 1) * pageSize.value
  return runs.value.slice(offset, offset + pageSize.value)
})
const loading = shallowRef(false)
const error = shallowRef<string | null>(null)

// Cross-page compare selection & UI feedback
const selectedRunIds = shallowRef<string[]>([])
const editingBaselineRun = shallowRef<RunSummary | null>(null)

let debounceTimer: number | null = null
let activeAbort: AbortController | null = null

watch(keywordInput, (val) => {
  if (debounceTimer !== null) window.clearTimeout(debounceTimer)
  debounceTimer = window.setTimeout(() => {
    const trimmed = val.trim()
    if (debouncedKeyword.value !== trimmed) {
      debouncedKeyword.value = trimmed
      page.value = 1
    }
  }, 240)
})

const testModeOptions = computed<SelectOption[]>(() =>
  availableTestModes.value.map((m) => ({ label: modeName(m), value: m })),
)

const hasActiveFilters = computed(
  () =>
    baselineFilter.value !== 'all' ||
    topoFilter.value !== 'all' ||
    testModeFilter.value !== null ||
    isTimeRangeActive(timeRange.value) ||
    debouncedKeyword.value !== '',
)

function syncUrlQuery() {
  const query: Record<string, string> = { version: String(route.query.version) }
  if (baselineFilter.value !== 'all') query.baseline = baselineFilter.value
  if (topoFilter.value !== 'all') query.deploy_mode = topoFilter.value
  if (testModeFilter.value) query.test_mode = testModeFilter.value
  if (timeRange.value.preset) {
    query.time = timeRange.value.preset
  } else {
    if (timeRange.value.from) query.from = timeRange.value.from
    if (timeRange.value.to) query.to = timeRange.value.to
  }
  if (debouncedKeyword.value) query.q = debouncedKeyword.value
  if (sortBy.value !== 'started_at') query.sort_by = sortBy.value
  if (sortOrder.value !== 'desc') query.sort_order = sortOrder.value
  if (page.value > 1) query.page = String(page.value)
  if (pageSize.value !== 10) query.page_size = String(pageSize.value)
  if (inspectId.value) {
    query.run = inspectId.value
    if (metric.value === 'ttft') query.metric = 'ttft'
  }
  router.replace({ query }).catch(() => {})
}

async function loadBaselineRuns() {
  try {
    const res = await fetchRuns({ baselineOnly: true, includeStats: false })
    allBaselineRuns.value = res.runs
  } catch {
    // non-fatal; modal falls back to current page runs
  }
}

async function loadRuns() {
  if (activeAbort) activeAbort.abort()
  const controller = new AbortController()
  activeAbort = controller

  loading.value = true
  error.value = null

  try {
    const res = await fetchRuns(
      {
        baseline:
          baselineFilter.value === 'baseline'
            ? true
            : baselineFilter.value === 'unmarked'
              ? false
              : null,
        deployMode: topoFilter.value === 'all' ? null : topoFilter.value,
        testMode: testModeFilter.value,
        q: debouncedKeyword.value || null,
        startedFrom: timeRange.value.from,
        startedTo: timeRange.value.to,
        sortBy: sortBy.value === 'slo_rate' ? 'started_at' : sortBy.value,
        sortOrder: sortOrder.value,
        page: byRate.value ? undefined : page.value,
        pageSize: pageSize.value,
        includeStats: true,
      },
      controller.signal,
    )
    if (controller.signal.aborted) return

    if (byRate.value) {
      const direction = sortOrder.value === 'asc' ? 1 : -1
      res.runs.sort((a, b) => {
        const left = passRate(a),
          right = passRate(b)
        if (left == null || right == null) return Number(left == null) - Number(right == null)
        return (left - right) * direction
      })
    }
    runs.value = res.runs
    total.value = res.total

    availableTestModes.value = res.available_test_modes

    const lastPage = Math.max(1, Math.ceil(total.value / pageSize.value))
    if (page.value > lastPage) page.value = lastPage
    if (inspectId.value && !inspect.value) {
      message.warning('当前列表中未找到该轮次')
      inspectId.value = ''
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') return
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    if (activeAbort === controller) {
      loading.value = false
    }
  }
}

const queryFilters = [
  baselineFilter,
  topoFilter,
  testModeFilter,
  timeRange,
  debouncedKeyword,
  sortBy,
  sortOrder,
]
watch(
  [...queryFilters, () => (byRate.value ? 1 : page.value), () => (byRate.value ? 0 : pageSize.value)],
  () => {
    loadRuns()
  },
)

watch([...queryFilters, inspectId, metric, page, pageSize], syncUrlQuery)

function onShortcut(e: KeyboardEvent) {
  if (e.ctrlKey || e.metaKey || e.altKey || inspect.value || editingBaselineRun.value) return
  if (
    e.key === '/' &&
    !(e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement)
  ) {
    e.preventDefault()
    queryInput.value?.focus()
  }
  if (e.key === 'Escape') {
    if (filterOpen.value) filterOpen.value = false
    else if (comparing.value) toggleCompare()
  }
}

onMounted(() => {
  window.addEventListener('keydown', onShortcut)
  compactCalendar.addEventListener('change', syncCalendarLayout)
  loadRuns()
  loadBaselineRuns()
})

onBeforeUnmount(() => {
  if (activeAbort) activeAbort.abort()
  if (debounceTimer !== null) window.clearTimeout(debounceTimer)
  window.removeEventListener('keydown', onShortcut)
  compactCalendar.removeEventListener('change', syncCalendarLayout)
})

function setBaselineFilter(val: BaselineFilter | null) {
  baselineFilter.value = val ?? 'all'
  page.value = 1
}

function setTopoFilter(val: TopoFilter | null) {
  topoFilter.value = val ?? 'all'
  page.value = 1
}

function onTestModeChange(val: string | null) {
  testModeFilter.value = val
  page.value = 1
}

function setDates(dates: [string, string] | null) {
  timeRange.value = dates
    ? { preset: null, from: dates[0] + 'T00:00:00', to: dates[1] + 'T23:59:59.999' }
    : createEmptyTimeRange()
  page.value = 1
}

function setDay(index: number, day: string | null) {
  if (!day) return setDates(null)
  const [from, to] = dates.value ?? [day, day]
  if (index === 0) setDates([day, day > to ? day : to])
  else setDates([day < from ? day : from, day])
}

function onPageUpdate(nextPage: number) {
  page.value = nextPage
}

function onPageSizeUpdate(nextSize: number) {
  pageSize.value = nextSize
  page.value = 1
}

function clearExtra() {
  setBaselineFilter(null)
  onTestModeChange(null)
  setDates(null)
}

function resetFilters() {
  clearExtra()
  topoFilter.value = 'all'
  keywordInput.value = ''
  debouncedKeyword.value = ''
  page.value = 1
}

function toggleSort(field: SortField) {
  if (sortBy.value === field) {
    sortOrder.value = sortOrder.value === 'desc' ? 'asc' : 'desc'
  } else {
    sortBy.value = field
    sortOrder.value = 'desc'
  }
  page.value = 1
}

const pageRangeText = computed(() => {
  if (total.value === 0) return '共 0 轮'
  const start = (page.value - 1) * pageSize.value + 1
  const end = Math.min(page.value * pageSize.value, total.value)
  return `显示第 ${start}–${end} 轮 / 共 ${total.value} 轮`
})

const dates = computed<[string, string] | null>(() => {
  const { from, to } = timeRange.value
  return from && to ? [formatDateTime(from).slice(0, 10), formatDateTime(to).slice(0, 10)] : null
})
const tags = computed(() => {
  const items = []
  if (testModeFilter.value)
    items.push({ text: modeName(testModeFilter.value), clear: () => onTestModeChange(null) })
  const base = baseOptions.find((o) => o.value === baselineFilter.value)
  if (base) items.push({ text: base.label, clear: () => setBaselineFilter(null) })
  if (isTimeRangeActive(timeRange.value))
    items.push({ text: formatTimeRangeLabel(timeRange.value), clear: () => setDates(null) })
  return items
})

function closeFilters(event: MouseEvent) {
  if (
    event.target instanceof Element &&
    event.target.closest('.n-date-panel,.v-binder-follower-container,.filters')
  )
    return
  filterOpen.value = false
}

function toggleCompare() {
  comparing.value = !comparing.value
  selectedRunIds.value = []
}
function selectRun(r: RunSummary) {
  if (comparing.value) toggleCompareSelection(r.run_id)
  else {
    metric.value = 'qps'
    inspectId.value = r.run_id
  }
}

function toggleCompareSelection(runId: string) {
  if (selectedRunIds.value.includes(runId)) {
    selectedRunIds.value = selectedRunIds.value.filter((id) => id !== runId)
  } else if (selectedRunIds.value.length < 2) {
    selectedRunIds.value = [...selectedRunIds.value, runId]
  } else message.info('最多选择两轮，请先取消一轮')
}

function goCompareSelected() {
  if (selectedRunIds.value.length < 2) return
  router.push({
    name: 'compare',
    query: { version: route.query.version, a: selectedRunIds.value[0], b: selectedRunIds.value[1] },
  })
}

async function act(key: string | number, r: RunSummary) {
  if (key === 'baseline') {
    editingBaselineRun.value = r
    return
  }
  try {
    await navigator.clipboard.writeText(r.run_id)
    message.success('轮次 ID 已复制')
  } catch {
    message.warning('复制失败，请在基础信息中手动复制轮次 ID')
  }
}

const modalConflictPool = computed<RunSummary[]>(() => {
  const byId = new Map<string, RunSummary>()
  for (const r of allBaselineRuns.value) byId.set(r.run_id, r)
  for (const r of runs.value) byId.set(r.run_id, r)
  return Array.from(byId.values())
})

async function onBaselineUpdated(res: SetRunBaselineResponse) {
  editingBaselineRun.value = null
  const topo = res.deploy_mode === 'cluster' ? '3节点集群' : '单节点'
  if (res.baseline) {
    const replacedText =
      res.replaced_run_ids.length > 0 ? `（已自动替换原基线：${res.replaced_run_ids.join(', ')}）` : ''
    message.success(`已将 ${res.run_id} 标注为 ${res.version} ${topo}基线${replacedText}`, {
      duration: 4500,
    })
  } else {
    message.info(`已取消 ${res.run_id} 的基线标记`, { duration: 3500 })
  }
  await Promise.all([loadRuns(), loadBaselineRuns()])
}
</script>

<template>
  <div class="panel">
    <div class="toolbar">
      <NInput
        ref="queryInput"
        v-model:value="keywordInput"
        class="search"
        clearable
        placeholder="搜索轮次 ID、测试方式、分支或提交号"
        aria-label="搜索测试轮次"
      >
        <template #prefix><Search :size="16" /></template>
        <template v-if="!keywordInput" #suffix><kbd>/</kbd></template>
      </NInput>
      <NSelect
        :virtual-scroll="false"
        :value="topoFilter === 'all' ? null : topoFilter"
        @update:value="setTopoFilter"
        clearable
        aria-label="部署形态"
        placeholder="部署形态"
        :options="topologies"
        style="width: 136px"
        class="topo"
      />
      <NPopover
        trigger="manual"
        placement="bottom-start"
        :show="filterOpen"
        @clickoutside="closeFilters"
        :show-arrow="false"
        :width="286"
        style="padding: 18px"
      >
        <template #trigger>
          <NButton
            class="filters"
            @click="filterOpen = !filterOpen"
            :type="tags.length ? 'primary' : 'default'"
            :ghost="!!tags.length"
          >
            <template #icon><SlidersHorizontal :size="15" /></template>
            筛选{{ tags.length ? ' · ' + tags.length : '' }}
          </NButton>
        </template>
        <div class="filterform">
          <div class="line">
            <b>筛选条件</b>
            <div class="spacer"></div>
            <NButton text type="primary" @click="clearExtra">重置</NButton>
          </div>
          <label>
            测试方式
            <NSelect
              :virtual-scroll="false"
              :value="testModeFilter"
              @update:value="onTestModeChange"
              placeholder="全部方式"
              :options="testModeOptions"
              clearable
              :to="false"
            />
          </label>
          <label>
            基线状态
            <NSelect
              :virtual-scroll="false"
              :value="baselineFilter === 'all' ? null : baselineFilter"
              @update:value="setBaselineFilter"
              placeholder="全部状态"
              :options="baseOptions"
              clearable
              :to="false"
            />
          </label>
          <template v-if="singleCalendar">
            <label v-for="(label, index) in ['开始日期', '结束日期']" :key="label">
              {{ label }}
              <NDatePicker
                type="date"
                placement="bottom"
                value-format="yyyy-MM-dd"
                :formatted-value="dates?.[index] ?? null"
                clearable
                size="small"
                @update:formatted-value="(day) => setDay(index, day)"
              />
            </label>
          </template>
          <label v-else>
            开始时间
            <NDatePicker
              type="daterange"
              :formatted-value="dates"
              @update:formatted-value="setDates"
              value-format="yyyy-MM-dd"
              clearable
              size="small"
              :actions="['clear', 'confirm']"
            />
          </label>
          <NButton type="primary" block :loading="loading" @click="filterOpen = false">
            查看 {{ total }} 轮结果
          </NButton>
        </div>
      </NPopover>
      <span class="spacer"></span>
      <NButton v-if="!comparing" type="primary" @click="toggleCompare" class="compare">
        <template #icon><GitCompareArrows :size="16" /></template>
        对比轮次
      </NButton>
      <div v-else class="line comparemode">
        <NButton text @click="toggleCompare">取消</NButton>
        <NButton type="primary" :disabled="selectedRunIds.length !== 2" @click="goCompareSelected">
          开始对比（{{ selectedRunIds.length }}/2）
        </NButton>
      </div>
    </div>
    <div class="tags" v-if="tags.length || comparing">
      <NTag v-for="t in tags" :key="t.text" closable size="small" :bordered="false" @close="t.clear">
        {{ t.text }}
      </NTag>

      <template v-if="comparing">
        <span v-if="!selectedRunIds.length">选择两轮压测，第一轮作为基准</span>
        <NTag
          v-for="(id, i) in selectedRunIds"
          :key="id"
          type="info"
          size="small"
          closable
          @close="toggleCompareSelection(id)"
        >
          {{ i ? 'B' : 'A' }} · {{ id }}
        </NTag>
      </template>
    </div>
    <NAlert v-if="error" type="error" title="轮次加载失败">
      {{ error }}
      <NButton text @click="loadRuns">重试</NButton>
    </NAlert>
    <NSpin v-else :show="loading">
      <table aria-label="测试轮次">
        <thead>
          <tr>
            <th>测试轮次</th>
            <th>部署形态</th>
            <th
              v-for="[key, label] in columns"
              :key="key"
              :aria-sort="sortBy === key ? (sortOrder === 'desc' ? 'descending' : 'ascending') : 'none'"
            >
              <button class="sort" @click="toggleSort(key)">
                {{ label }}
                <component
                  :is="sortBy === key ? (sortOrder === 'desc' ? ArrowDown : ArrowUp) : ArrowUpDown"
                  :size="13"
                  :class="{ on: sortBy === key }"
                />
              </button>
            </th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="r in visibleRuns"
            :key="r.run_id"
            :class="{ picked: selectedRunIds.includes(r.run_id) }"
            @click="selectRun(r)"
          >
            <td>
              <div class="identity">
                <NCheckbox
                  v-if="comparing"
                  :checked="selectedRunIds.includes(r.run_id)"
                  @click.stop
                  @update:checked="toggleCompareSelection(r.run_id)"
                  :aria-label="'选择 ' + r.run_id"
                />
                <div v-else class="glyph">
                  <svg viewBox="0 0 36 30" width="26" height="24" aria-hidden="true">
                    <path
                      :d="(shapes[r.test_mode] ?? shapes.step_steady) + 'V26H2Z'"
                      fill="currentColor"
                      opacity=".1"
                    />
                    <path
                      :d="shapes[r.test_mode] ?? shapes.step_steady"
                      stroke="currentColor"
                      stroke-width="2.3"
                      fill="none"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    />
                  </svg>
                </div>
                <div class="titlecol">
                  <div class="line">
                    <button class="rtitle" @click.stop="selectRun(r)">
                      {{ modeName(r.test_mode) }}
                    </button>
                    <span v-if="r.baseline" class="baseline">
                      <BookmarkCheck :size="12" />
                      基线
                    </span>
                  </div>
                  <div class="rid font-mono-num" :title="r.run_id">{{ r.run_id }}</div>
                </div>
              </div>
            </td>
            <td>
              <NTag
                size="small"
                :bordered="false"
                :type="r.deploy_mode === 'cluster' ? 'info' : 'default'"
              >
                {{ formatDeployModeCn(r.deploy_mode) }}
              </NTag>
            </td>
            <td class="time font-mono-num">{{ formatDateTime(r.run_started_at) }}</td>
            <td class="duration font-mono-num">{{ formatDuration(r.duration_s) }}</td>
            <td class="slo">
              <NTooltip placement="top">
                <template #trigger>
                  <div class="score" tabindex="0" :aria-label="'SLO 达标率 ' + formatRate(r)">
                    <div class="meter">
                      <i :style="{ width: (passRate(r) ?? 0) * 100 + '%' }"></i>
                    </div>
                    <b class="font-mono-num">{{ formatRate(r) }}</b>
                  </div>
                </template>
                {{ r.slo?.tier ?? 'SLO' }} · {{ r.slo_pass_count }} 个工况达标，{{
                  r.slo_fail_count
                }}
                个未达标
              </NTooltip>
            </td>
            <td>
              <div class="actions">
                <RouterLink :to="reportRoute(r)" target="_blank" rel="noopener" @click.stop>
                  报告
                  <ArrowUpRight :size="14" />
                </RouterLink>
                <NDropdown
                  trigger="click"
                  placement="bottom-end"
                  :options="[
                    { key: 'copy', label: '复制轮次 ID' },
                    { key: 'baseline', label: r.baseline ? '取消基线' : '设为基线' },
                  ]"
                  @select="(key) => act(key, r)"
                >
                  <button class="icon" aria-label="更多操作" @click.stop><Ellipsis :size="18" /></button>
                </NDropdown>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <NEmpty
        v-if="!loading && !visibleRuns.length"
        description="没有符合条件的测试轮次"
        style="padding: 60px 0"
      >
        <template #extra><NButton @click="resetFilters">清空搜索和筛选</NButton></template>
      </NEmpty>
    </NSpin>
    <footer v-if="!error && total">
      <span>{{ pageRangeText }}</span>
      <NButton v-if="hasActiveFilters" text type="primary" @click="resetFilters">清空条件</NButton>
      <div class="spacer"></div>
      <NPagination
        v-if="total > PAGE_SIZE_OPTIONS[0]"
        :page="page"
        :page-size="pageSize"
        :item-count="total"
        :page-sizes="PAGE_SIZE_OPTIONS"
        size="small"
        show-size-picker
        @update:page="onPageUpdate"
        @update:page-size="onPageSizeUpdate"
      />
    </footer>
  </div>
  <RunInfoDrawer :inspect="inspect" v-model:metric="metric" @close="inspectId = ''" />
  <BaselineMarkModal
    :run="editingBaselineRun"
    :all-runs="modalConflictPool"
    @close="editingBaselineRun = null"
    @updated="onBaselineUpdated"
  />
</template>

<style scoped>
.line,
.toolbar,
.sort,
.score,
.identity,
.actions,
.actions a,
.baseline,
.icon,
.tags,
footer {
  display: flex;
  align-items: center;
}
.spacer {
  flex: 1;
}
.icon:hover {
  color: var(--ink-primary);
  background: var(--bg-subtle);
}
.sort,
.rtitle,
.icon {
  cursor: pointer;
}
.panel {
  container-type: inline-size;
}
button:focus-visible,
a:focus-visible,
.score:focus-visible {
  outline: 2px solid var(--accent-cobalt);
  outline-offset: 3px;
}
.icon {
  height: 29px;
  width: 29px;
  justify-content: center;
  color: var(--ink-secondary);
  border-radius: 5px;
}
.panel {
  background: var(--bg-surface);
  border-radius: var(--r-lg);
  border: 1px solid var(--border-hairline);
  overflow: hidden;
}
.toolbar {
  padding: 18px 20px;
  gap: 10px;
}
.toolbar .search {
  width: clamp(330px, 30vw, 435px);
}
kbd {
  font-size: 12px;
  color: var(--ink-muted);
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  padding: 0 6px;
  border-radius: 4px;
  line-height: 18px;
}
.line,
.tags {
  gap: 9px;
}
.tags {
  padding: 0 20px 14px;
  flex-wrap: wrap;
  color: var(--ink-muted);
  font-size: 12px;
}
.filterform {
  display: grid;
  gap: 16px;
}
.filterform label {
  font-size: 12px;
  display: grid;
  gap: 6px;
  color: var(--ink-secondary);
}
.filterform b {
  font-size: 14px;
}
.panel table {
  width: 100%;
  border-spacing: 0;
  table-layout: fixed;
  font-size: 13px;
}
.panel th,
.panel td {
  border-bottom: 1px solid var(--border-hairline);
  text-align: left;
  padding: 0 10px;
}
.panel th {
  background: var(--bg-subtle);
  border-top: 1px solid var(--border-hairline);
  color: var(--ink-secondary);
  font-size: 12px;
  font-weight: 500;
  height: 41px;
}
.panel th:first-child,
.panel td:first-child {
  width: 33%;
  padding-left: 20px;
}
.panel th:nth-child(2) {
  width: 13%;
}
.panel th:nth-child(3) {
  width: 18%;
}
.panel th:nth-child(4) {
  width: 11%;
}
.panel th:last-child,
.panel td:last-child {
  width: 122px;
  padding-right: 20px;
  text-align: right;
}
.sort {
  gap: 5px;
  font-weight: 500;
}
.sort svg {
  opacity: 0.58;
}
.sort:hover,
.sort svg.on,
.actions a,
.rtitle:hover {
  color: var(--accent-cobalt);
  opacity: 1;
}
.panel tbody tr {
  cursor: pointer;
  transition: background 0.13s;
}
.panel tbody tr:hover {
  background: var(--bg-subtle);
}
.panel tbody tr.picked {
  background: var(--accent-cobalt-soft);
}
.panel td {
  height: 84px;
  white-space: nowrap;
  color: var(--ink-secondary);
}
.time,
.duration {
  font-size: 12.5px;
  letter-spacing: -0.24px;
}
.identity {
  gap: 13px;
}
.titlecol {
  min-width: 0;
}
.rtitle {
  font-weight: 600;
  font-size: 14px;
  letter-spacing: 0.05px;
  color: var(--ink-primary);
}
.glyph {
  display: grid;
  place-items: center;
  flex: none;
  width: 38px;
  height: 38px;
  border-radius: 8px;
  color: var(--accent-cobalt);
  background: var(--accent-cobalt-soft);
}
.baseline {
  gap: 3px;
  font-size: 11px;
  line-height: 19px;
  background: var(--accent-amber-soft);
  padding: 0 6px;
  border-radius: 4px;
  color: var(--accent-amber);
  font-weight: 500;
}
.rid {
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--ink-muted);
  font-size: 11.5px;
  margin-top: 7px;
  letter-spacing: -0.15px;
}
.score {
  width: min(142px, 100%);
  gap: 9px;
  color: var(--ink-primary);
  font-size: 12.5px;
}
.score b {
  font-weight: 500;
  min-width: 45px;
  text-align: right;
}
.meter {
  height: 5px;
  flex: 1;
  background: var(--bg-muted);
  border-radius: 4px;
  overflow: hidden;
}
.meter i {
  background: var(--accent-teal);
  height: 100%;
  display: block;
  border-radius: inherit;
}
.actions {
  gap: 14px;
  justify-content: flex-end;
}
.actions a {
  gap: 3px;
  font-weight: 500;
}
.actions a:hover:hover {
  text-decoration: underline;
}
.actions .icon {
  margin-right: -5px;
}
footer {
  padding: 0 20px;
  color: var(--ink-muted);
  min-height: 45px;
  gap: 12px;
  flex-wrap: wrap;
  padding-block: 9px;
  font-size: 12px;
}
@container (max-width:960px) {
  .glyph {
    display: none;
  }
  .time,
  .duration {
    font-size: 11.5px;
  }
  .panel th:last-child,
  .panel td:last-child {
    width: 110px;
  }
  .rid {
    font-size: 11px;
  }
  .actions {
    gap: 9px;
  }
  .panel th:nth-child(2) {
    width: 14%;
  }
  .panel th:nth-child(4) {
    width: 12%;
  }
}
@container (max-width:820px) {
  .toolbar {
    flex-wrap: wrap;
  }
  .toolbar .search {
    width: 100%;
  }
  .meter {
    display: none;
  }
  .toolbar {
    padding: 14px;
  }
  .panel table,
  .panel tbody,
  .panel tr,
  .panel td {
    display: block;
    width: 100%;
  }
  .panel thead {
    display: none;
  }
  .panel tr {
    padding: 16px;
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    row-gap: 14px;
    border-top: 1px solid var(--border-hairline);
  }
  .panel td {
    border: 0;
    padding: 0;
    height: auto;
    min-width: 0;
  }
  .panel td:first-child {
    grid-column: 1/3;
    width: 100%;
    padding: 0;
  }
  .panel td:last-child {
    grid-area: 1/3;
    width: auto;
    padding: 0;
  }
  .panel td.time {
    grid-area: 3/1/4/3;
  }
  .panel td.duration {
    grid-area: 3/3;
    text-align: right;
  }
  .panel td.slo {
    grid-area: 2/3;
    justify-self: end;
  }
  .score {
    justify-content: flex-end;
    font-size: 12px;
  }
  .score:before {
    content: 'SLO';
    color: var(--ink-muted);
  }
  .score b {
    min-width: auto;
  }
  .actions {
    gap: 7px;
  }
  .rid {
    font-size: 10.5px;
  }
  .panel footer {
    border-top: 1px solid var(--border-hairline);
    padding-inline: 14px;
  }
  .comparemode {
    margin-left: auto;
  }
  .tags {
    padding-inline: 12px;
  }
  .tags .n-tag {
    max-width: 100%;
    font-size: 10px;
  }
  .toolbar {
    gap: 8px;
  }
}
@container (max-width:460px) {
  .toolbar .topo {
    width: 110px !important;
  }
  .toolbar .n-button {
    padding: 0 10px;
  }
  .toolbar .spacer {
    display: none;
  }
  .compare {
    margin-left: auto;
  }
  .actions a {
    font-size: 12px;
  }
  .panel tr {
    padding: 14px;
  }
  .toolbar .search {
    font-size: 12px;
  }
  .tags {
    overflow: hidden;
  }
}
</style>
